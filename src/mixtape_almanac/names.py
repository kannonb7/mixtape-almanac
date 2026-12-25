"""Work out which month a playlist is for, from its name.

``parse_name`` looks at one name. ``detect`` looks at all of them together,
because the pattern most names share is what separates "May 2022" (a month)
from "songs I may like" (not a month).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

MIN_YEAR = 2006  # Spotify was founded in 2006; nothing earlier is a playlist month
SHARED = 3  # a naming pattern counts once this many different months use it

_MONTH_WORDS = {
    1: "january jan januar janvier enero ene gennaio janeiro januari",
    2: "february feb februar fevrier febrero febbraio fevereiro februari",
    3: "march mar marz maerz mars marzo marco maart mrt",
    4: "april apr avril avr abril abr aprile",
    5: "may mai mayo maggio maio mei",
    6: "june jun juni juin junio giugno junho",
    7: "july jul juli juillet juil julio luglio julho",
    8: "august aug aout agosto augustus",
    9: "september sep sept septembre septiembre settembre setembro",
    10: "october oct oktober okt octobre octubre ottobre outubro oktober",
    11: "november nov novembre noviembre novembro",
    12: "december dec dezember dez decembre diciembre dicembre dezembro",
}
MONTHS = {word: number for number, words in _MONTH_WORDS.items() for word in words.split()}

_TOKEN = re.compile(r"[^\W\d_]+|\d+")
_NUMERIC = re.compile(r"(?<!\d)(\d{4}|\d{1,2})\s*[-/._\\|]\s*(\d{4}|\d{1,2})(?!\d)(?!\s*[-/._\\|]\s*\d)")
_COMPACT = re.compile(r"(?<!\d)(\d{6}|\d{4})(?!\d)")
_CJK = re.compile(r"(?:(\d{4}|\d{2})\s*年)?\s*(\d{1,2})\s*月")


def fold(text: str) -> str:
    """Lower-case, drop Latin accents, unify digits and full-width letters."""
    text = unicodedata.normalize("NFKD", text).casefold()
    text = "".join(c for c in text if not "\u0300" <= c <= "\u036f")
    return unicodedata.normalize("NFC", text)


@dataclass(frozen=True)
class Reading:
    """One possible interpretation of a playlist name."""

    month: int
    year: int | None
    pattern: str  # the name with month and year swapped for placeholders
    extra: str  # whatever words were left over
    order: str = ""  # "my" or "ym" for names that are all numbers
    compact: bool = False  # "0322": easy to mistake for something else


def _year(digits: str, latest: int) -> int | None:
    if len(digits) not in (2, 4):
        return None
    value = int(digits) + (2000 if len(digits) == 2 else 0)
    return value if MIN_YEAR <= value <= latest else None


def _reading(text: str, spans: list[tuple[int, int, str]], month: int, year: int | None, **kw) -> Reading:
    """Build a Reading, replacing the matched spans by their placeholders."""
    out, pos = [], 0
    for start, end, label in sorted(spans):
        out += _TOKEN.findall(text[pos:start]) + [label]
        pos = end
    out += _TOKEN.findall(text[pos:])
    words = ["#" if w.isdigit() else w for w in out]
    extra = " ".join(w for w in words if w not in ("{month}", "{year}"))
    return Reading(month, year, " ".join(words), extra, **kw)


def parse_name(name: str, latest_year: int | None = None) -> list[Reading]:
    """Return every plausible reading of ``name``, best first."""
    latest = latest_year or date.today().year + 1
    text = fold(name)

    if m := _CJK.search(text):
        month, year = int(m[2]), _year(m[1], latest) if m[1] else None
        if 1 <= month <= 12:
            return [_reading(text, [(m.start(), m.end(), "{month}")], month, year)]

    tokens = [(t.start(), t.end(), t.group()) for t in _TOKEN.finditer(text)]
    found = [(i, MONTHS[t[2]]) for i, t in enumerate(tokens) if t[2] in MONTHS]
    if found:
        # With several month words ("Mar mix, May edition"), prefer one that has a year beside it.
        def years_for(i: int) -> list[tuple[int, int, int]]:
            options = []
            for j, (_, _, word) in enumerate(tokens):
                if word.isdigit() and (y := _year(word, latest)):
                    options.append((0 if len(word) == 4 else 1, abs(j - i) * 2 - (j > i), j))
            return sorted(options)

        best = None
        for i, month in found:
            options = years_for(i)
            rank = options[0][:2] if options else (9, 9)
            if best is None or rank < best[0]:
                best = (rank, i, month, options[0][2] if options else None)
        _, i, month, j = best
        spans = [(tokens[i][0], tokens[i][1], "{month}")]
        year = None
        if j is not None:
            spans.append((tokens[j][0], tokens[j][1], "{year}"))
            year = _year(tokens[j][2], latest)
        return [_reading(text, spans, month, year)]

    readings = []

    def add(start: int, end: int, month: str, year: str, order: str, compact: bool = False) -> None:
        y = _year(year, latest)
        if y and 1 <= int(month) <= 12:
            readings.append(_reading(text, [(start, end, "{month}")], int(month), y, order=order, compact=compact))

    if m := _NUMERIC.search(text):
        add(m.start(), m.end(), m[1], m[2], "my")
        add(m.start(), m.end(), m[2], m[1], "ym")
    elif m := _COMPACT.search(text):
        d = m[1]
        add(m.start(), m.end(), d[:2], d[2:], "my", True)
        add(m.start(), m.end(), d[-2:], d[:-2], "ym", True)
    return readings


def _year_from_dates(month: int, dates: list[str]) -> int | None:
    """Pick the year for a playlist called just "March", from when songs were added."""
    votes = Counter()
    for d in dates:
        try:
            y, m = int(d[:4]), int(d[5:7])
        except ValueError:
            continue
        # The nearest March to the date the song was added.
        offset = (month - m + 6) % 12 - 6
        votes[y + (m + offset - 1) // 12] += 1
    return votes.most_common(1)[0][0] if votes else None


def ym(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def detect(playlists: list, latest_year: int | None = None) -> dict[str, dict]:
    """Guess the month for every playlist.

    Returns ``{playlist.id: {"month": "2022-05" or None, "use": bool, "note": str}}``.
    ``use`` is True only for confident matches. Everything else is a suggestion
    for the person to accept or change.
    """
    options = {p.id: parse_name(p.name, latest_year) for p in playlists}

    # "03/04" can be read two ways. Go with whichever order the unambiguous names use.
    votes = Counter(r[0].order for r in options.values() if len(r) == 1 and r[0].order)
    prefer = "ym" if votes["ym"] > votes["my"] else "my"
    chosen: dict[str, Reading | None] = {}
    for pid, readings in options.items():
        chosen[pid] = next((r for r in readings if r.order in ("", prefer)), readings[0] if readings else None)

    result, dated = {}, {}
    for p in playlists:
        r = chosen[p.id]
        if r is None:
            result[p.id] = {"month": None, "use": False, "note": ""}
            continue
        year, inferred = r.year, False
        if year is None:
            year, inferred = _year_from_dates(r.month, [t.added for t in p.tracks if t.added]), True
        dated[p.id] = (year, r.month, inferred)

    shared = defaultdict(set)
    for pid, (year, month, _) in dated.items():
        shared[chosen[pid].pattern].add((year, month))
    size = {pattern: len(months) for pattern, months in shared.items()}

    for p in playlists:
        if p.id not in dated:
            continue
        r, (year, month, inferred) = chosen[p.id], dated[p.id]
        popular = size[r.pattern] >= SHARED
        if year is None:
            note = "Has a month but no year" if popular or not r.extra else ""
            result[p.id] = {"month": None, "use": False, "note": note}
        elif r.compact and not popular:
            result[p.id] = {"month": None, "use": False, "note": ""}
        elif popular or not r.extra:
            note = "Year worked out from when songs were added" if inferred else ""
            result[p.id] = {"month": ym(year, month), "use": bool(p.tracks), "note": note if p.tracks else "Empty playlist"}
        elif inferred:
            result[p.id] = {"month": None, "use": False, "note": ""}
        else:
            result[p.id] = {"month": ym(year, month), "use": False, "note": "Named differently from your other months"}

    # One playlist per month: keep the one whose naming pattern is most common, then the longest.
    claims = defaultdict(list)
    for p in playlists:
        if result[p.id]["use"]:
            claims[result[p.id]["month"]].append(p)
    for same in claims.values():
        same.sort(key=lambda p: (-size[chosen[p.id].pattern], -len(p.tracks)))
        for p in same[1:]:
            result[p.id].update(use=False, note=f"\u201c{same[0].name}\u201d already covers this month")
    return result
