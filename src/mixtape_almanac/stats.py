"""Turn a set of monthly playlists into statistics.

Everything here works on plain data and returns plain data (dicts, lists,
numbers, strings), so the result can be saved as JSON or drawn by the webpage.
Months are referred to by their position in ``result["months"]``.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from itertools import combinations

from .details import earliest
from .songs import Playlist, Track, base_title, song_key

SEASONS = ("winter", "spring", "summer", "autumn")
SOTM_RULES = ("first", "last", "pick", "none")


def _number(month: str) -> int:
    """Months since year 0, so that subtraction gives a gap in months."""
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def season_of(month: str, hemisphere: str = "north") -> tuple[str, int]:
    """Return the season and the year it is counted under.

    December belongs with the January that follows it, so December 2025 is
    part of the 2026 season.
    """
    year, m = int(month[:4]), int(month[5:7])
    index = (m % 12) // 3
    if hemisphere == "south":
        index = (index + 2) % 4
    return SEASONS[index], year + (m == 12)


def compute(
    playlists: list[Playlist],
    months: dict[str, str],
    sotm: str = "first",
    sotm_picks: dict[str, int | Track] | None = None,
    hemisphere: str = "north",
    gaps_break_streaks: bool = False,
    details: dict | None = None,
) -> dict:
    """Compute every statistic.

    months      ``{playlist id: "YYYY-MM"}`` for the playlists to include
    sotm        where the song of the month sits: "first" or "last". Use "pick"
                when only ``sotm_picks`` decides, or "none" to leave it out.
    sotm_picks  ``{playlist id: choice}`` for months that break the rule. A
                choice is a position in the playlist, -1 for no song of the
                month, or a Track, which need not be in the playlist. A Track
                counts as part of that month.
    details     release dates and genres, in the shape details.py describes
    """
    if sotm not in SOTM_RULES:
        raise ValueError(f"sotm must be one of {', '.join(SOTM_RULES)}")
    if hemisphere not in ("north", "south"):
        raise ValueError("hemisphere must be north or south")
    picks = (sotm_picks or {}) if sotm != "none" else {}

    chosen = sorted((p for p in playlists if months.get(p.id) and (p.tracks or isinstance(picks.get(p.id), Track))), key=lambda p: months[p.id])
    if not chosen:
        raise ValueError("No monthly playlists are selected.")
    taken: dict[str, str] = {}
    for p in chosen:
        if other := taken.get(months[p.id]):
            raise ValueError(f"\u201c{other}\u201d and \u201c{p.name}\u201d are both set to {months[p.id]}. Keep one of them.")
        taken[months[p.id]] = p.name

    names = [months[p.id] for p in chosen]
    when = [_number(m) for m in names]
    seasons = [season_of(m, hemisphere) for m in names]

    # --- songs -----------------------------------------------------------
    labels: dict[str, Counter] = defaultdict(Counter)
    appears: dict[str, list[int]] = defaultdict(list)
    uris: dict[str, str] = {}
    dates: dict[str, list[str]] = defaultdict(list)
    playlists_keys: list[list[str]] = []
    winners: list[str | None] = []
    for i, p in enumerate(chosen):
        pick = picks.get(p.id)
        keys = [t.key for t in p.tracks]
        tracks = list(zip(p.tracks, keys))
        if isinstance(pick, Track):
            if pick.key not in keys:
                tracks.insert(0, (pick, pick.key))
            elif pick.uri:
                uris.setdefault(pick.key, pick.uri.rsplit(":", 1)[1])
        for t, key in tracks:
            labels[key][(t.title, t.artist)] += 1
            if t.released:
                # Spotify writes January 1 when it only knows the year.
                dates[key].append(t.released[:4] if t.released.endswith("-01-01") else t.released)
            if t.uri.startswith("spotify:track:"):
                uris.setdefault(key, t.uri.rsplit(":", 1)[1])
        unique = list(dict.fromkeys(key for _, key in tracks))
        for key in unique:
            appears[key].append(i)
        playlists_keys.append(unique)
        if isinstance(pick, Track):
            winners.append(pick.key)
            continue
        position = pick if pick is not None else {"first": 0, "last": len(keys) - 1}.get(sotm, -1)
        winners.append(keys[position] if 0 <= position < len(keys) else None)

    wins: dict[str, list[int]] = defaultdict(list)
    for i, key in enumerate(winners):
        if key:
            wins[key].append(i)

    def joined(i: int, j: int) -> bool:
        """Do neighbouring playlists i and j count as back to back?"""
        return not gaps_break_streaks or when[j] - when[i] == 1

    songs, running = {}, []
    for key, at in appears.items():
        title, artist = min(labels[key], key=lambda x: (-labels[key][x], len(x[0]), x))
        run = best = (at[0], at[0])
        longest_gap = None
        for a, b in zip(at, at[1:]):
            if b - a == 1 and joined(a, b):
                run = (run[0], b)
            else:
                run = (b, b)
                away = when[b] - when[a] - 1
                skipped = b - a - 1  # playlists it missed; 0 when only the calendar had a gap
                if skipped and (longest_gap is None or away > longest_gap["away"]):
                    longest_gap = {"left": a, "back": b, "away": away}
            if run[1] - run[0] > best[1] - best[0]:
                best = run
        songs[key] = {
            "title": title,
            "artist": artist,
            "uri": uris.get(key, ""),
            "months": at,
            "count": len(at),
            "wins": wins.get(key, []),
            "streak": {"start": best[0], "end": best[1], "length": best[1] - best[0] + 1},
            "comeback": longest_gap,
        }
        if run[1] == len(names) - 1 and run[1] > run[0]:
            running.append({"song": key, "length": run[1] - run[0] + 1})

    ranked = sorted(songs, key=lambda k: (-songs[k]["count"], -len(songs[k]["wins"]), -songs[k]["streak"]["length"], songs[k]["months"][0], k))
    n = len(names)

    # --- months ----------------------------------------------------------
    month_rows = []
    for i, p in enumerate(chosen):
        size = len(playlists_keys[i])
        new = sum(songs[k]["months"][0] == i for k in playlists_keys[i])
        month_rows.append({
            "month": names[i], "name": p.name, "season": seasons[i][0], "size": size, "new": new,
            "new_share": new / size, "sotm": winners[i],
        })
    present = set(when)
    gaps = [f"{x // 12:04d}-{x % 12 + 1:02d}" for x in range(when[0], when[-1] + 1) if x not in present]

    sets = [set(k) for k in playlists_keys]
    similarity = [[1.0 if i == j else len(sets[i] & sets[j]) / len(sets[i] | sets[j]) for j in range(n)] for i in range(n)]

    # --- artists ---------------------------------------------------------
    artist_months, artist_songs, artist_slots = defaultdict(set), defaultdict(set), Counter()
    artist_label: dict[str, Counter] = defaultdict(Counter)
    for key, song in songs.items():
        a = key.split("|", 1)[1]
        artist_label[a][song["artist"]] += song["count"]
        artist_months[a].update(song["months"])
        artist_songs[a].add(key)
        artist_slots[a] += song["count"]
    artist_wins: dict[str, list[int]] = defaultdict(list)
    for i, key in enumerate(winners):
        if key:
            artist_wins[key.split("|", 1)[1]].append(i)
    per_month = [Counter(key.split("|", 1)[1] for key in keys) for keys in playlists_keys]
    people = {}
    for a in artist_months:
        if not a:
            continue
        at = sorted(artist_months[a])
        peak = max(at, key=lambda i: (per_month[i][a], -i))
        people[a] = {
            "artist": artist_label[a].most_common(1)[0][0], "months": at, "wins": artist_wins[a],
            "songs": sorted(artist_songs[a], key=lambda k: (-songs[k]["count"], songs[k]["months"][0], k)),
            "peak": {"month": peak, "count": per_month[peak][a]}, "streak": _longest_run(at, joined),
            "gap": _longest_gap(at, when), "away": when[-1] - when[at[-1]],
        }
    artists = [
        {"key": a, "artist": p["artist"], "months": p["months"], "count": len(p["months"]),
         "songs": len(p["songs"]), "slots": artist_slots[a], "wins": len(p["wins"])}
        for a, p in people.items()
    ]
    artists.sort(key=lambda a: (-a["count"], -a["slots"], a["artist"]))

    met: set[str] = set()
    for i, row in enumerate(month_rows):
        counts = per_month[i]
        size = sum(counts.values())
        same = sum(v * (v - 1) for v in counts.values())
        row["artists"] = len(counts)
        # The chance that two songs picked at random are by different artists.
        row["variety"] = 1 - same / (size * (size - 1)) if size > 1 else None
        row["main_artist"] = min(counts, key=lambda a: (-counts[a], a))
        row["main_count"] = counts[row["main_artist"]]
        row["new_artists"] = len(counts.keys() - met)
        met |= counts.keys()

    return {
        "summary": {
            "months": n, "first": names[0], "last": names[-1], "gaps": gaps, "songs": len(songs), "artists": len(artists),
            "slots": sum(len(k) for k in playlists_keys), "one_month_songs": sum(s["count"] == 1 for s in songs.values()),
            "has_sotm": any(winners), "hemisphere": hemisphere, "gaps_break_streaks": gaps_break_streaks,
        },
        "months": month_rows,
        "songs": songs,
        "leaderboard": ranked[:25],
        "artists": artists[:25],
        "people": people,
        "artist_records": _artist_records(people, bool(wins), when),
        "variety": _variety(month_rows),
        "together": _together(songs, people),
        "same_title": _same_title(songs),
        "streaks": sorted((k for k in songs if songs[k]["streak"]["length"] > 1), key=lambda k: (-songs[k]["streak"]["length"], songs[k]["streak"]["start"], k))[:10],
        "current_streaks": sorted(running, key=lambda x: (-x["length"], x["song"]))[:5],
        "comebacks": sorted((k for k in songs if songs[k]["comeback"]), key=lambda k: (-songs[k]["comeback"]["away"], k))[:10],
        "sotm": _sotm(songs, winners, when, ranked, artists, _released(songs, dates, names, details), names, details, playlists_keys),
        "seasons": _seasons(songs, seasons),
        "similarity": similarity,
        "twins": _twins(similarity, when),
        "adventurous": _extremes(month_rows),
        "eras": _eras(songs, playlists_keys),
        "years": _years(names, playlists_keys, winners, songs, month_rows),
    }


def _released(songs: dict, dates: dict, names: list[str], details: dict | None) -> dict[str, str]:
    """The earliest known release date of each song."""
    found = (details or {}).get("songs") or {}
    out = {}
    for key, s in songs.items():
        first = names[s["months"][0]]
        options = [*dates.get(key, []), (found.get(key) or {}).get("released") or ""]
        # A date after the song was already in a playlist belongs to a later re-release.
        if best := earliest([d for d in options if d[:7] <= first[: len(d[:7])]]):
            out[key] = best
    return out


def _ages(picked, released, names) -> dict | None:
    """How old songs of the month were when they won."""
    dated = [(i, k, released[k]) for i, k in picked if k in released]
    if not dated:
        return None
    exact = [(i, k, d) for i, k, d in dated if len(d) >= 7]
    ages = sorted(_number(names[i]) - _number(d) for i, _, d in exact)
    unique = {k: (d, i) for i, k, d in reversed(dated)}  # each song once, at its first win
    decades = Counter(int(d[:3]) * 10 for d, _ in unique.values())
    return {
        "dated": len(dated), "months": len(picked), "exact": len(exact),
        "typical": ages[(len(ages) - 1) // 2] if ages else None,
        "same_month": [{"song": k, "month": i, "released": d} for i, k, d in exact if d[:7] == names[i]],
        "oldest": [{"song": k, "month": i, "released": d} for k, (d, i) in sorted(unique.items(), key=lambda x: (x[1][0], x[1][1]))[:5]],
        "decades": [{"decade": x, "count": decades[x]} for x in range(min(decades), max(decades) + 1, 10)],
    }


def _genres(picked, names, details) -> dict | None:
    """The genres of songs of the month, overall and for each calendar month.

    Genres belong to the artist. Each winner counts once for each of its
    artist's genres (three at most). A calendar month's genre has to have won
    at least twice, or there is nothing common about it.
    """
    found, by_artist = (details or {}).get("songs") or {}, (details or {}).get("artists") or {}
    known = [(i, k, by_artist[found[k]["artist"]]) for i, k in picked if k in found and by_artist.get(found[k]["artist"])]
    if not known:
        return None
    overall = Counter(g for _, _, genres in known for g in genres)
    calendar = []
    for m in range(1, 13):
        here = [genres for i, _, genres in known if int(names[i][5:7]) == m]
        counts, weight = Counter(g for genres in here for g in genres), Counter()
        for genres in here:
            for place, g in enumerate(genres):
                weight[g] += 3 - place
        top = min(counts, key=lambda g: (-counts[g], -weight[g], -overall[g], g), default=None)
        if top and counts[top] < 2 <= len(here):
            top = None
        calendar.append({"month": m, "winners": len(here), "genre": top, "count": counts[top] if top else 0})
    return {"known": len(known), "months": len(picked), "calendar": calendar,
            "top": [{"genre": g, "count": c} for g, c in sorted(overall.items(), key=lambda x: (-x[1], x[0]))[:8]]}


def _sotm(songs, winners, when, ranked, artists, released, names, details, playlists_keys) -> dict | None:
    picked = [(i, k) for i, k in enumerate(winners) if k]
    if not picked:
        return None
    rows = []
    for key in dict.fromkeys(k for _, k in picked):
        s = songs[key]
        first_win = s["wins"][0]
        after = [m for m in s["months"] if m > first_win]
        rows.append({"song": key, "wins": len(s["wins"]), "first_win": first_win,
                     "waited": when[first_win] - when[s["months"][0]], "after": len(after)})
    final = len(winners) - 1
    # The last month's winner has had no chance to stick around yet.
    judged = [(i, k) for i, k in picked if i < final]
    return {
        "months": len(picked),
        "ages": _ages(picked, released, names),
        "genres": _genres(picked, names, details),
        "instant": sum(r["waited"] == 0 for r in rows),
        "winners": len(rows),
        "gone_next_month": sum(i + 1 not in songs[k]["months"] for i, k in judged),
        "judged": len(judged),
        "repeat": sorted((r for r in rows if r["wins"] > 1), key=lambda r: (-r["wins"], r["first_win"])),
        "slow_burns": sorted((r for r in rows if r["waited"] > 0), key=lambda r: (-r["waited"], r["first_win"]))[:5],
        "lasting": sorted((r for r in rows if r["after"] > 0), key=lambda r: (-r["after"], r["first_win"]))[:5],
        "hosts": _hosts(winners, playlists_keys),
        "never_won": [k for k in ranked if not songs[k]["wins"] and songs[k]["count"] > 1][:5],
        "artists": [a for a in sorted(artists, key=lambda a: (-a["wins"], -a["count"], a["artist"])) if a["wins"]][:10],
    }


def _hosts(winners, playlists_keys) -> list[dict]:
    """Months whose playlists hold the most songs that won some other month."""
    won = {k for k in winners if k}
    rows = [{"month": i, "songs": [k for k in keys if k in won and k != winners[i]]} for i, keys in enumerate(playlists_keys)]
    rows = sorted((r for r in rows if r["songs"]), key=lambda r: (-len(r["songs"]), r["month"]))
    # Never cut a tie in half: show everything level with the fifth, up to eight.
    return [r for r in rows[:8] if len(r["songs"]) >= len(rows[min(4, len(rows) - 1)]["songs"])] if rows else []


def _longest_run(at: list[int], joined) -> dict:
    best = run = (at[0], at[0])
    for a, b in zip(at, at[1:]):
        run = (run[0], b) if b - a == 1 and joined(a, b) else (b, b)
        if run[1] - run[0] > best[1] - best[0]:
            best = run
    return {"start": best[0], "end": best[1], "length": best[1] - best[0] + 1}


def _longest_gap(at: list[int], when: list[int]) -> dict | None:
    """The longest absence that ended in a return. Months with no playlist at all don't make one."""
    gaps = [{"left": a, "back": b, "away": when[b] - when[a] - 1} for a, b in zip(at, at[1:]) if b - a > 1]
    return max(gaps, key=lambda g: g["away"], default=None)


def _artist_records(people: dict, has_sotm: bool, when: list[int]) -> dict:
    def top(rows, key, keep) -> list[str]:
        return sorted((a for a in rows if keep(people[a])), key=lambda a: (*key(people[a]), a))[:5]

    return {
        "takeovers": top(people, lambda p: (-p["peak"]["count"], p["peak"]["month"]), lambda p: p["peak"]["count"] > 2),
        "bridesmaids": top(people, lambda p: (-len(p["months"]), -len(p["songs"])), lambda p: not p["wins"] and len(p["months"]) > 1) if has_sotm else [],
        "streaks": top(people, lambda p: (-p["streak"]["length"], p["streak"]["start"]), lambda p: p["streak"]["length"] > 1),
        "winners": top(people, lambda p: (-len(p["wins"]), -len(p["months"])), lambda p: p["wins"]),
        # Regulars only: someone seen twice in four years was never really around.
        "comebacks": top(people, lambda p: (-p["gap"]["away"], -len(p["months"])) if p["gap"] else (0, 0), lambda p: p["gap"] and len(p["months"]) > 2),
        "ghosted": top(people, lambda p: (-p["away"], -len(p["months"])), lambda p: p["away"] >= 6 and len(p["months"]) > 4),
        # First seen in the last six months, which only means something in a longer history.
        "newcomers": top(people, lambda p: (-len(p["months"]), -len(p["songs"]), p["months"][0]),
                         lambda p: when[-1] - when[0] >= 12 and when[-1] - when[p["months"][0]] < 6 and len(p["months"]) > 1),
    }


def _variety(rows: list[dict]) -> dict:
    """Months by how mixed their artists are, and by how many artists were new. Needs five songs to count."""
    big = [i for i, r in enumerate(rows) if r["size"] >= 5]
    fresh = [i for i in range(1, len(rows)) if rows[i]["new_artists"]]  # everyone in the first month is new
    half = len(big) // 2  # with few months, keep the two lists from sharing one
    return {
        "most": sorted(big, key=lambda i: (-rows[i]["variety"], -rows[i]["size"], i))[: min(5, half)],
        "least": sorted(big, key=lambda i: (rows[i]["variety"], -rows[i]["size"], i))[: min(5, half)],
        "discovery": sorted(fresh, key=lambda i: (-rows[i]["new_artists"], i))[:5],
    }


def _together(songs: dict, people: dict) -> dict:
    """The pairs of artists, and of songs, that share the most playlists."""
    def pairs(months_of: dict[str, list[int]]) -> list[dict]:
        by_month = defaultdict(list)
        for x, at in months_of.items():
            if len(at) > 1:  # anything seen once cannot share two playlists
                for i in at:
                    by_month[i].append(x)
        shared = defaultdict(list)
        for i in sorted(by_month):
            for pair in combinations(sorted(by_month[i]), 2):
                shared[pair].append(i)

        def rank(pair):  # most months together, then the least time apart
            a, b = (set(months_of[x]) for x in pair)
            return -len(shared[pair]), -len(a & b) / len(a | b), pair

        often = sorted((len(at) for at in shared.values() if len(at) > 1), reverse=True)[:6]
        close = [p for p in shared if often and len(shared[p]) >= often[-1]]  # only these can make the list
        return [{"pair": p, "months": shared[p]} for p in sorted(close, key=rank)[:6]]

    return {"artists": pairs({a: p["months"] for a, p in people.items()}), "songs": pairs({k: s["months"] for k, s in songs.items()})}


def _same_title(songs: dict) -> list[dict]:
    """Titles shared by songs from different artists."""
    groups: dict[str, dict[str, str]] = defaultdict(dict)
    for key, s in sorted(songs.items(), key=lambda x: (-x[1]["count"], x[0])):
        title, artist = song_key(base_title(s["title"]), s["artist"]).split("|", 1)
        groups[title].setdefault(artist, key)
    shared = [list(g.values()) for g in groups.values() if len(g) > 1]
    shared.sort(key=lambda g: (-len(g), -sum(songs[k]["count"] for k in g), g[0]))
    return [{"title": base_title(songs[g[0]]["title"]), "songs": g} for g in shared[:6]]


def _seasons(songs: dict, seasons: list[tuple[str, int]]) -> dict:
    """Rank songs by how much they belong to one season.

    The unit is one season of one year ("winter 2024"), not a month, so a song
    that stayed for three months of a single winter does not beat one that
    came back every winter. A song needs at least two years. The score is the share of that season's years the
    song appeared in, minus the share of all other seasons it appeared in.
    """
    every = set(seasons)
    out = {}
    for season in SEASONS:
        inside = {x for x in every if x[0] == season}
        outside = every - inside
        rows = []
        for key, s in songs.items():
            hit = {seasons[i] for i in s["months"]}
            a, b = len(hit & inside), len(hit & outside)
            if a < 2:  # one good winter is not a pattern
                continue
            score = a / len(inside) - (b / len(outside) if outside else 0)
            if score > 0:
                rows.append({"song": key, "score": score, "years": a, "elsewhere": b, "months": sum(seasons[i][0] == season for i in s["months"])})
        rows.sort(key=lambda r: (-r["score"], -r["months"], r["song"]))
        out[season] = {"total": len(inside), "others": len(outside), "songs": rows[:5]}
    return out


def _twins(similarity, when) -> list[dict]:
    """The most alike pairs of playlists at least three months apart."""
    n = len(when)
    pairs = [(similarity[i][j], i, j) for i in range(n) for j in range(i + 1, n) if when[j] - when[i] >= 3 and similarity[i][j] > 0]
    pairs.sort(key=lambda x: (-x[0], x[1], x[2]))
    return [{"a": i, "b": j, "similarity": s} for s, i, j in pairs[:5]]


def _extremes(rows: list[dict]) -> dict | None:
    """Months with the largest and smallest share of never-seen-before songs."""
    if len(rows) < 3:
        return None
    later = range(1, len(rows))  # every song in the first month is new
    return {"most": max(later, key=lambda i: (rows[i]["new_share"], rows[i]["new"])),
            "least": min(later, key=lambda i: (rows[i]["new_share"], rows[i]["new"]))}


def _eras(songs, playlists_keys) -> list[dict]:
    """Split the timeline into stretches that share the same artists.

    Months are compared by artist, because individual songs come and go too
    fast to mark out an era. Every split is scored by adding up, for each pair
    of months inside a stretch, how much more alike they are than an average
    pair. Dynamic programming finds the best split, so the number of eras
    comes from the data. An era lasts at least three months.

    Any timeline can be cut into pieces, so the split is kept only if it
    scores higher than the best split of every one of 40 random reorderings
    of the months (p < 0.025).
    """
    n = len(playlists_keys)
    if n < 9:
        return []
    counts = [Counter(k.split("|", 1)[1] for k in keys) for keys in playlists_keys]
    norms = [math.sqrt(sum(v * v for v in c.values())) for c in counts]
    alike = [[sum(v * counts[j][a] for a, v in counts[i].items()) / (norms[i] * norms[j]) for j in range(n)] for i in range(n)]
    usual = sum(alike[i][j] for i in range(n) for j in range(i)) / (n * (n - 1) / 2)

    score, bounds = _best_split(alike, usual, list(range(n)))
    if len(bounds) < 2:
        return []
    rng = random.Random(0)  # fixed, so the same playlists always give the same eras
    order = list(range(n))
    for _ in range(40):
        rng.shuffle(order)
        if _best_split(alike, usual, order)[0] >= score:
            return []

    def defining(at_of: dict, a: int, b: int) -> list:
        """What is most common inside a..b and least common outside it."""
        length = b - a + 1

        def rank(item):
            inside = sum(a <= m <= b for m in at_of[item])
            return (-(inside / length - (len(at_of[item]) - inside) / (n - length)), -inside, str(item))

        return sorted((x for x, at in at_of.items() if any(a <= m <= b for m in at)), key=rank)[:3]

    song_at = {k: s["months"] for k, s in songs.items()}
    artist_at, label = defaultdict(set), {}
    for key, s in songs.items():
        artist_at[key.split("|", 1)[1]].update(s["months"])
        label.setdefault(key.split("|", 1)[1], s["artist"])
    return [{"start": a, "end": b, "songs": defining(song_at, a, b), "artists": [label[x] for x in defining(artist_at, a, b)]} for a, b in bounds]


def _best_split(alike, usual: float, order: list[int], shortest: int = 3) -> tuple[float, list[tuple[int, int]]]:
    n = len(order)
    best = [0.0] + [float("-inf")] * n
    cut = [0] * (n + 1)
    gain = [0.0] * n  # gain[i]: score of one era running from i to the current month
    for j in range(n):
        row, running = alike[order[j]], 0.0
        for i in range(j - 1, -1, -1):
            running += row[order[i]] - usual
            gain[i] += running
        for start in range(0, j + 2 - shortest):
            if best[start] + gain[start] > best[j + 1]:
                best[j + 1], cut[j + 1] = best[start] + gain[start], start
    bounds, end = [], n
    while end > 0:
        bounds.append((cut[end], end - 1))
        end = cut[end]
    return best[n], bounds[::-1]


def _years(names, playlists_keys, winners, songs, rows) -> list[dict]:
    out = []
    for year in sorted({m[:4] for m in names}):
        at = [i for i, m in enumerate(names) if m[:4] == year]
        counts = Counter(k for i in at for k in playlists_keys[i])
        artists = defaultdict(set)
        for i in at:
            for k in playlists_keys[i]:
                artists[songs[k]["artist"]].add(i)
        top = min(counts, key=lambda k: (-counts[k], -sum(winners[i] == k for i in at), songs[k]["months"][0], k))
        artist = min(artists, key=lambda a: (-len(artists[a]), a))
        out.append({
            "year": year, "months": len(at), "songs": len(counts), "song": top, "song_months": counts[top],
            "artist": artist, "artist_months": len(artists[artist]),
            "varied": max((i for i in at if rows[i]["size"] >= 5), key=lambda i: (rows[i]["variety"], rows[i]["size"]), default=None),
            "at": at,
            "discovered": sum(songs[k]["months"][0] in at for k in counts),
        })
    return out
