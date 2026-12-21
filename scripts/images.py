"""Fotos de VIBRA: la imagen real de la noticia original, descargada, revisada y bien encuadrada.

Por qué existe:
- Antes se enlazaba la foto directamente en la web del medio. Muchas (Vogue, Hearst...) bloquean ese uso
  y la foto desaparecía, o se usaba una miniatura de baja calidad.
- Ahora cada foto se descarga una vez, se descartan logos, miniaturas y fotos pequeñas, se guarda en WebP
  en dos tamaños dentro del repositorio y se calcula su "punto de interés" (las caras, si las hay) para que
  al recortarla en cada tarjeta no se corten cabezas.

Orden de búsqueda de la foto de una historia (siempre de la propia noticia, para que cuadre con el artículo):
  1) og:image / twitter:image / imagen de los datos estructurados de cada noticia original
  2) la imagen que venía en el feed RSS de esa misma noticia
  3) Wikipedia (foto libre de la persona, película o disco protagonista), solo si el título encaja
"""
import hashlib
import html
import io
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import threading

import requests

try:
    from PIL import Image, ImageOps, ImageStat
except ImportError:  # sin Pillow la web sigue funcionando con las fotos enlazadas
    Image = None

try:
    import cv2
    import numpy as np
    _FACES = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
except Exception:  # sin OpenCV se encuadra al centro / tercio superior
    cv2 = None

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MIN_W, MIN_H = 700, 420         # más pequeña que esto se ve pixelada en la portada
SIZES = (1280, 640)             # versión grande (portada/artículo) y pequeña (tarjetas)
_used = set()            # fotos ya usadas en esta ejecución: dos historias no deben llevar la misma
_used_lock = threading.Lock()
BAD_URL = re.compile(r"logo|favicon|placeholder|default[-_]?(image|og|share)|sprite|avatar|icon[-_.]|blank\.|spacer|/ads?/", re.I)


def log(*a):
    import sys
    print(*a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- dónde buscar
def page_images(url, timeout=15):
    """Fotos que la propia noticia declara como principales (og:image, twitter:image, JSON-LD)."""
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9"}, timeout=timeout)
        r.raise_for_status()
    except Exception:
        return []
    text = r.text[:600_000]
    found = []
    for prop in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        for m in re.finditer(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*>' % re.escape(prop), text, re.I):
            c = re.search(r'content=["\']([^"\']+)', m.group(0))
            if c:
                found.append(c.group(1))
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', text, re.S | re.I):
        try:
            data = json.loads(m.group(1).strip())
        except Exception:
            continue
        stack = [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list):
                stack += d
            elif isinstance(d, dict):
                img = d.get("image") or d.get("thumbnailUrl")
                for v in img if isinstance(img, list) else [img]:
                    if isinstance(v, str):
                        found.append(v)
                    elif isinstance(v, dict) and v.get("url"):
                        found.append(v["url"])
                stack += [d[k] for k in ("@graph", "mainEntity") if k in d]
    out = []
    for u in found:
        u = urljoin(url, html.unescape(u.strip()))
        if u.startswith("http") and u not in out and not BAD_URL.search(u):
            out.append(u)
    return out


def bigger(url):
    """Versiones a mayor resolución de las fotos de los CDN de las revistas (si fallan, se usa la original)."""
    alts = []
    p = urlparse(url)
    if "hearstapps.com" in p.netloc:                               # Elle, Harper's, Fotogramas...
        alts.append(url.split("?")[0] + "?resize=1600:*")
    if re.search(r"/w_\d+", url):                                   # Condé Nast (Vogue)
        alts.append(re.sub(r"/w_\d+(,c_limit)?", "/w_1600,c_limit", url))
    if re.search(r"-\d{2,4}x\d{2,4}(?=\.(jpe?g|png|webp)$)", p.path, re.I):  # WordPress (miniatura -> original)
        alts.append(re.sub(r"-\d{2,4}x\d{2,4}(?=\.(jpe?g|png|webp)(\?|$))", "", url, flags=re.I))
    if re.search(r"[?&](w|width)=\d+", url):
        alts.append(re.sub(r"([?&](?:w|width)=)\d+", r"\g<1>1600", url))
    return [a for a in alts if a != url] + [url]


def wikipedia_image(query, timeout=15):
    """Foto principal (libre) de Wikipedia para la persona/obra protagonista. Solo si el título encaja."""
    if not query or len(query) < 3:
        return None
    for lang in ("es", "en"):
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php", timeout=timeout, headers={"User-Agent": "VibraBot/1.0 (revista)"},
                             params={"action": "query", "format": "json", "generator": "search", "gsrsearch": query,
                                     "gsrlimit": 1, "prop": "pageimages", "piprop": "original"})
            pages = (r.json().get("query") or {}).get("pages") or {}
        except Exception:
            continue
        for page in pages.values():
            title, src = page.get("title", ""), (page.get("original") or {}).get("source")
            q = set(re.findall(r"\w{3,}", query.lower()))
            if src and q and len(q & set(re.findall(r"\w{3,}", title.lower()))) >= max(1, len(q) // 2):
                return src, f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}"
    return None


# ---------------------------------------------------------------- calidad y encuadre
def download(url, timeout=20):
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"}, timeout=timeout, stream=True)
        r.raise_for_status()
        data = r.raw.read(15_000_000, decode_content=True)
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            bg = Image.new("RGB", img.size, (245, 243, 238))
            img = img.convert("RGBA")
            bg.paste(img, mask=img.getchannel("A"))
            img = bg
        return img.convert("RGB")
    except Exception:
        return None


def good_enough(img):
    w, h = img.size
    if w < MIN_W or h < MIN_H * (0.8 if h > w else 1):
        return "pequeña"
    if w / h > 2.4 or h / w > 2.0:
        return "formato raro (banner)"
    small = img.resize((64, 64))
    if sum(ImageStat.Stat(small).stddev) / 3 < 18:
        return "casi lisa (logo o fondo)"
    return None


def focus_point(img):
    """Punto de interés en % (x, y): el centro de las caras; si no hay, centro y algo hacia arriba."""
    w, h = img.size
    fx, fy = 50.0, (32.0 if h > w * 1.05 else 42.0)  # en fotos verticales de moda suele importar la cabeza
    if cv2 is None:
        return fx, fy
    try:
        scale = 900 / max(w, h)
        small = img.resize((int(w * scale), int(h * scale))) if scale < 1 else img
        gray = cv2.cvtColor(np.array(small), cv2.COLOR_RGB2GRAY)
        faces = _FACES.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6, minSize=(max(28, gray.shape[1] // 14),) * 2)
        if len(faces):
            sw, sh = small.size
            # cara más grande con más peso
            tot = sum(fw * fh for _, _, fw, fh in faces)
            cx = sum((x + fw / 2) * fw * fh for x, y, fw, fh in faces) / tot
            cy = sum((y + fh / 2) * fw * fh for x, y, fw, fh in faces) / tot
            fx, fy = min(85.0, max(15.0, 100 * cx / sw)), max(0.0, 100 * cy / sh - 4)  # un poco por encima de la cara: deja aire
    except Exception:
        pass
    return round(fx, 1), round(fy, 1)


def save(img, folder, key):
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for width in SIZES:
        im = img
        if img.width > width:
            im = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
        name = f"{key}-{width}.webp"
        im.save(folder / name, "WEBP", quality=78, method=5)
        out[width] = (name, im.width, im.height)
    return out


# ---------------------------------------------------------------- historia completa
def localize(story, edition_id, img_root, rel_root="img"):
    """Busca, descarga y guarda la foto de una historia. Rellena story["photo"]. Devuelve True si hay foto."""
    if Image is None:
        return False
    tried = set()
    candidates = []  # (url, medio, url_de_la_noticia)
    for src in story.get("sources", [])[:3]:
        for u in page_images(src.get("url", "")):
            candidates.append((u, src.get("name", ""), src.get("url", "")))
    if story.get("image"):
        first = (story.get("sources") or [{}])[0]
        candidates.append((story["image"], story.get("image_credit") or first.get("name", ""), first.get("url", "")))
    for url, credit, link in candidates:
        with _used_lock:
            if url in _used:  # la misma foto en otra historia = foto genérica del medio
                continue
        for u in bigger(url):
            if u in tried:
                continue
            tried.add(u)
            img = download(u)
            if img is None:
                continue
            why = good_enough(img)
            if why:
                log(f"    · foto descartada ({why}, {img.width}x{img.height}): {u[:90]}")
                break  # las otras versiones de la misma foto tampoco valdrán
            return _store(story, img, u, credit, link, edition_id, img_root, rel_root)
    wiki = wikipedia_image(story.get("photo_query") or "")
    if wiki:
        img = download(wiki[0])
        if img is not None and not good_enough(img):
            return _store(story, img, wiki[0], "Wikimedia Commons", wiki[1], edition_id, img_root, rel_root)
    log(f"    ! sin foto de calidad: {story.get('title', '')[:70]}")
    return False


def _store(story, img, url, credit, link, edition_id, img_root, rel_root):
    with _used_lock:
        _used.add(url)
        _used.add(story.get("image") or url)
    key = hashlib.sha1(url.encode()).hexdigest()[:12]
    files = save(img, Path(img_root) / edition_id, key)
    fx, fy = focus_point(img)
    big, small = files[SIZES[0]], files[SIZES[1]]
    story["photo"] = {
        "src": f"{rel_root}/{edition_id}/{big[0]}", "w": big[1], "h": big[2],
        "small": f"{rel_root}/{edition_id}/{small[0]}", "sw": small[1],
        "focus": f"{fx}% {fy}%", "credit": credit, "credit_url": link, "original": url,
    }
    story["image"], story["image_credit"] = url, credit
    return True
