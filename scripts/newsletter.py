#!/usr/bin/env python3
"""Envía la edición de la semana por email a los suscriptores de Brevo (gratis hasta 300 emails/día).

Se ejecuta en GitHub Actions después de publicar la web. No hace nada si falta el secreto BREVO_API_KEY
o la lista en config.yaml. Nunca envía dos veces la misma edición (busca una campaña con el mismo nombre).

  python scripts/newsletter.py            # según config.yaml (borrador o enviar)
  python scripts/newsletter.py --preview  # solo guarda el email en site/newsletter.html para verlo
"""
import argparse
import json
import os
import sys
from pathlib import Path

import requests
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

API = "https://api.brevo.com/v3"


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def latest_edition():
    files = sorted(build.DATA.glob("*.json"))
    if not files:
        sys.exit("No hay ediciones")
    ed = json.loads(files[-1].read_text(encoding="utf-8"))
    build.assign_slugs(ed)
    return ed


def render_email(cfg, ed):
    base = (cfg["site"].get("base_url") or os.environ.get("SITE_URL") or "").rstrip("/")
    env = Environment(loader=FileSystemLoader(build.ROOT / "templates"), autoescape=select_autoescape(["html"]))
    env.filters["date"] = build.nice_date
    return env.get_template("email.html").render(e=ed, site=cfg["site"], base_url=base,
                                                 money=cfg.get("monetization", {}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    cfg = yaml.safe_load((build.ROOT / "config.yaml").read_text(encoding="utf-8"))
    nl = cfg.get("newsletter") or {}
    ed = latest_edition()
    html = render_email(cfg, ed)
    if args.preview:
        out = build.ROOT / "site" / "newsletter.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(html, encoding="utf-8")
        log(f"Vista previa en {out}")
        return

    key = os.environ.get("BREVO_API_KEY", "").strip()
    list_id = nl.get("brevo_list_id")
    if not key or not list_id or not nl.get("sender_email"):
        log("Newsletter: falta BREVO_API_KEY o newsletter.brevo_list_id / sender_email en config.yaml; no se envía nada.")
        return
    h = {"api-key": key, "accept": "application/json", "content-type": "application/json"}
    name = f"VIBRA {ed['id']}"

    r = requests.get(f"{API}/emailCampaigns", headers=h, params={"limit": 50, "sort": "desc"}, timeout=30)
    r.raise_for_status()
    if any(c.get("name") == name for c in r.json().get("campaigns", [])):
        log(f"Newsletter: la campaña «{name}» ya existe; no se repite.")
        return

    subject = ed.get("headline") or f"Lo que vibra esta semana · Nº {ed['week']}"
    body = {
        "name": name,
        "subject": subject[:150],
        "previewText": (ed.get("intro") or cfg["site"]["description"])[:140],
        "sender": {"name": nl.get("sender_name") or cfg["site"]["name"], "email": nl["sender_email"]},
        "htmlContent": html,
        "recipients": {"listIds": [int(list_id)]},
        "inlineImageActivation": False,
    }
    r = requests.post(f"{API}/emailCampaigns", headers=h, json=body, timeout=30)
    if r.status_code >= 400:
        sys.exit(f"Newsletter: Brevo rechazó la campaña: HTTP {r.status_code} {r.text[:400]}")
    cid = r.json()["id"]
    if (nl.get("modo") or "borrador") == "enviar":
        r = requests.post(f"{API}/emailCampaigns/{cid}/sendNow", headers=h, timeout=30)
        if r.status_code >= 400:
            sys.exit(f"Newsletter: la campaña {cid} se creó pero no se pudo enviar: HTTP {r.status_code} {r.text[:400]}")
        log(f"Newsletter: «{name}» enviada a la lista {list_id}.")
    else:
        log(f"Newsletter: «{name}» creada como BORRADOR en Brevo (campaña {cid}). Revísala y pulsa Enviar en Brevo.")


if __name__ == "__main__":
    main()
