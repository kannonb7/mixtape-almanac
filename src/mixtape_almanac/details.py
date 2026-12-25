"""Release dates and genres for songs of the month, from MusicBrainz.

Spotify's data export has neither. MusicBrainz is an open music database that
anyone may query, at most once a second, for non-commercial use. Only the
titles and artists of songs of the month are sent, and only when asked.

``Lookup`` decides what to ask and reads the answers but does no networking,
so the command line and the webpage can each fetch in their own way.

Details are kept in this shape, inside a setup or on their own:

    {"songs":   {song key: {"released": "1977-02-04", "artist": artist id}},
     "artists": {artist id: ["soft rock", "rock", "pop rock"]}}
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from urllib.parse import quote

from . import settings
from .songs import artist_key, base_title, song_key

API = "https://musicbrainz.org/ws/2"
PAUSE = 1.1  # seconds between requests; MusicBrainz allows one a second
# MusicBrainz asks every application for a way to reach its maintainer.
CONTACT = "https://github.com/kannonb7/mixtape-almanac"


def winners(stats: dict) -> list[tuple[str, str, str, bool]]:
    """(key, title, artist, is it on Spotify) for every song of the month, without repeats."""
    keys = dict.fromkeys(m["sotm"] for m in stats["months"] if m["sotm"])
    return [(k, stats["songs"][k]["title"], stats["songs"][k]["artist"], bool(stats["songs"][k]["uri"])) for k in keys]


class Lookup:
    """Fills in ``details`` for ``songs``. Fetch ``url``, pass the answer to ``answer``, repeat until ``url`` is None."""

    def __init__(self, songs: list[tuple[str, str, str, bool]], details: dict | None = None) -> None:
        details = details or {}
        self.details = {"songs": dict(details.get("songs") or {}), "artists": dict(details.get("artists") or {})}
        self.todo = [s for s in songs if self._missing(s[0])]
        self.total, self.done = len(self.todo), 0
        self.artist = ""  # set while waiting for an artist's genres
        self.by_name = False  # True while searching for the artist, because the song wasn't found
        self._next()

    def _missing(self, key: str) -> bool:
        song = self.details["songs"].get(key)
        return not song or song["artist"] not in self.details["artists"]

    def _next(self) -> None:
        self.url = None
        if self.done >= self.total:
            return
        key, title, artist, _ = self.todo[self.done]
        if song := self.details["songs"].get(key):
            if song["artist"] in self.details["artists"]:  # learned from an earlier song
                self.done += 1
                return self._next()
            self.artist = song["artist"]
            self.url = f"{API}/artist/{quote(self.artist, safe='')}?inc=genres&fmt=json"
            return
        self.artist = ""

        def phrase(text: str) -> str:
            return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'

        if self.by_name:
            self.url = f"{API}/artist?query={quote('artist:' + phrase(artist.split(';')[0].strip()), safe='')}&fmt=json&limit=25"
            return
        query = f"recording:{phrase(base_title(title))} AND artist:{phrase(artist.split(';')[0].strip())}"
        if "live" not in title.casefold():  # live recordings would crowd out the original
            query += " AND NOT secondarytype:live"
        self.url = f"{API}/recording?query={quote(query, safe='')}&fmt=json&limit=100"

    def answer(self, data: dict | None) -> None:
        """Take in one answer, or None when there was none."""
        if self.artist:
            if data is not None:
                self.details["artists"][self.artist] = genres_of(data)
            self.done += 1
        else:
            key, title, artist, on_spotify = self.todo[self.done]
            if self.by_name:
                mbid, self.by_name = match_artist(data or {}, artist), False
                found = {"released": "", "artist": mbid} if mbid else None
            else:
                found = match(data or {}, title, artist)
                # An unpublished song by a friend shouldn't get the genres of a namesake.
                self.by_name = data is not None and not found and on_spotify
            if found:
                self.details["songs"][key] = found
            elif not self.by_name:
                self.done += 1
        self._next()


def match(data: dict, title: str, artist: str) -> dict | None:
    """Find the song in a recording search.

    The date is the earliest among releases with this exact title and artist.
    If only another version by the same artist turns up, the artist is still
    good to know, but the date is left out.
    """
    wanted, dates, artists, others = song_key(title, artist), [], Counter(), Counter()
    for r in data.get("recordings") or []:
        for credit in r.get("artist-credit") or []:
            who = (credit.get("artist") or {}) if isinstance(credit, dict) else {}
            names = {credit.get("name") or "", who.get("name") or ""} if who.get("id") else set()
            if any(song_key(r.get("title") or "", n) == wanted for n in names):
                artists[who["id"]] += 1
                dates.append(r.get("first-release-date") or "")
                break
            if any(artist_key(n) == artist_key(artist) for n in names):
                others[who["id"]] += 1
    if not artists:
        return {"released": "", "artist": others.most_common(1)[0][0]} if others else None
    return {"released": earliest(dates), "artist": artists.most_common(1)[0][0]}


def match_artist(data: dict, artist: str) -> str:
    """The id of the one artist with this name or alias. Empty if there is none, or more than one."""
    def ids(names_of) -> set[str]:
        return {a["id"] for a in data.get("artists") or [] if a.get("id") and artist_key(artist) in map(artist_key, names_of(a))}

    named = ids(lambda a: [a.get("name") or ""])
    found = named or ids(lambda a: [x.get("name") or "" for x in a.get("aliases") or []])
    return found.pop() if len(found) == 1 else ""


def genres_of(data: dict) -> list[str]:
    """An artist's three genres with the most votes."""
    rated = [(g.get("count") or 0, g["name"]) for g in data.get("genres") or [] if g.get("name")]
    return [name for votes, name in sorted(rated, key=lambda x: (-x[0], x[1])) if votes > 0][:3]


def earliest(dates: list[str]) -> str:
    """The earliest of some dates like 1977, 1977-02 or 1977-02-04, preferring the more exact of two that agree."""
    best = ""
    for d in dates:
        if not d or not d[:4].isdigit():
            continue
        if not best or d.startswith(best) or (d < best and not best.startswith(d)):
            best = d
    return best


def fill(playlists: list, setup: dict) -> None:
    """Look up what is missing and add it to ``setup``. For the command line."""
    from . import __version__
    from .bridge import compute

    kept, given = settings.load("details.json"), setup.get("details") or {}
    known = {part: {**(kept.get(part) or {}), **(given.get(part) or {})} for part in ("songs", "artists")}
    everyone = winners(compute(playlists, setup))
    lookup = Lookup(everyone, known)
    agent = f"MixtapeAlmanac/{__version__} ( {CONTACT} )"
    if lookup.total:
        print(f"Asking MusicBrainz about {lookup.total} songs of the month. This takes about {max(1, round(lookup.total * 2 * PAUSE / 60))} min.")
    failures = 0
    try:
        while lookup.url:
            print(f"\r{lookup.done + 1} of {lookup.total}", end="", flush=True)
            data = _get(lookup.url, agent)
            failures = failures + 1 if data is None else 0
            if failures == 3:
                print("\nMusicBrainz isn\u2019t answering, so some details are missing. Run this again later to fill them in.", file=sys.stderr)
                break
            lookup.answer(data)
            time.sleep(PAUSE)
    finally:
        if lookup.total:
            print()
            settings.store("details.json", lookup.details)
    setup["details"] = lookup.details
    _summary(lookup.details, everyone)


def _summary(found: dict, everyone: list) -> None:
    absent = [f"{title}, {artist}" for key, title, artist, _ in everyone if key not in found["songs"]]
    bare = {artist for key, _, artist, _ in everyone if key in found["songs"] and not found["artists"].get(found["songs"][key]["artist"])}
    known = sum(bool(found["artists"].get(found["songs"][key]["artist"])) for key, *_ in everyone if key in found["songs"])
    print(f"Genres found for {known} of {len(everyone)} songs of the month.")
    if absent:
        print("Not found on MusicBrainz: " + "; ".join(absent))
    if bare:
        print("On MusicBrainz, but with no genre listed: " + ", ".join(sorted(bare)))


def _get(url: str, agent: str) -> dict | None:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "application/json"}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 503:  # 503 means "slow down"
                return None
        except (OSError, ValueError) as e:
            if help_text := settings.certificate_help(e):
                raise ValueError(help_text) from e
            return None
        time.sleep(3 * (attempt + 1))
    return None
