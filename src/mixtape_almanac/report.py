"""Build a report as one self-contained HTML file."""

from __future__ import annotations

import base64
import json
from importlib.resources import files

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
    css = (web / "style.css").read_text("utf-8")
    for name in ("archivo-latin", "archivo-latin-ext"):
        font = base64.b64encode((web / "fonts" / f"{name}.woff2").read_bytes()).decode()
        css = css.replace(f"fonts/{name}.woff2", f"data:font/woff2;base64,{font}")
    # Escaping "<" keeps a song called "</script>" from ending the script block.
    data = json.dumps(stats, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return _PAGE % {"css": css, "js": (web / "report.js").read_text("utf-8"), "data": data}
