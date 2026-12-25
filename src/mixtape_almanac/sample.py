"""Made-up playlists in the same shape as Spotify's export, for demos and tests.

Every song and artist here is invented.
"""

from __future__ import annotations

import random

from .songs import song_key

_ARTISTS = [
    ["Tin Orchard", "Marla Vint", "The Slow Elevators", "Pocket Weather", "Oslo Pharmacy"],
    ["DJ Casserole", "Neon Dentist", "Bex Halloran", "Glass Commuter", "Vanta & Lou"],
    ["Juniper Oyelaran", "Nine Umbrellas", "Hollow Ferry", "Theo Lindqvist-Ray", "Moth Parliament"],
    ["Saffron Ruiz-Okada", "Club Aubergine", "Low Tide Radio", "Priya Castellane", "Disco Librarian"],
]
_GENRES = [["folk", "indie folk", "singer-songwriter"], ["synth-pop", "dance-pop", "electronic"], ["indie rock", "dream pop", "folk"], ["disco", "funk", "house"]]
_FIRST = "Paper Velvet Borrowed Second Quiet Electric Lemon Midnight Plastic Golden Sleeping Crooked Winter Paler Hidden Copper Distant Sunday Rented Slow".split()
_SECOND = "Harbor Telephone Ceiling Garden Letters Engine Orchard Mirrors Highway Lantern Fever Balcony Satellite Umbrella Kitchen Parade Static Swimmers Postcard Weather".split()
_MONTHS = "January February March April May June July August September October November December".split()

_SEASONAL = {
    0: [("Snow on the Fire Escape", "Marla Vint"), ("Radiator Song", "Hollow Ferry")],
    1: [("Pollen Count", "Pocket Weather"), ("First Day Without a Coat", "Juniper Oyelaran")],
    2: [("Ice Machine", "DJ Casserole"), ("Public Pool", "Low Tide Radio")],
    3: [("Leaf Blower Serenade", "The Slow Elevators"), ("Sweater Drawer", "Priya Castellane")],
}


def sample_export(start_year: int = 2022, years: int = 4, seed: int = 11) -> dict:
    """Return a dict shaped like Playlist1.json."""
    rng = random.Random(seed)
    titles = [f"{a} {b}" for a in _FIRST for b in _SECOND]
    rng.shuffle(titles)
    total = years * 12
    era_starts = [0, 11, 23, 37]
    active: dict[tuple[str, str], int] = {}
    past: list[tuple[str, str]] = []
    playlists, dates = [], {}

    for i in range(total):
        year, month = start_year + i // 12, i % 12
        era = sum(i >= s for s in era_starts) - 1
        if i in era_starts:  # tastes change quickly at the start of an era
            active = {song: left for song, left in active.items() if rng.random() < 0.15}
        new = []
        for _ in range(rng.randint(5, 10)):
            pool = _ARTISTS[era] if rng.random() < 0.8 else rng.choice(_ARTISTS)
            song = (titles.pop(), rng.choice(pool))
            active[song] = 1 + min(8, int(rng.expovariate(1 / 2.2)))
            new.append(song)
        songs = list(active)
        for season_song in _SEASONAL[(month + 1) % 12 // 3]:
            if rng.random() < 0.72:
                songs.append(season_song)
        if 14 <= i <= 27 or i in (40, 41):
            songs.append(("Vending Machine Heart", "Bex Halloran"))
        if past and rng.random() < 0.45:
            songs.append(rng.choice(past))
        if i in (5, 9):  # a second song with a title already in use
            songs.append([("Radiator Song", "Club Aubergine"), ("Ice Machine", "Moth Parliament")][i == 9])
        songs = list(dict.fromkeys(songs))
        rng.shuffle(songs)
        favourite = rng.choice(new if rng.random() < 0.65 else songs)
        if i in (17, 24):
            favourite = ("Vending Machine Heart", "Bex Halloran")
        songs.remove(favourite)
        songs.insert(0, favourite)

        name = f"{_MONTHS[month]} {year}"
        name = {14: "mar23", 30: "\u2728 july \u201924 \u2728", 41: "June 2025 \U0001f353"}.get(i, name)
        if i != 32:  # one skipped month
            playlists.append(_playlist(name, songs, f"{year}-{month + 1:02d}", i, dates))
        past += [s for s, left in active.items() if left == 1]
        active = {s: left - 1 for s, left in active.items() if left > 1}

    everything = list(dict.fromkeys(past))
    for name, when in (("songs i may like", "2023-05"), ("Roadtrip July 2023", "2023-07"), ("Summer 2024", "2024-06"), ("gym", "2022-10")):
        playlists.append(_playlist(name, rng.sample(everything, 14), when, 99, dates))
    playlists.reverse()  # newest first, as in a real library
    return {"playlists": playlists}


def sample_details() -> dict:
    """Invented genres for the invented artists."""
    songs, artists = {}, {}
    for group, genres in zip(_ARTISTS, _GENRES):
        for n, artist in enumerate(group):
            artists[artist] = genres[n % 3:] + genres[: n % 3]
    for p in sample_export()["playlists"]:
        for item in p["items"]:
            t = item["track"]
            songs[song_key(t["trackName"], t["artistName"])] = {"released": "", "artist": t["artistName"]}
    return {"songs": songs, "artists": artists}


def _released(title: str, month: str) -> str:
    """An invented release date: many songs are new, some are decades old."""
    rng = random.Random(title)  # the same song always gets the same date
    year, m = int(month[:4]), int(month[5:7])
    if title == "Vending Machine Heart":
        return "2023-02-17"
    if title in {s for pair in _SEASONAL.values() for s, _ in pair}:
        return f"{rng.randint(1974, 2012)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    kind = rng.random()
    if kind < 0.3:
        return f"{month}-{rng.randint(1, 28):02d}"
    back = rng.randint(1, 40) if kind < 0.75 else rng.randint(41, 640)
    total = year * 12 + m - 1 - back
    return f"{total // 12}-{total % 12 + 1:02d}-{rng.randint(1, 28):02d}"


def _playlist(name: str, songs: list[tuple[str, str]], month: str, i: int, dates: dict) -> dict:
    items = []
    for n, (title, artist) in enumerate(songs):
        # A later re-release of the same song, to exercise song matching.
        shown = f"{title} - Remastered 2024" if title == "Vending Machine Heart" and i > 30 else title
        items.append({
            "track": {"trackName": shown, "artistName": artist, "albumName": "", "trackUri": "", "releaseDate": dates.setdefault(title, _released(title, month))},
            "episode": None, "audiobook": None, "localTrack": None,
            "addedDate": f"{month}-{1 + n % 27:02d}",
        })
    return {"name": name, "lastModifiedDate": f"{month}-28", "collaborators": [], "items": items}
