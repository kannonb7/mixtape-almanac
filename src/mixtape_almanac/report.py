"""Build a report as one self-contained HTML file."""

from __future__ import annotations

import base64
import json
from importlib.resources import files

STYLES = ("style.css", "scenes.css")
SCRIPTS = ("report.js", "scenes.js")
FONTS = ("archivo-latin.woff2", "archivo-latin-ext.woff2", "playfair-latin.woff2", "press-start-latin.woff2", "share-tech-latin.woff2", "yellowtail-latin.woff2")

_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:">
<title>Mixtape Almanac</title>
<style>%(css)s</style>
</head>
<body>
<div class="top"><span class="brand">Mixtape Almanac</span></div>
<main id="report"></main>
<script>%(js)s</script>
<script type="application/json" id="data">%(data)s</script>
<script>Almanac.render(JSON.parse(document.getElementById("data").textContent), document.getElementById("report"));</script>
</body>
</html>
"""


def build_report(stats: dict) -> str:
    web = files(__package__) / "web"
    css, js = ("\n".join((web / name).read_text("utf-8") for name in names) for names in (STYLES, SCRIPTS))
    for name in FONTS:
        font = base64.b64encode((web / "fonts" / name).read_bytes()).decode()
        css = css.replace(f"fonts/{name}", f"data:font/woff2;base64,{font}")
    # Escaping "<" keeps a song called "</script>" from ending the script block.
    data = json.dumps(stats, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return _PAGE % {"css": css, "js": js, "data": data}
