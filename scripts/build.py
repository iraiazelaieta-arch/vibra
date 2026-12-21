#!/usr/bin/env python3
"""VIBRA: genera la edición semanal y la web estática.

Uso:
  python scripts/build.py            # recoge datos, crea la edición de esta semana y genera la web
  python scripts/build.py --render   # solo regenera la web con las ediciones ya guardadas

Claves opcionales (variables de entorno): GEMINI_API_KEY, TMDB_API_KEY, SITE_URL
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import unicodedata
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv
import feedparser
import requests
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

import images

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)
DATA = ROOT / "data" / "editions"
IMG = ROOT / "data" / "img"
OUT = ROOT / "site"
UA = "Mozilla/5.0 (compatible; VibraBot/1.0; +https://github.com)"
STOPWORDS = set("""a al algo como con de del el ella en era es esta este esto la las lo los mas más me mi muy no o para pero por que qué se sin sobre su sus tu un una uno y ya
the a an and are as at be by for from has have in is it its of on or that the this to was were will with new your you his her their after over how why what who""".split())


def log(*a):
    print(*a, file=sys.stderr, flush=True)


BOILERPLATE = re.compile(r"(La entrada .{0,300}? se public[oó] primero en .*$|The post .{0,300}? appeared first on .*$|Leer m[aá]s.*$|Read more.*$|Continue reading.*$)", re.I | re.M)


def clean_text(raw, limit=None):
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    text = BOILERPLATE.sub("", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return text


# Palabras que aparecen en casi todos los titulares de moda/belleza: NO identifican un tema.
GENERIC = set("""otoño invierno primavera verano 2024 2025 2026 2027 tendencia tendencias looks look moda estilo estilos
mejores mejor nuevo nueva nuevos nuevas ahora estos estas todos todas son hace hacen vuelve vuelven regreso clave
imprescindibles imprescindible compra compras ideas modelos diseños diseño más bonitos favoritos favorito
zara mango massimo dutti cortefiel stradivarius bershka lefties primark inditex corte inglés
season fall winter spring summer best new trend trends style outfit outfits fashion week""".split())
SHOPPING = re.compile(r"\b(zara|mango|massimo dutti|cortefiel|stradivarius|bershka|lefties|primark|el corte inglés|rebajas|chollos)\b", re.I)
SHOPPING_URL = re.compile(r"/(compras|shopping|chollos|ofertas)", re.I)


def tokens(text):
    return {w for w in re.findall(r"[a-záéíóúñü0-9]{3,}", text.lower()) if w not in STOPWORDS}


def topic_tokens(text):
    """Palabras que sí identifican el tema de un titular (nombres, marcas de lujo, eventos...)."""
    return tokens(text) - GENERIC


# ---------------------------------------------------------------- recogida
def feed_image(e):
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key) or []:
            if m.get("url") and not m.get("url", "").endswith((".mp4", ".mp3")):
                return m["url"]
    for l in e.get("links", []):
        if l.get("rel") == "enclosure" and l.get("type", "").startswith("image"):
            return l["href"]
    for blob in [e.get("summary", "")] + [c.get("value", "") for c in e.get("content", [])]:
        m = re.search(r"<img[^>]+src=[\"']([^\"']+)", blob or "")
        if m and not m.group(1).endswith(".gif"):
            return html.unescape(m.group(1))
    return ""


def page_text(url, limit=4000):
    """Texto de los párrafos de la noticia original, solo como material de referencia para la IA."""
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=15)
        r.raise_for_status()
    except Exception:
        return ""
    raw = re.sub(r"(?is)<(script|style|noscript|figure|aside|nav|footer)[^>]*>.*?</\1>", " ", r.text)
    out = ""
    for m in re.finditer(r"(?is)<p[^>]*>(.*?)</p>", raw):
        t = clean_text(m.group(1))
        if len(t) > 60:
            out += t + "\n"
        if len(out) > limit:
            break
    return out[:limit]


def fill_images(stories, edition_id):
    """Foto real de cada historia, sacada de su noticia original, revisada y encuadrada (ver images.py)."""
    pending = [st for st in stories if not st.get("photo")]
    with ThreadPoolExecutor(max_workers=6) as pool:
        ok = list(pool.map(lambda st: images.localize(st, edition_id, IMG), pending))
    for st, good in zip(pending, ok):
        if not good:
            st["photo_tries"] = st.get("photo_tries", 0) + 1
    log(f"  · fotos: {sum(ok)}/{len(pending)} nuevas de buena calidad")


def localize_all(max_tries=2):
    """Pone foto local a las historias de ediciones anteriores que aún no la tienen."""
    for p in sorted(DATA.glob("*.json")):
        ed = json.loads(p.read_text(encoding="utf-8"))
        stories = [st for sec in ed.get("sections", {}).values() for st in sec.get("stories", [])
                   if not st.get("photo") and st.get("photo_tries", 0) < max_tries]
        if not stories:
            continue
        log(f"Fotos de {ed['id']}: {len(stories)} pendientes")
        fill_images(stories, ed["id"])
        p.write_text(json.dumps(ed, ensure_ascii=False, indent=1), encoding="utf-8")


def fetch_feeds(feeds, since):
    """Descarga todos los feeds de una sección en paralelo (antes iban uno detrás de otro)."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        return [it for items in pool.map(lambda f: fetch_feed(f, since), feeds) for it in items]


def fetch_feed(feed, since):
    try:
        resp = requests.get(feed["url"], headers={"User-Agent": UA}, timeout=20)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.content)
    except Exception as exc:
        log(f"  ! {feed['name']}: {exc}")
        return []
    items = []
    for e in parsed.entries:
        pub = e.get("published_parsed") or e.get("updated_parsed")
        when = dt.datetime(*pub[:6], tzinfo=dt.timezone.utc) if pub else None
        if when and when < since:
            continue
        title = clean_text(e.get("title"))
        if not title or not e.get("link"):
            continue
        items.append({
            "title": title,
            "link": e["link"],
            "image": feed_image(e),
            "source": feed["name"],
            "lang": feed.get("lang", "es"),
            "published": when.isoformat() if when else None,
            "summary": clean_text(e.get("summary"), 400),
        })
    log(f"  · {feed['name']}: {len(items)} noticias")
    return items


def get_json(url, retries=3, **kw):
    headers = {"User-Agent": UA, **kw.pop("headers", {})}
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=headers, timeout=30, **kw)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            status = getattr(exc.response, "status_code", None)
            if attempt == retries - 1 or (status and 400 <= status < 500 and status != 429):
                raise
            time.sleep(5 * (attempt + 1))


def apple_music_chart(country, kind, limit=10):
    try:
        data = get_json(f"https://rss.applemarketingtools.com/api/v2/{country}/music/most-played/{limit}/{kind}.json")
    except Exception as exc:
        log(f"  ! Apple Music {kind}: {exc}")
        return []
    return [{
        "position": i + 1,
        "title": r["name"],
        "artist": r.get("artistName", ""),
        "image": r.get("artworkUrl100", "").replace("100x100", "300x300"),
        "url": r.get("url", ""),
        "release_date": r.get("releaseDate", ""),
    } for i, r in enumerate(data["feed"]["results"])]


def tmdb_request(path, key, **params):
    headers = {}
    if len(key) > 50:
        headers["Authorization"] = f"Bearer {key}"
    else:
        params["api_key"] = key
    return get_json(f"https://api.themoviedb.org/3{path}", params=params, headers=headers)


def tmdb_lists(key, country):
    region = country.upper()
    out = {}
    try:
        movies = tmdb_request("/movie/now_playing", key, language="es-ES", region=region)["results"]
        tv = tmdb_request("/trending/tv/week", key, language="es-ES")["results"]
    except Exception as exc:
        log(f"  ! TMDB: {exc}")
        return None

    def item(r, kind):
        return {
            "title": r.get("title") or r.get("name"),
            "overview": clean_text(r.get("overview"), 220),
            "score": round(r.get("vote_average") or 0, 1),
            "votes": r.get("vote_count") or 0,
            "date": r.get("release_date") or r.get("first_air_date") or "",
            "image": f"https://image.tmdb.org/t/p/w342{r['poster_path']}" if r.get("poster_path") else "",
            "url": f"https://www.themoviedb.org/{kind}/{r['id']}",
            "popularity": r.get("popularity") or 0,
        }

    out["movies"] = sorted((item(r, "movie") for r in movies), key=lambda x: -x["popularity"])[:10]
    out["tv"] = [item(r, "tv") for r in tv[:10]]
    return out


def itunes_movies(country, limit=10):
    try:
        data = get_json(f"https://itunes.apple.com/{country}/rss/topmovies/limit={limit}/json")
    except Exception as exc:
        log(f"  ! iTunes películas: {exc}")
        return []
    res = []
    for i, e in enumerate(data["feed"].get("entry", [])):
        imgs = e.get("im:image", [])
        res.append({
            "position": i + 1,
            "title": e["im:name"]["label"],
            "genre": e.get("category", {}).get("attributes", {}).get("label", ""),
            "image": imgs[-1]["label"].replace("170x170", "300x300") if imgs else "",
            "url": e.get("link", {}).get("attributes", {}).get("href", "") if isinstance(e.get("link"), dict) else "",
            "overview": clean_text(e.get("summary", {}).get("label", ""), 200),
        })
    return res


# ---------------------------------------------------------------- selección
def rank_items(items):
    """Puntúa cada noticia: cuántas otras fuentes hablan de lo mismo + novedad + idioma."""
    toks = [topic_tokens(i["title"]) for i in items]
    now = dt.datetime.now(dt.timezone.utc)
    for idx, it in enumerate(items):
        echoes = {items[j]["source"] for j in range(len(items))
                  if j != idx and items[j]["source"] != it["source"] and len(toks[idx] & toks[j]) >= 2}
        age_days = (now - dt.datetime.fromisoformat(it["published"])).days if it["published"] else 7
        it["score"] = len(echoes) * 3 + max(0, 7 - age_days) * 0.4 + (1 if it["lang"] == "es" else 0)
        # las guías de compras (“5 vestidos de Zara…”) son menos noticia que un desfile o una campaña
        if SHOPPING.search(it["title"]) or SHOPPING_URL.search(it["link"]):
            it["score"] -= 2.5
    return sorted(items, key=lambda x: -x["score"])


def diverse_pick(ranked, n, per_source=2, overlap=2, avoid_tokens=(), avoid_urls=()):
    """Elige n noticias de temas distintos. Descarta las que repiten tema (o URL) de otra ya elegida
    o de las listas avoid_*, que sirven para no repetir lo ya publicado."""
    picked, count, seen = [], {}, []
    avoid_urls = set(avoid_urls)
    for it in ranked:
        t = topic_tokens(it["title"])
        if it["link"] in avoid_urls or count.get(it["source"], 0) >= per_source:
            continue
        if any(len(t & s) >= overlap for s in seen) or any(len(t & s) >= overlap + 1 for s in avoid_tokens):
            continue
        picked.append(it)
        seen.append(t)
        count[it["source"]] = count.get(it["source"], 0) + 1
        if len(picked) == n:
            break
    return picked


def norm_title(text):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()).strip()


def previous_used(current_id, editions=4):
    """URLs y temas ya publicados en las últimas ediciones, para no repetirlos esta semana."""
    urls, titles = set(), []
    files = sorted(DATA.glob("*.json"), reverse=True)
    for p in [f for f in files if f.stem != current_id][:editions]:
        try:
            ed = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for sec in ed.get("sections", {}).values():
            for st in sec.get("stories", []):
                urls.update(x.get("url", "") for x in st.get("sources", []))
                titles.append(topic_tokens(st.get("title", "")))
            for h in sec.get("headlines", []):
                urls.add(h.get("url", ""))
    return urls, titles


def previous_titles(current_id, sid, limit):
    """Titulares de esta sección en ediciones anteriores (para decirle a Gemini que no los repita)."""
    out = []
    for p in sorted(DATA.glob("*.json"), reverse=True):
        if p.stem == current_id:
            continue
        try:
            ed = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        out += [st["title"] for st in ed.get("sections", {}).get(sid, {}).get("stories", [])]
        if len(out) >= limit:
            break
    return out[:limit]


def filter_items(items, exclude_keywords, used_urls, used_titles):
    """Quita duplicados, temas ajenos a la sección y noticias ya publicadas en ediciones anteriores."""
    out, seen_urls, seen_titles = [], set(), set()
    kws = [k.lower() for k in exclude_keywords or []]
    for it in items:
        key = norm_title(it["title"])
        hay = f"{it['title']} {it['link']}".lower()
        if it["link"] in seen_urls or key in seen_titles:
            continue
        if any(k in hay for k in kws):
            continue
        if it["link"] in used_urls:
            continue
        t = topic_tokens(it["title"])
        if any(len(t & u) >= 3 for u in used_titles):
            continue
        seen_urls.add(it["link"])
        seen_titles.add(key)
        out.append(it)
    return out


# ---------------------------------------------------------------- IA (Gemini, opcional)
GEMINI_GAP = 4.5      # segundos mínimos entre dos peticiones al MISMO modelo (plan gratuito: ~15 por minuto)
GEMINI_PARALLEL = 4   # peticiones a Gemini que pueden estar en marcha a la vez
BUSY_COOLDOWN = 45    # segundos que se aparta un modelo saturado (HTTP 503) antes de volver a probarlo
MAX_MODELS = 6        # cuántos modelos distintos se prueban, como máximo, antes de rendirse
_available_models = {}
_lock = threading.Lock()
_slots = threading.BoundedSemaphore(GEMINI_PARALLEL)
_next_slot = {}       # modelo -> momento a partir del cual se le puede enviar otra petición
_dead = set()         # modelos que no existen (404) o sin cuota diaria: no se vuelven a probar en esta ejecución
_busy_until = {}      # modelo -> momento hasta el que está saturado (503)
_preferred = []       # el último modelo que respondió bien va primero
_stats = {}           # modelo -> peticiones correctas (para el resumen final)


def _wait_turn(model):
    """Reserva el siguiente hueco libre para este modelo y espera hasta él (seguro con varios hilos)."""
    with _lock:
        now = time.time()
        start = max(now, _next_slot.get(model, 0))
        _next_slot[model] = start + GEMINI_GAP
    time.sleep(max(0, start - time.time()))


def _model_order(models):
    now = time.time()
    with _lock:
        alive = [m for m in models if m not in _dead]
        alive.sort(key=lambda m: (m not in _preferred[:1], _busy_until.get(m, 0) > now))
    return alive

# Modelos de texto recomendados, por orden de preferencia (se usan solo si tu clave los tiene activos).
DEFAULT_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
]
# Modelos que NO sirven para escribir texto/JSON (imagen, voz, tiempo real, embeddings...).
# Antes el script elegía por error "gemini-2.5-flash-image", que no tiene cuota gratuita (429).
NOT_TEXT_MODELS = re.compile(
    r"image|imagen|tts|audio|live|embed|veo|robotics|computer-use|aqa|gemma|learnlm|"
    r"vision|nano|banana|translate|dialog|search|deep-research|customtools", re.I)


def normalize_model_name(name):
    text = (name or "").strip().lower().replace("_", "-")
    for prefix in ("models/", "publishers/google/models/", "publishers/google/"):
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text


def is_text_model(name):
    return name.startswith("gemini") and not NOT_TEXT_MODELS.search(name)


def gemini_models(key, configured):
    """Devuelve los modelos de TEXTO activos para esta API key, por orden de preferencia."""
    cache_key = key[-12:]
    if cache_key in _available_models:
        return _available_models[cache_key]
    configured_norm = [normalize_model_name(m) for m in configured if m]
    try:
        available, token = set(), None
        while True:
            params = {"pageSize": 1000}
            if token:
                params["pageToken"] = token
            response = requests.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers={"x-goog-api-key": key}, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            available |= {
                normalize_model_name(item.get("name", ""))
                for item in data.get("models", [])
                if "generateContent" in item.get("supportedGenerationMethods", [])
            }
            token = data.get("nextPageToken")
            if not token:
                break
        text_models = {m for m in available if is_text_model(m)}
        ordered = []
        # 1) los de config.yaml, 2) los recomendados, 3) cualquier otro "flash" de texto (estables antes que preview)
        for m in configured_norm + DEFAULT_GEMINI_MODELS:
            if m in text_models and m not in ordered:
                ordered.append(m)
        extras = sorted((m for m in text_models if "flash" in m and m not in ordered),
                        key=lambda m: ("preview" in m or "exp" in m, "lite" in m, m))
        ordered += extras
        selected = ordered[:MAX_MODELS]
        if not selected:
            log(f"  ! Tu clave no tiene modelos de texto disponibles. Modelos vistos: {', '.join(sorted(available)) or 'ninguno'}")
        else:
            log(f"  · Modelos Gemini que se usarán: {', '.join(selected)}")
        _available_models[cache_key] = selected
        return selected
    except Exception as exc:
        log(f"  ! No se pudo consultar la lista de modelos Gemini: {exc}")
        fallback = [m for m in configured_norm if is_text_model(m)] or DEFAULT_GEMINI_MODELS[:3]
        return fallback[:MAX_MODELS]


def parse_gemini_json(text):
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.I | re.S)
    match = re.search(r"\{.*\}", cleaned, re.S)
    if match:
        cleaned = match.group(0)
    if not cleaned:
        raise ValueError("Gemini devolvió una respuesta vacía")
    return json.loads(cleaned)


def quota_info(resp):
    """Extrae de un error 429 qué cuotas se han agotado y cuánto hay que esperar."""
    quotas = list(dict.fromkeys(re.findall(r'"quotaId":\s*"([^"]+)"', resp.text)))
    delay = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', resp.text)
    return quotas, float(delay.group(1)) if delay else None


def gemini(prompt, key, models, schema=None, label=""):
    """Pide JSON a Gemini. Si un modelo no existe, no tiene cuota o está saturado, pasa al siguiente
    al momento (antes esperaba hasta 40 s por modelo y volvía a probar los modelos muertos en cada llamada)."""
    config = {"responseMimeType": "application/json", "temperature": 0.7, "maxOutputTokens": 32768}
    if schema:
        config["responseSchema"] = schema
    active_models = gemini_models(key, models)
    if not active_models:
        return None
    t0 = time.time()
    for round_ in range(3):
        order = _model_order(active_models)
        if not order:
            log(f"  ! Gemini: ningún modelo disponible ({', '.join(sorted(_dead))} sin acceso o sin cuota)")
            return None
        if round_:
            # todos fallaron en la vuelta anterior: esperar a que se libere el primero
            wait = max(0, min(_busy_until.get(m, 0) for m in order) - time.time())
            time.sleep(min(wait, BUSY_COOLDOWN) + 5 * round_)
        for model in order:
            cfg = dict(config)
            if model.startswith("gemini-2.5-flash"):
                cfg["thinkingConfig"] = {"thinkingBudget": 0}  # sin "pensar": todo el presupuesto va al texto
            elif model.startswith("gemini-3"):
                cfg["thinkingConfig"] = {"thinkingLevel": "low"}  # más rápido; para redactar no hace falta razonar mucho
            body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg}
            for attempt in range(2):  # el segundo intento solo se usa si el JSON llega roto o por límite por minuto
                _wait_turn(model)
                try:
                    with _slots:
                        r = requests.post(
                            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                            json=body, timeout=180)
                    if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in cfg:
                        cfg.pop("thinkingConfig")  # el modelo no admite ese ajuste: repetir sin él
                        body["generationConfig"] = cfg
                        continue
                    if r.status_code == 429:
                        quotas, delay = quota_info(r)
                        if any("PerDay" in q for q in quotas) or (not quotas and "PerDay" in r.text):
                            log(f"  ! Gemini {model}: cuota diaria agotada; se deja de usar hoy")
                            with _lock:
                                _dead.add(model)
                            break
                        log(f"  ! Gemini {model}: límite por minuto; espero {int(delay or 15)} s")
                        with _lock:
                            _next_slot[model] = time.time() + min(60, (delay or 15))
                        continue
                    if r.status_code in (404, 403) or (r.status_code == 400 and "not found" in r.text.lower()):
                        log(f"  ! Gemini {model}: modelo no disponible para tu clave; se descarta")
                        with _lock:
                            _dead.add(model)
                        break
                    if r.status_code >= 500:
                        log(f"  ! Gemini {model}: saturado (HTTP {r.status_code}); pruebo otro modelo")
                        with _lock:
                            _busy_until[model] = time.time() + BUSY_COOLDOWN
                        break
                    if r.status_code >= 400:
                        log(f"  ! Gemini {model}: HTTP {r.status_code} {r.text[:400]!r}")
                        break
                    payload = r.json()
                    candidates = payload.get("candidates") or []
                    if not candidates:
                        log(f"  ! Gemini {model}: respuesta sin candidatos: {r.text[:300]}")
                        break
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought"))
                    if not text:
                        log(f"  ! Gemini {model}: respuesta sin texto JSON (finishReason={candidates[0].get('finishReason')})")
                        break
                    data = parse_gemini_json(text)
                    with _lock:
                        if model in _preferred:
                            _preferred.remove(model)
                        _preferred.insert(0, model)
                        _stats[model] = _stats.get(model, 0) + 1
                    log(f"  · Gemini {model} → {label or 'ok'} ({time.time() - t0:.0f} s)")
                    return data
                except (json.JSONDecodeError, ValueError) as exc:
                    log(f"  ! Gemini {model}: JSON no válido ({exc}); reintento")
                    continue
                except Exception as exc:
                    log(f"  ! Gemini {model}: {exc}")
                    break
    return None


SECTION_PROMPT = """Eres editora de VIBRA, una revista digital en español de cultura pop (moda, música y cine).
Abajo tienes las noticias de la última semana de la sección "{section}", publicadas por medios de referencia.
Elige las {n} historias MÁS importantes e interesantes para un público joven hispanohablante.
REGLAS DE SELECCIÓN:
- Cada historia debe tratar un tema DISTINTO: no elijas dos noticias sobre la misma persona, evento, prenda o tendencia, aunque vengan de medios diferentes (si dos medios cuentan lo mismo, elige solo una y úsalas ambas en "fuentes").
- Prioriza noticias reales (desfiles, campañas, colecciones, lanzamientos, polémicas, premios, estrenos, famosos) frente a guías de compras o listas de prendas de tiendas.
- Descarta lo que no pertenezca a la sección (recetas, restaurantes, libros, viajes, horóscopos...).
- Variedad de medios: no bases más de {per_source} historias en el mismo medio; reparte entre todos los medios de la lista.
{avoid}
Para cada una escribe con tus propias palabras, con una opinión editorial clara y un tono de crítica cultural:
- "titulo": titular atractivo en español (máx. 90 caracteres)
- "resumen": 2-3 frases originales en español (50-80 palabras) explicando qué ha pasado y por qué importa
- "clave": una frase corta con valor editorial, qué significado tiene para la cultura actual (máx. 20 palabras)
- "compra": búsqueda de 2-5 palabras para encontrar en Amazon un producto real relacionado; vacío si no hay nada lógico
- "foto": nombre exacto de la persona, película, serie, disco, marca o desfile protagonista (2-5 palabras), para buscar su foto
- "fuentes": lista de índices enteros basados en cero, por ejemplo [0, 2], de las noticias en las que se basa
No inventes datos que no estén en las noticias.
Devuelve SOLO JSON válido, sin Markdown. En "fuentes" usa índices enteros basados en cero: 0 es la primera noticia, 1 la segunda, etc.
Formato exacto: {{"historias": [{{"titulo": "", "resumen": "", "clave": "", "compra": "", "foto": "", "fuentes": [0]}}]}}
 
NOTICIAS:
{items}"""


INTRO_PROMPT = """Eres editora de VIBRA (revista digital de moda, música y cine en español).
Con estos titulares de la semana, escribe:
- "titular": un titular de portada para la edición (máx. 70 caracteres)
- "intro": un párrafo de presentación editorial de 50-70 palabras con tono cercano, inteligente y con crítica y opinión
No inventes nada que no esté en los titulares. Devuelve SOLO JSON: {{"titular": "", "intro": ""}}
  
TITULARES:
{items}"""


MAX_PER_SOURCE = 2  # máximo de historias por medio en cada sección (por su fuente principal)


def ai_section(name, candidates, n, key, models, avoid_titles=(), spare=2):
    """Pide a Gemini las historias de la sección. Devuelve hasta n + spare (las de reserva sirven
    para sustituir las que se repitan con otra sección)."""
    listing = "\n".join(
        f"[{i}] ({c['source']}) {c['title']} — {c['summary'][:280]}"
        for i, c in enumerate(candidates)
    )
    avoid = ""
    if avoid_titles:
        avoid = (
            "- YA PUBLICADAS en ediciones anteriores (no repitas estos temas):\n"
            + "\n".join(f"  · {title}" for title in avoid_titles[:30])
        )

    prompt = SECTION_PROMPT.format(
        section=name,
        n=n + 3,
        items=listing,
        avoid=avoid,
        per_source=MAX_PER_SOURCE,
    )

    data = None
    for _ in range(2):
        data = gemini(prompt, key, models, label=f"historias de {name}")
        if isinstance(data, dict) and isinstance(data.get("historias"), list):
            break

    raw_stories = data.get("historias", []) if isinstance(data, dict) else []
    if not isinstance(raw_stories, list):
        log(f"  ! Gemini {name}: 'historias' no es una lista")
        return []

    stories = []
    accepted = []
    per_source = {}
    overflow = []  # historias válidas apartadas por exceso de un mismo medio

    for story in raw_stories:
        if len(stories) >= n + spare:
            break
        if not isinstance(story, dict):
            continue

        title = str(story.get("titulo") or "").strip()
        summary = str(story.get("resumen") or "").strip()
        if not title or not summary:
            continue

        raw_sources = story.get("fuentes", [])
        if not isinstance(raw_sources, list):
            raw_sources = [raw_sources]

        # Gemini debe devolver índices desde cero, tal como se le indica
        # en SECTION_PROMPT. No reinterpretar índices ni usar la fuente 0
        # como sustituto: eso es lo que cruzaba artículos e imágenes.
        indexes = []
        for value in raw_sources:
            if isinstance(value, str) and value.strip().isdigit():
                value = int(value.strip())
            if (
                isinstance(value, int)
                and not isinstance(value, bool)
                and 0 <= value < len(candidates)
                and value not in indexes
            ):
                indexes.append(value)

        if not indexes:
            log(f"  · historia sin fuente válida descartada: {title[:70]}")
            continue

        selected = [candidates[i] for i in indexes]
        title_tokens = topic_tokens(title)
        urls = {item["link"] for item in selected}

        if any(
            len(title_tokens & old_tokens) >= 2 or urls & old_urls
            for old_tokens, old_urls in accepted
        ):
            log(f"  · historia repetida descartada: {title[:70]}")
            continue

        sources = []
        seen_urls = set()
        for item in selected:
            url = item.get("link", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append({
                    "name": item.get("source", ""),
                    "url": url,
                })

        image_item = next(
            (item for item in selected if item.get("image")),
            None,
        )

        story_out = {
            "title": title,
            "summary": summary,
            "why": str(story.get("clave") or "").strip(),
            "shop": str(story.get("compra") or "").strip()[:60],
            "photo_query": str(story.get("foto") or "").strip()[:60],
            "sources": sources,
            "image": image_item.get("image", "") if image_item else "",
            "image_credit": image_item.get("source", "") if image_item else "",
            "ai": True,
            "_ctx": selected,
        }
        accepted.append((title_tokens, urls))
        main_source = sources[0]["name"] if sources else ""
        if per_source.get(main_source, 0) >= MAX_PER_SOURCE:
            overflow.append(story_out)
            continue
        per_source[main_source] = per_source.get(main_source, 0) + 1
        stories.append(story_out)

    # Si no hay suficiente variedad de medios, se completa con las apartadas antes que quedarse corto.
    if len(stories) < n and overflow:
        log(f"  · solo {len(stories)} historias respetan el límite por medio; se completan con {min(n - len(stories), len(overflow))} más")
        stories += overflow[:n - len(stories)]
    return stories[:n + spare]


ARTICLE_PROMPT = """Eres redactora jefa de VIBRA, una revista digital en español de moda, música y cine para un público joven (18-35 años).
Escribe un artículo propio, largo y atractivo, sobre cada una de las historias de la sección "{section}" que tienes abajo.
  
Cómo tiene que ser cada artículo:
- Entre 850 y 1100 palabras, en español de España, con tono cercano, vivo y periodístico, como en Vogue, Rolling Stone o Fotogramas.
- Empieza con un primer párrafo gancho que atrape desde la primera frase.
- Organízalo en 5 bloques, cada uno con un subtítulo corto y llamativo (máx. 8 palabras) y EXACTAMENTE 3 párrafos de 60 a 80 palabras cada uno.
- Los 5 bloques, en este orden: 1) qué ha pasado, con detalle; 2) el contexto y los antecedentes (trayectoria, casos parecidos);
  3) por qué importa ahora (industria, público, redes); 4) la opinión de VIBRA: una postura clara y argumentada, con algún matiz o crítica;
  5) qué viene ahora y qué conviene seguir, con un cierre que invite a opinar.
- Cuenta qué ha pasado con detalle, da contexto, explica por qué importa y qué se puede esperar a continuación.
- Añade una opinión editorial clara, no solo describir: explica qué significa, por qué encaja en la conversación cultural, y qué efecto puede tener.
- "destacado": una frase potente del propio artículo para destacar (máx. 25 palabras). No pongas citas entre comillas atribuidas a nadie.
  
Reglas de rigor:
- Los hechos concretos (fechas, cifras, nombres, declaraciones) solo pueden salir del material de referencia.
- No inventes citas. Escribe con tus propias palabras: no copies ni traduzcas literalmente frases del material.
- Puedes atribuir información al medio original (p. ej., "según Variety").
- Haz que el texto se sienta como una pieza editorial, no como una copia de prensa.
- Sin markdown ni emojis.
  
Estilo (muy importante para que no suene a texto automático):
- Frases con ritmo variado; datos concretos antes que adjetivos.
- Evita muletillas y clichés: "en un mundo donde", "sin lugar a dudas", "cabe destacar", "no es solo X, es Y",
  "en definitiva", "un antes y un después", "más allá de", "en la era de", "redefinir", "icónico" repetido.
- No empieces dos párrafos seguidos de la misma forma ni repitas la misma idea con otras palabras.
- Cada subtítulo debe aportar algo (una idea o un dato), no ser genérico.

HISTORIAS:
{items}"""


ARTICLE_SCHEMA = {
    "type": "OBJECT",
    "properties": {"articulos": {"type": "ARRAY", "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "INTEGER"},
            "destacado": {"type": "STRING"},
            "bloques": {"type": "ARRAY", "items": {
                "type": "OBJECT",
                "properties": {"subtitulo": {"type": "STRING"},
                               "parrafos": {"type": "ARRAY", "items": {"type": "STRING"}}},
                "required": ["parrafos"]}},
        },
        "required": ["id", "bloques"]}}},
    "required": ["articulos"],
}


def _apply_article(story, a):
    body = []
    for b in a.get("bloques") or []:
        sub = re.sub(r"[*#_]+", "", b.get("subtitulo") or "").strip()
        paras = [re.sub(r"\*\*|__", "", p).strip() for p in b.get("parrafos") or [] if isinstance(p, str) and p.strip()]
        if paras:
            body += ([f"## {sub}"] if sub and body else []) + paras
    words = sum(len(p.split()) for p in body if not p.startswith("## "))
    if words < 250 or words <= story.get("_words", 0):
        if words < 250:
            log(f"  ! artículo demasiado corto ({words} palabras): {story['title'][:60]}")
        return False
    story["body"] = body
    story["_words"] = words
    story["highlight"] = (a.get("destacado") or "").strip().strip('"«»')
    return True


MIN_WORDS = 750  # por debajo, el artículo se vuelve a pedir una vez (se queda la versión más larga)


def ai_articles(jobs, key, models, batch=1, expand=False):
    """Escribe los artículos de TODAS las secciones a la vez.
    jobs = [(nombre_sección, [historias])]. Antes se hacía sección a sección y de 2 en 2, en serie."""
    stories = [s for _, sts in jobs for s in sts]
    # 1) material de referencia de todas las fuentes en paralelo (antes, una descarga detrás de otra)
    links = list(dict.fromkeys(c["link"] for s in stories for c in s.get("_ctx", [])))
    with ThreadPoolExecutor(max_workers=10) as pool:
        texts = dict(zip(links, pool.map(page_text, links)))

    def write(name, chunk, longer=False):
        blocks = []
        for i, s in enumerate(chunk):
            refs = "\n".join(f"Material de {c['source']}: {texts.get(c['link']) or c['summary']}" for c in s.get("_ctx", []))
            blocks.append(f"### [{i}] {s['title']}\nResumen: {s['summary']}\n{refs}")
        prompt = ARTICLE_PROMPT.format(section=name, items="\n\n".join(blocks))
        if longer:
            prev = [s.get("body") or [] for s in chunk]
            if any(prev):
                # ampliar el texto ya escrito rinde mucho más que pedirlo otra vez desde cero
                prompt += ("\n\nIMPORTANTE: esta es la versión anterior, que se quedó corta. Devuélvela COMPLETA y AMPLIADA "
                           "a 5 bloques de 3 párrafos (60-80 palabras cada párrafo): conserva lo bueno, añade contexto, "
                           "antecedentes, comparaciones con casos parecidos y la opinión argumentada de VIBRA. "
                           "No rellenes con frases vacías.\n\n" +
                           "\n\n".join(f"VERSIÓN ANTERIOR [{i}]:\n" + "\n".join(b) for i, b in enumerate(prev) if b))
            else:
                prompt += ("\n\nIMPORTANTE: la versión anterior falló. Este artículo debe tener AL MENOS 850 palabras: "
                           "5 bloques con 3 párrafos cada uno.")
        data = gemini(prompt, key, models, ARTICLE_SCHEMA,
                      label=f"{len(chunk)} artículo(s) de {name}") or {}
        for a in data.get("articulos", []) if isinstance(data, dict) else []:
            i = a.get("id")
            if isinstance(i, int) and 0 <= i < len(chunk):
                _apply_article(chunk[i], a)

    def run(tasks):
        with ThreadPoolExecutor(max_workers=GEMINI_PARALLEL) as pool:
            list(pool.map(lambda t: write(*t), tasks))

    # 2) todos los lotes a la vez (el límite de peticiones lo controla gemini())
    #    (expand=True: artículos ya escritos que solo hay que ampliar; se piden directamente en modo «ampliar»)
    if not expand:
        run([(name, sts[i:i + batch]) for name, sts in jobs for i in range(0, len(sts), batch)])
    # 3) segunda oportunidad para los que fallaron o salieron cortos (se queda la versión más larga)
    retry = [(name, [s]) for name, sts in jobs for s in sts if s.get("_words", 0) < MIN_WORDS]
    if retry:
        log(f"  · se vuelven a pedir {len(retry)} artículo(s) que fallaron o tenían menos de {MIN_WORDS} palabras")
        with ThreadPoolExecutor(max_workers=GEMINI_PARALLEL) as pool:
            list(pool.map(lambda t: write(*t, longer=True), retry))
    for name, sts in jobs:
        words = [s.pop("_words", 0) for s in sts]
        log(f"  · artículos propios de {name}: {sum(1 for w in words if w)}/{len(sts)}, "
            f"media {round(sum(words) / max(1, sum(1 for w in words if w)))} palabras")


# ---------------------------------------------------------------- edición
def plain_section(candidates, n):
    stories = []
    for c in candidates[:n]:
        title = (c.get("title") or "").strip()
        if not title:
            continue
        summary = (c.get("summary") or title).strip()
        source_name = c.get("source") or ""
        source_url = c.get("link") or ""
        stories.append({
            "title": title,
            "summary": summary[:350],
            "why": "Noticia destacada de la semana.",
            "shop": "",
            "sources": [{"name": source_name, "url": source_url}] if source_name or source_url else [],
            "image": c.get("image", ""),
            "image_credit": source_name,
            "ai": False,
        })
    return stories


def make_edition(cfg):
    now = dt.datetime.now(dt.timezone.utc)
    since = now - dt.timedelta(days=8)
    iso = now.isocalendar()
    monday = (now - dt.timedelta(days=now.weekday())).date()
    edition = {
        "id": f"{iso[0]}-S{iso[1]:02d}",
        "week": iso[1],
        "year": iso[0],
        "date": monday.isoformat(),
        "generated_at": now.isoformat(timespec="seconds"),
        "sections": {},
    }
    gkey = os.environ.get("GEMINI_API_KEY", "").strip()
    tkey = os.environ.get("TMDB_API_KEY", "").strip()
    if not gkey:
        raise RuntimeError("Falta GEMINI_API_KEY: no se pueden crear titulares ni artículos propios")
    n = cfg["ai"]["items_per_section"]
    country = cfg["charts"]["country"]

    used_urls, used_titles = previous_used(edition["id"])
    t0 = time.time()

    # 1) Noticias + selección de historias de las tres secciones A LA VEZ
    def prepare(sid, sec):
        items = fetch_feeds(sec["feeds"], since)
        total = len(items)
        items = filter_items(items, sec.get("exclude_keywords"), used_urls, used_titles)
        log(f"{sec['title']}: {len(items)} noticias válidas de {total} (sin duplicados, sin temas ajenos, sin repetir ediciones anteriores)")
        ranked = rank_items(items)
        candidates = diverse_pick(ranked, 40, per_source=8)
        stories = ai_section(sec["title"], candidates, n, gkey, cfg["ai"]["models"],
                             avoid_titles=previous_titles(edition["id"], sid, n * 2)) if candidates else []
        if not stories and candidates:
            # No se tira toda la edición por una sección: esa sale con los titulares y resúmenes de las fuentes.
            log(f"  ! Gemini no generó historias para {sec['title']}; esta sección saldrá sin artículos propios")
        return sid, sec, ranked, stories

    with ThreadPoolExecutor(max_workers=len(cfg["sections"])) as pool:
        prepared = list(pool.map(lambda kv: prepare(*kv), cfg["sections"].items()))
    log(f"Historias elegidas en {time.time() - t0:.0f} s")
    if not any(stories for *_, stories in prepared):
        raise RuntimeError("Gemini no generó historias para ninguna sección; revisa los avisos anteriores y la cuota de la API")

    # 2) Sin temas repetidos ENTRE secciones (p. ej. la misma artista en Moda y en Música):
    #    la sección posterior la cambia por una de reserva.
    seen = []
    for sid, sec, ranked, stories in prepared:
        keep, spare = [], len(stories) - n  # solo se cambia si hay historias de reserva
        for s in stories:
            toks = topic_tokens(s["title"])
            if spare > 0 and any(len(toks & t) >= 2 for t in seen):
                spare -= 1
                log(f"  · {sec['title']}: tema ya tratado en otra sección, se cambia: {s['title'][:60]}")
                continue
            keep.append(s)
        stories[:] = keep[:n]
        seen += [topic_tokens(s["title"]) for s in stories]

    # 3) Artículos largos de todas las secciones a la vez
    ai_articles([(sec["title"], stories) for _, sec, _, stories in prepared if stories], gkey, cfg["ai"]["models"])
    log(f"Artículos escritos en {time.time() - t0:.0f} s")

    for sid, sec, ranked, stories in prepared:
        if not stories:
            stories = plain_section(diverse_pick(ranked, 40, per_source=8), n)
        # lo ya usado en las historias no se vuelve a mostrar en "También se ha hablado de…"
        taken_urls = {c["link"] for s in stories for c in s.get("_ctx", [])} | {x["url"] for s in stories for x in s["sources"]}
        taken_tokens = [topic_tokens(s["title"]) for s in stories] + [topic_tokens(c["title"]) for s in stories for c in s.get("_ctx", [])]
        for s in stories:
            s.pop("_ctx", None)
        heads = diverse_pick(ranked, 8, per_source=2, avoid_tokens=taken_tokens, avoid_urls=taken_urls)
        edition["sections"][sid] = {"title": sec["title"], "stories": stories, "headlines": [
            {"title": c["title"], "source": c["source"], "url": c["link"], "image": c.get("image", "")} for c in heads]}
    fill_images([s for sec in edition["sections"].values() for s in sec["stories"]], edition["id"])

    log("Listas y valoraciones")
    edition["sections"]["musica"]["albums"] = apple_music_chart(country, "albums")
    edition["sections"]["musica"]["songs"] = apple_music_chart(country, "songs")
    tm = tmdb_lists(tkey, country) if tkey else None
    if tm:
        edition["sections"]["cine"]["movies"] = tm["movies"]
        edition["sections"]["cine"]["tv"] = tm["tv"]
    else:
        edition["sections"]["cine"]["digital"] = itunes_movies(country)

    if gkey:
        heads = "\n".join(f"- {s['title']}" for sec in edition["sections"].values() for s in sec["stories"][:3])
        intro = gemini(INTRO_PROMPT.format(items=heads), gkey, cfg["ai"]["models"], label="portada") or {}
        edition["headline"] = intro.get("titular", "")
        edition["intro"] = intro.get("intro", "")
    log(f"Edición lista en {time.time() - t0:.0f} s · respuestas por modelo: "
        + ", ".join(f"{m}={c}" for m, c in _stats.items()) + (f" · descartados: {', '.join(sorted(_dead))}" if _dead else ""))
    return edition


# ---------------------------------------------------------------- web
def light(score, votes):
    if votes < 20:
        return "gris"
    return "verde" if score >= 7.3 else "ambar" if score >= 6 else "rojo"


MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def nice_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} de {MONTHS[d.month - 1]} de {d.year}"


def rfc822(iso):
    """Fecha en el formato que exige RSS (antes se ponía 2026-12-21 y los lectores la rechazaban)."""
    d = dt.datetime.fromisoformat(iso) if "T" in iso else dt.datetime.fromisoformat(iso[:10] + "T08:00:00+00:00")
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.strftime("%a, %d %b %Y %H:%M:%S %z")


def reading_time(story):
    words = sum(len(p.split()) for p in story.get("body") or [] if not p.startswith("## ")) or len((story.get("summary") or "").split())
    return max(1, round(words / 220))


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:70].rstrip("-") or "articulo"


def assign_slugs(edition):
    seen = set()
    for sec in edition["sections"].values():
        for s in sec.get("stories", []):
            slug = base = slugify(s["title"])
            n = 2
            while slug in seen:
                slug, n = f"{base}-{n}", n + 1
            seen.add(slug)
            s["slug"] = slug


def render(cfg):
    editions = sorted((json.loads(p.read_text()) for p in DATA.glob("*.json")), key=lambda e: e["date"], reverse=True)
    if not editions:
        sys.exit("No hay ediciones todavía. Ejecuta sin --render primero.")
    for e in editions:
        assign_slugs(e)
    base_url = (cfg["site"].get("base_url") or os.environ.get("SITE_URL") or "").rstrip("/")
    money = cfg.get("monetization", {})
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html", "xml", "webmanifest"]))
    env.filters["date"] = nice_date
    env.filters["rfc822"] = rfc822
    env.filters["tojson_ld"] = lambda obj: json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    env.globals["reading_time"] = reading_time
    env.globals["build_id"] = dt.datetime.now().strftime("%Y%m%d%H%M")
    env.filters["shortdate"] = lambda iso: (lambda d: f"{d.day} {MONTHS[d.month - 1][:3]} {d.year}")(dt.date.fromisoformat(iso[:10]))
    env.globals.update(site=cfg["site"], money=money, analytics=cfg.get("analytics") or {}, light=light, base_url=base_url,
                       year=dt.date.today().year, quote=quote_plus)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")
    if IMG.exists():
        shutil.copytree(IMG, OUT / "img")

    def write(path, template, depth, **ctx):
        dest = OUT / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(env.get_template(template).render(root="../" * depth or "./", path=path, **ctx), encoding="utf-8")

    write("index.html", "edition.html", 0, e=editions[0], latest=True)
    for e in editions:
        write(f"semana/{e['id']}/index.html", "edition.html", 2, e=e, latest=False)
        flat = [(sid, sec, s) for sid, sec in e["sections"].items() for s in sec.get("stories", [])]
        for sid, sec, s in flat:
            related = [x for x in flat if x[0] == sid and x[2] is not s] + [x for x in flat if x[0] != sid]
            write(f"semana/{e['id']}/{s['slug']}/index.html", "article.html", 3,
                  e=e, sid=sid, sec=sec, s=s, related=related[:6])
    write("archivo/index.html", "archive.html", 1, editions=editions)
    for page in ("aviso-legal", "privacidad", "cookies", "sobre-vibra", "contacto"):
        write(f"{page}/index.html", f"{page}.html", 1)
    write("rss.xml", "rss.xml", 0, editions=editions[:20])
    write("manifest.webmanifest", "manifest.webmanifest", 0)
    write("sw.js", "sw.js", 0, build_id=dt.datetime.now().strftime("%Y%m%d%H%M%S"))
    write("sitemap.xml", "sitemap.xml", 0, editions=editions)
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n" + (f"Sitemap: {base_url}/sitemap.xml\n" if base_url else ""))
    if money.get("adsense_client"):
        pub = money["adsense_client"].replace("ca-", "")
        (OUT / "ads.txt").write_text(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n")
    (OUT / ".nojekyll").write_text("")
    if (ROOT / "CNAME").exists():
        shutil.copy(ROOT / "CNAME", OUT / "CNAME")
    log(f"Web generada en {OUT} ({len(editions)} ediciones)")


def expand_old(cfg, limit):
    """Amplía los artículos cortos de ediciones anteriores (los más cortos primero), como mucho `limit` por ejecución.
    Así el archivo deja de tener páginas flojas sin gastar todo el cupo gratis de Gemini en un día."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or limit <= 0:
        log("Ampliar artículos: falta GEMINI_API_KEY o el límite es 0")
        return
    models = cfg["ai"]["models"]
    eds = {p: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("*.json"))}
    cands = []
    for p, ed in eds.items():
        for sec in ed.get("sections", {}).values():
            for st in sec.get("stories", []):
                w = sum(len(x.split()) for x in st.get("body") or [] if not x.startswith("## "))
                if w < MIN_WORDS and st.get("expand_tries", 0) < 2 and st.get("sources"):
                    cands.append((w, p, sec.get("title", ""), st))
    cands.sort(key=lambda c: c[0])
    cands = cands[:limit]
    if not cands:
        log("Ampliar artículos: no queda ninguno corto")
        return
    log(f"Ampliando {len(cands)} artículo(s) antiguos (de {cands[0][0]} a {cands[-1][0]} palabras)")
    for w, _, _, st in cands:
        st["_words"] = w
        st["expand_tries"] = st.get("expand_tries", 0) + 1
        st["_ctx"] = [{"link": x["url"], "source": x.get("name", ""), "summary": st.get("summary", "")}
                      for x in st["sources"] if x.get("url")]
    by_sec = {}
    for _, _, name, st in cands:
        by_sec.setdefault(name, []).append(st)
    ai_articles(list(by_sec.items()), key, models, expand=True)
    for _, _, _, st in cands:
        st.pop("_ctx", None)
    for p, ed in eds.items():
        p.write_text(json.dumps(ed, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true", help="solo regenerar la web")
    ap.add_argument("--images", action="store_true", help="poner foto propia a las historias que no la tengan y regenerar la web")
    ap.add_argument("--ampliar", type=int, metavar="N", help="ampliar hasta N artículos cortos de ediciones anteriores")
    args = ap.parse_args()
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    if args.ampliar is not None:
        expand_old(cfg, args.ampliar)
    elif args.images:
        localize_all()
    elif not args.render:
        edition = make_edition(cfg)
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / f"{edition['id']}.json").write_text(json.dumps(edition, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"Edición {edition['id']} guardada")
    render(cfg)


if __name__ == "__main__":
    main()
