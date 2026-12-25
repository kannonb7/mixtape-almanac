"""Playlists, tracks, and deciding when two tracks are the same song."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from .names import fold

# Labels that mark a re-release of the same recording. Live, acoustic, remix and
# "(Taylor's Version)" are left alone: those are different recordings.
_SAME = (
    r"(?:\d{4}\s+)?(?:digital(?:ly)?\s+)?re-?master(?:ed)?(?:\s+version)?(?:\s+\d{4})?"
    r"|(?:single|album|original|radio|explicit|clean|main|standard)(?:\s+(?:version|mix|edit))"
    r"|explicit|clean|mono|stereo|bonus(?:\s+track)?|deluxe(?:\s+(?:edition|version))?"
    r"|(?:mono|stereo)\s+(?:version|mix)"
    r"|(?:feat|ft|featuring|with)\b\.?\s+.+"
)
_BRACKET = re.compile(rf"\s*[(\[]\s*(?:{_SAME})\s*[)\]]", re.I)
_DASH = re.compile(rf"\s+[-\u2013\u2014]\s+(?:{_SAME})\s*$", re.I)
_FEAT = re.compile(r"\s+(?:feat|ft|featuring)\b\.?\s+.+$", re.I)


@dataclass
class Track:
    title: str
    artist: str
    album: str = ""
    uri: str = ""
    added: str = ""  # YYYY-MM-DD, or empty when unknown
    released: str = ""  # YYYY, YYYY-MM or YYYY-MM-DD, or empty when unknown

    @property
    def key(self) -> str:
        return song_key(self.title, self.artist)


def track_id(link: str) -> str:
    """The track id inside a Spotify link or URI. Raises ValueError if there is none."""
    link = link.strip()
    if m := re.search(r"(?:open\.spotify\.com/(?:intl-[\w-]+/)?(?:embed/)?track/|^spotify:track:)([A-Za-z0-9]{22})(?![A-Za-z0-9])", link):
        return m[1]
    if "spotify.link/" in link or "spotify.app.link/" in link:
        raise ValueError("Short Spotify links hide which song they are for. Open the link, then copy the address that starts with open.spotify.com/track.")
    if m := re.search(r"spotify\.com/(?:intl-[\w-]+/)?(album|playlist|artist|episode|show)/", link):
        raise ValueError(f"That link is for {'an' if m[1][0] in 'aeiou' else 'a'} {m[1]}. Copy the link of the song itself.")
    raise ValueError("That isn\u2019t a Spotify song link. It should look like open.spotify.com/track/\u2026")


@dataclass
class Playlist:
    id: str
    name: str
    tracks: list[Track] = field(default_factory=list)


def _plain(text: str) -> str:
    """Keep letters, digits and combining marks; everything else becomes a space."""
    text = text.replace("&", " and ").replace("'", "").replace("\u2019", "")
    kept = "".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text)
    return " ".join(kept.split())


def clean_title(title: str) -> str:
    """The title without labels such as "(Remastered 2011)" or "feat. Someone"."""
    t, before = title, None
    while t != before:
        before = t
        t = _DASH.sub("", _BRACKET.sub("", t))
    return _FEAT.sub("", t).strip() or title


def base_title(title: str) -> str:
    """The title up to the first bracket or dash: "Work" for "Work - Someone Remix"."""
    title = clean_title(title)
    return re.split(r"\s+[-\u2013\u2014]\s+|\s*[(\[\uff5e]", title)[0].strip() or title


@lru_cache(maxsize=None)
def song_key(title: str, artist: str) -> str:
    """An identifier shared by every release of the same recording."""
    t = clean_title(fold(title))
    # Names made only of symbols ("!!!", "\u00f7") would otherwise vanish.
    return f"{_plain(t) or fold(title).strip()}|{artist_key(artist)}"


def artist_key(artist: str) -> str:
    a = fold(artist).split(";")[0]
    return _plain(a) or a.strip()
