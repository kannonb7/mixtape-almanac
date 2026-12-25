"""Read playlists from a Spotify data export, or from CSV files."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import unquote_plus

from .songs import Playlist, Track


class LoadError(ValueError):
    """The file could be opened but holds no playlists we can read."""


_CSV_COLUMNS = {
    "title": ("track name", "title", "song", "song name", "name", "track"),
    "artist": ("artist name(s)", "artist name", "artist", "artists"),
    "album": ("album name", "album"),
    "uri": ("track uri", "uri", "spotify uri", "spotify id"),
    "added": ("added at", "added date", "date added", "added"),
    "released": ("release date", "album release date"),
    "playlist": ("playlist", "playlist name"),
}


def load(path: str | Path) -> list[Playlist]:
    """Load a .zip, .json or .csv file, or a folder of them."""
    path = Path(path)
    if path.is_dir():
        files = {str(f.relative_to(path)): f.read_bytes() for f in sorted(path.rglob("*")) if f.suffix.lower() in (".json", ".csv")}
    else:
        files = {path.name: path.read_bytes()}
    return load_files(files)


def load_files(files: dict[str, bytes]) -> list[Playlist]:
    """Load playlists from ``{file name: contents}``."""
    opened: dict[str, bytes] = {}
    for name, data in files.items():
        if data[:4] == b"PK\x03\x04":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for entry in z.namelist():
                        base = PurePosixPath(entry).name
                        if _is_playlist_json(base) or (base.lower().endswith(".csv") and not base.startswith(".")):
                            opened[entry] = z.read(entry)
            except zipfile.BadZipFile as e:
                raise LoadError(f"{name} is damaged or did not finish downloading.") from e
        else:
            opened[name] = data

    found: list[tuple[str, list[Track]]] = []
    for name, data in sorted(opened.items()):
        base = PurePosixPath(name.replace("\\", "/")).name
        if base.lower().endswith(".csv"):
            found += _from_csv(base, data)
        elif base.lower().endswith(".json"):
            found += _from_json(base, data)
    if not found:
        raise LoadError(
            "No playlists found. Use the \u201cAccount data\u201d export from Spotify, which contains "
            "Playlist1.json. The \u201cExtended streaming history\u201d export does not include playlists."
        )

    # Two playlists can share a name, so number the repeats to keep ids unique and stable.
    seen: dict[str, int] = {}
    playlists = []
    for name, tracks in found:
        seen[name] = seen.get(name, 0) + 1
        pid = name if seen[name] == 1 else f"{name} ({seen[name]})"
        while any(p.id == pid for p in playlists):
            pid += "\u2032"
        playlists.append(Playlist(pid, name, tracks))
    return playlists


def _is_playlist_json(base: str) -> bool:
    return bool(re.fullmatch(r"playlist\d*\.json", base.lower()))


def _from_json(base: str, data: bytes) -> list[tuple[str, list[Track]]]:
    try:
        content = json.loads(data.decode("utf-8-sig"))
    except ValueError as e:
        raise LoadError(f"{base} is not valid JSON.") from e
    if not isinstance(content, dict) or not isinstance(content.get("playlists"), list):
        return []
    out = []
    for p in content["playlists"]:
        tracks = []
        for item in p.get("items") or []:
            added = str(item.get("addedDate") or "")[:10]
            if t := item.get("track"):
                tracks.append(Track(t.get("trackName") or "", t.get("artistName") or "", t.get("albumName") or "", t.get("trackUri") or "", added, t.get("releaseDate") or ""))
            elif local := item.get("localTrack"):
                # spotify:local:artist:album:title:seconds
                uri = local.get("uri", "") if isinstance(local, dict) else str(local)
                parts = [unquote_plus(x) for x in uri.split(":")]
                if len(parts) >= 5 and parts[4]:
                    tracks.append(Track(parts[4], parts[2], parts[3], "", added))
        out.append((p.get("name") or "Untitled", [t for t in tracks if t.title]))
    return out


def _from_csv(base: str, data: bytes) -> list[tuple[str, list[Track]]]:
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
    headers = {(h or "").strip().lower(): h for h in rows.fieldnames or []}
    column = {f: next((headers[n] for n in names if n in headers), None) for f, names in _CSV_COLUMNS.items()}
    if not column["title"] or not column["artist"]:
        return []
    groups: dict[str, list[Track]] = {}
    fallback = re.sub(r"[_]+", " ", PurePosixPath(base).stem).strip()
    for row in rows:
        def get(field: str) -> str:
            return (row.get(column[field]) or "").strip() if column[field] else ""

        if get("title"):
            track = Track(get("title"), get("artist"), get("album"), get("uri"), get("added")[:10], get("released")[:10])
            groups.setdefault(get("playlist") or fallback, []).append(track)
    return list(groups.items())
