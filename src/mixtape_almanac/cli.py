"""Command line: ``almanac report``, ``almanac detect``, ``almanac site``, ``almanac serve``."""

from __future__ import annotations

import argparse
import functools
import http.server
import io
import json
import sys
import tempfile
import webbrowser
import zipfile
from importlib.resources import files
from pathlib import Path

from . import bridge, details, loaders
from .report import build_report


def build_site(out: Path) -> None:
    """Write the webpage, plus this package zipped up for the browser to run."""
    package = files(__package__)
    web = package / "web"
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "style.css", "app.js", "report.js"):
        (out / name).write_bytes((web / name).read_bytes())
    for font in (web / "fonts").iterdir():
        (out / "fonts" / font.name).write_bytes(font.read_bytes())
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for f in package.iterdir():
            if f.name.endswith(".py") and f.name not in ("cli.py", "__main__.py", "sync.py"):
                z.writestr(f"mixtape_almanac/{f.name}", f.read_bytes())
        for name in ("style.css", "report.js", "fonts/archivo-latin.woff2", "fonts/archivo-latin-ext.woff2"):
            z.writestr(f"mixtape_almanac/web/{name}", web.joinpath(*name.split("/")).read_bytes())
    (out / "mixtape_almanac.zip").write_bytes(buffer.getvalue())
    (out / ".nojekyll").write_text("")


def _read(args) -> tuple[list, dict]:
    if args.input == "sample":
        from .sample import sample_details, sample_export

        playlists = loaders.load_files({"Playlist1.json": json.dumps(sample_export()).encode()})
    else:
        playlists = loaders.load(args.input)
    saved = json.loads(Path(args.setup).read_text("utf-8")) if args.setup else {}
    if args.input == "sample":
        saved.setdefault("details", sample_details())
    return playlists, bridge.make_setup(playlists, saved)


def _detect(args) -> None:
    playlists, setup = _read(args)
    for p in playlists:
        row = setup["playlists"][p.id]
        if row["use"] or row["month"] or row["note"]:
            print(f"{'yes' if row['use'] else 'no ':4}{row['month'] or '-':9}{p.name}{'  (' + row['note'] + ')' if row['note'] else ''}")
    if args.output:
        setup.pop("details", None)
        Path(args.output).write_text(json.dumps(setup, indent=2, ensure_ascii=False), "utf-8")
        print(f"\nSaved to {args.output}. Edit it, then pass it to: almanac report --setup {args.output}")


def _report(args) -> None:
    playlists, setup = _read(args)
    if args.sotm:
        setup["sotm"] = args.sotm
    if args.details:
        details.fill(playlists, setup)
    stats = bridge.compute(playlists, setup)
    out = Path(args.output)
    out.write_text(json.dumps(stats, indent=2, ensure_ascii=False) if out.suffix == ".json" else build_report(stats), "utf-8")
    print(f"{stats['summary']['months']} monthly playlists. Saved to {out}")


def _site(args) -> None:
    build_site(Path(args.output))
    print(f"Site written to {args.output}")


def _serve(args) -> None:
    with tempfile.TemporaryDirectory() as folder:
        build_site(Path(folder))
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=folder)
        with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(f"Open {url} (Ctrl+C to stop)")
            if not args.no_browser:
                webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="almanac", description="Statistics from monthly playlists.")
    sub = parser.add_subparsers(required=True)

    def command(name: str, run, text: str, reads: bool = True):
        c = sub.add_parser(name, help=text, description=text)
        c.set_defaults(run=run)
        if reads:
            c.add_argument("input", help="Spotify's .zip, Playlist1.json, a .csv, a folder, or the word: sample")
            c.add_argument("--setup", help="choices saved from the webpage or from: almanac detect -o")
        return c

    c = command("report", _report, "Make a report (.html) or the raw statistics (.json)")
    c.add_argument("-o", "--output", default="almanac.html")
    c.add_argument("--sotm", choices=("first", "last", "pick", "none"), help="where the song of the month sits")
    c.add_argument("--details", action="store_true", help="look up release dates and genres of your songs of the month on MusicBrainz")
    c = command("detect", _detect, "Show which playlists look like months")
    c.add_argument("-o", "--output", help="save the choices to a file you can edit")
    c = command("serve", _serve, "Open the webpage on this computer", reads=False)
    c.add_argument("--port", type=int, default=8000)
    c.add_argument("--no-browser", action="store_true")
    c = command("site", _site, "Write the webpage to a folder, for hosting", reads=False)
    c.add_argument("-o", "--output", default="site")

    try:  # personal add-on, not part of the published project
        from . import sync
    except ImportError:
        pass
    else:
        sync.register(sub)

    args = parser.parse_args(argv)
    try:
        args.run(args)
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
