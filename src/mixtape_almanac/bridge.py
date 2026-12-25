"""The steps shared by the command line and the webpage.

A *setup* records how someone's playlists map to months. Both the webpage and
the command line read and write the same format:

    {
      "sotm": "first",                 first, last, pick or none
      "hemisphere": "north",           north or south
      "gaps_break_streaks": false,
      "playlists": {
        "May 2022": {"month": "2022-05", "use": true},
        "mar24":    {"month": "2024-03", "use": true, "sotm": 4},
        "apr24":    {"month": "2024-04", "use": true, "sotm": {"link": "https://open.spotify.com/track/..."}},
        "may24":    {"month": "2024-05", "use": true, "sotm": {"title": "Demo", "artist": "My Friend"}}
      }
    }

``sotm`` on a playlist is a position counted from 0. Leave it out to follow
the rule, or use -1 for a month that has none. It can also be a song that is
not in the playlist: a Spotify link, a title and artist, or all three. A link
on its own works when the song is in any of the playlists; otherwise add the
title and artist, because the link does not contain them.

``details`` may hold release dates and genres; see ``details.py``.
"""

from __future__ import annotations

import json
import re

from . import details, loaders, names, stats
from .songs import Playlist, Track, track_id

DEFAULTS = {"sotm": "first", "hemisphere": "north", "gaps_break_streaks": False}


def make_setup(playlists: list[Playlist], saved: dict | None = None, latest_year: int | None = None) -> dict:
    """Detect months, then lay any saved choices on top."""
    saved = saved or {}
    setup = {**DEFAULTS, **{k: saved[k] for k in (*DEFAULTS, "details") if k in saved}}
    setup["playlists"] = names.detect(playlists, latest_year)
    kept = saved.get("playlists") or {}
    for pid, row in setup["playlists"].items():
        if pid in kept:
            row.update({k: v for k, v in kept[pid].items() if k in ("month", "use", "sotm")})
            row["note"] = ""
    return setup


def lookup(playlists: list[Playlist], link: str) -> dict:
    """Read a Spotify song link. Title and artist are empty if no playlist has the song."""
    tid = track_id(link)
    for p in playlists:
        for t in p.tracks:
            if t.uri == f"spotify:track:{tid}":
                return {"id": tid, "title": t.title, "artist": t.artist}
    return {"id": tid, "title": "", "artist": ""}


def _own_song(playlists: list[Playlist], pid: str, song: dict) -> Track:
    title, artist, link = (str(song.get(k) or "").strip() for k in ("title", "artist", "link"))
    uri = ""
    if link:
        known = lookup(playlists, link)
        uri = f"spotify:track:{known['id']}"
        if not (title and artist):
            title, artist = title or known["title"], artist or known["artist"]
    if not (title and artist):
        raise ValueError(f"The song of the month for \u201c{pid}\u201d needs a title and an artist.")
    return Track(title, artist, uri=uri)


def compute(playlists: list[Playlist], setup: dict) -> dict:
    rows = setup.get("playlists") or {}
    months, picks = {}, {}
    for pid, row in rows.items():
        if not row.get("use"):
            continue
        month = row.get("month") or ""
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError(f"\u201c{pid}\u201d needs a month and a year, such as 2024-03.")
        months[pid] = month
        choice = row.get("sotm")
        if choice is not None and setup.get("sotm") != "none":
            picks[pid] = _own_song(playlists, pid, choice) if isinstance(choice, dict) else int(choice)
    return stats.compute(
        playlists, months, sotm=setup.get("sotm", "first"), sotm_picks=picks,
        hemisphere=setup.get("hemisphere", "north"), gaps_break_streaks=bool(setup.get("gaps_break_streaks")),
        details=setup.get("details"),
    )


class Session:
    """Holds one person's playlists while the webpage is open. Talks in JSON."""

    def __init__(self) -> None:
        self.playlists: list[Playlist] = []

    def run(self, action: str, *args) -> str:
        """Call an action, returning ``{"ok": ...}`` or ``{"error": message}``."""
        actions = {"open": self.open, "open_sample": self.open_sample, "compute": self.compute, "report": self.report, "lookup": self.lookup,
                   "details_start": self.details_start, "details_next": self.details_next}
        try:
            return json.dumps({"ok": actions[action](*args)})
        except ValueError as e:  # includes LoadError; the messages are written for people
            return json.dumps({"error": str(e)})

    def open(self, files: dict, saved: str = "") -> dict:
        self.playlists = loaders.load_files({name: bytes(data) for name, data in files.items()})
        return self._opened(json.loads(saved) if saved else None)

    def open_sample(self) -> dict:
        from .sample import sample_details, sample_export

        self.playlists = loaders.load_files({"Playlist1.json": json.dumps(sample_export()).encode()})
        return self._opened({"details": sample_details()})

    def _opened(self, saved: dict | None) -> dict:
        return {
            "setup": make_setup(self.playlists, saved),
            "playlists": [{"id": p.id, "name": p.name, "tracks": [[t.title, t.artist] for t in p.tracks]} for p in self.playlists],
        }

    def lookup(self, link: str) -> dict:
        return lookup(self.playlists, link)

    def details_start(self, setup: str) -> dict:
        setup = json.loads(setup)
        self.details = details.Lookup(details.winners(compute(self.playlists, setup)), setup.get("details"))
        return self._details()

    def details_next(self, answer: str) -> dict:
        """``answer`` is the text MusicBrainz sent, or empty if it sent nothing usable."""
        try:
            data = json.loads(answer) if answer else None
        except ValueError:
            data = None
        self.details.answer(data if isinstance(data, dict) else None)
        return self._details()

    def _details(self) -> dict:
        d = self.details
        return {"url": d.url, "done": d.done, "total": d.total, "details": d.details if d.url is None or d.done % 5 == 0 else None}

    def compute(self, setup: str) -> dict:
        return compute(self.playlists, json.loads(setup))

    def report(self, setup: str) -> str:
        from .report import build_report

        return build_report(self.compute(setup))
