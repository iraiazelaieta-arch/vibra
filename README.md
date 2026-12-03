# VIBRA

Revista digital semanal y automática de moda, música y cine. Guía en español: [GUIA.md](GUIA.md).

```bash
pip install -r requirements.txt
GEMINI_API_KEY=... TMDB_API_KEY=... python scripts/build.py   # nueva edición + web en site/
python scripts/build.py --render                               # solo regenerar la web
```

## Apps para iPhone

En [`ios/`](ios/) están las apps nativas para iPhone:

- [**Erabilera (gratis)**](ios/Scriptable/README.md): monitor de uso en euskera con Atajos + Scriptable. Sin ordenador ni cuenta de pago.
- [**Erabilera (app completa)**](ios/Erabilera/README.md): app nativa SwiftUI con Tiempo de uso (límites con bloqueo, modo fokua). Necesita Mac o cuenta de Apple Developer.
