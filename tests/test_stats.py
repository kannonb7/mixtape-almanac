import json
import random

import pytest

from mixtape_almanac import Playlist, Track, compute, load_files, make_setup
from mixtape_almanac.cli import main
from mixtape_almanac.report import build_report
from mixtape_almanac.sample import sample_details, sample_export
from mixtape_almanac.stats import _eras, compute as run, season_of


def build(months, **options):
    """``{"2022-05": "A B C"}``: one-letter songs, first one listed first in the playlist."""
    lists = [Playlist(m, m, [Track(x, "artist " + x) for x in songs.split()]) for m, songs in months.items()]
    d = run(lists, {p.id: p.name for p in lists}, **options)
    d["by"] = {s["title"]: s for s in d["songs"].values()}
    return d


def titles(d, keys):
    return [d["songs"][k]["title"] for k in keys]


def test_counts_once_per_month_and_ranks():
    d = build({"2022-01": "A A B", "2022-02": "B C", "2022-03": "B A"})
    assert d["by"]["A"]["count"] == 2 and d["by"]["B"]["count"] == 3
    assert titles(d, d["leaderboard"]) == ["B", "A", "C"]
    assert d["summary"]["songs"] == 3 and d["summary"]["one_month_songs"] == 1


def test_streak_and_comeback():
    d = build({"2022-01": "A", "2022-02": "A", "2022-03": "B", "2022-04": "B", "2022-05": "A B", "2022-06": "A B", "2022-07": "A B"})
    assert d["by"]["A"]["streak"] == {"start": 4, "end": 6, "length": 3}
    assert d["by"]["A"]["comeback"] == {"left": 1, "back": 4, "away": 2}
    assert d["by"]["B"]["streak"]["length"] == 5 and d["by"]["B"]["comeback"] is None
    assert [x["length"] for x in d["current_streaks"]] == [5, 3]


def test_skipped_month_and_streaks():
    months = {"2022-01": "A", "2022-02": "A", "2022-04": "A"}
    kept, broken = build(months), build(months, gaps_break_streaks=True)
    assert kept["summary"]["gaps"] == ["2022-03"]
    assert kept["by"]["A"]["streak"]["length"] == 3
    assert broken["by"]["A"]["streak"]["length"] == 2
    assert kept["by"]["A"]["comeback"] is None and broken["by"]["A"]["comeback"] is None  # it never missed a playlist


def test_skipped_month_ends_current_streak_when_asked():
    months = {"2022-01": "A", "2022-02": "A", "2022-04": "A", "2022-05": "A"}
    assert build(months)["current_streaks"][0]["length"] == 4
    assert build(months, gaps_break_streaks=True)["current_streaks"][0]["length"] == 2


def test_song_of_the_month_rules():
    months = {"2022-01": "A B", "2022-02": "C A", "2022-03": "A D"}
    assert titles(build(months), [m["sotm"] for m in build(months)["months"]]) == ["A", "C", "A"]
    d = build(months, sotm="last")
    assert titles(d, [m["sotm"] for m in d["months"]]) == ["B", "A", "D"]
    assert build(months, sotm="none")["sotm"] is None
    d = build(months, sotm_picks={"2022-01": 1, "2022-02": -1})
    assert [m["sotm"] and d["songs"][m["sotm"]]["title"] for m in d["months"]] == ["B", None, "A"]


def test_song_of_the_month_numbers():
    d = build({"2022-01": "A B", "2022-02": "A C", "2022-03": "B C", "2022-04": "D C"})
    s = d["sotm"]
    assert s["winners"] == 3 and s["instant"] == 2  # A and D at once, B after two months
    assert (s["gone_next_month"], s["judged"]) == (2, 3)  # A left after February, B after March
    assert s["slow_burns"][0]["waited"] == 2 and titles(d, s["never_won"]) == ["C"]


def test_seasons():
    assert season_of("2025-12") == ("winter", 2026) == season_of("2026-02")
    assert season_of("2025-07", "south") == ("winter", 2025)
    months = {f"{y}-{m:02d}": "X" for y in (2022, 2023, 2024) for m in range(1, 13)}
    for m in ("2022-07", "2023-07", "2024-08"):
        months[m] += " S"  # returns every summer
    for m in ("2023-06", "2023-07", "2023-08"):
        months[m] += " T"  # three months of a single summer
    summer = build(months)["seasons"]["summer"]
    assert [(r["song"][0], r["years"]) for r in summer["songs"]] == [("s", 3)]  # X never leaves, T never came back


def test_two_playlists_for_one_month_is_an_error():
    lists = [Playlist(x, x, [Track("A", "B")]) for x in ("one", "two")]
    with pytest.raises(ValueError, match="both set to 2022-01"):
        run(lists, {"one": "2022-01", "two": "2022-01"})


def fake_timeline(rng, breaks, months=48):
    """Months of 30 songs by 200 artists, with new favorites after every break."""
    favorites, songs, playlists = [], {}, []
    for i in range(months):
        if i in breaks:
            favorites = rng.sample(range(200), 30)
        keys = []
        for q in range(30):
            artist = rng.choice(favorites) if favorites and rng.random() < 0.5 else rng.randrange(200)
            keys.append(f"s{i}-{q}|{artist}")
            songs[keys[-1]] = {"months": [i], "artist": str(artist)}
        playlists.append(keys)
    return [e["start"] for e in _eras(songs, playlists)]


def test_eras_found_when_real_and_absent_when_not():
    assert fake_timeline(random.Random(1), (0, 15, 31)) == [0, 15, 31]
    assert sum(bool(fake_timeline(random.Random(s), ())) for s in range(20)) <= 3


def test_sample_end_to_end(tmp_path):
    lists = load_files({"Playlist1.json": json.dumps(sample_export()).encode()})
    setup = make_setup(lists, {"details": sample_details()})
    d = compute(lists, setup)
    assert d["summary"]["months"] == 47 and d["summary"]["gaps"] == ["2024-09"]
    top = d["songs"][d["leaderboard"][0]]
    assert (top["title"], top["count"], top["streak"]["length"]) == ("Vending Machine Heart", 16, 14)  # remaster merged
    assert sum(len(s["months"]) for s in d["songs"].values()) == sum(m["size"] for m in d["months"])
    assert main(["report", "sample", "-o", str(tmp_path / "r.html")]) == 0
    assert main(["detect", "sample", "-o", str(tmp_path / "c.json")]) == 0
    assert main(["report", "sample", "--setup", str(tmp_path / "c.json"), "-o", str(tmp_path / "r.json")]) == 0
    assert json.loads((tmp_path / "r.json").read_text("utf-8")) == json.loads(json.dumps(d))
    assert main(["report", str(tmp_path / "missing.zip")]) == 1


def test_saved_choices_win():
    lists = load_files({"Playlist1.json": json.dumps(sample_export()).encode()})
    setup = make_setup(lists, {"sotm": "last", "playlists": {"gym": {"month": "2024-09", "use": True}, "deleted playlist": {"use": True}}})
    assert setup["sotm"] == "last" and "deleted playlist" not in setup["playlists"]
    assert compute(lists, setup)["summary"]["gaps"] == []


def test_song_titles_cannot_inject_html():
    d = build({"2022-01": "</script><script>alert(1)</script>"})
    assert "<script>alert" not in build_report(d)


ID = "4uLU6hMCjMI75M1A2tKUQC"


@pytest.fixture
def library():
    return [Playlist("a", "2022-01", [Track("One", "X"), Track("Two", "Y")]),
            Playlist("b", "2022-02", [Track("Linked", "Z", uri=f"spotify:track:{ID}")]),
            Playlist("c", "2022-03", [])]


def with_song(library, song, pid="a", **rules):
    rows = {p.id: {"month": p.name, "use": bool(p.tracks) or p.id == pid} for p in library}
    rows[pid]["sotm"] = song
    return compute(library, {**rules, "playlists": rows})


def test_song_not_on_spotify(library):
    d = with_song(library, {"title": "Demo", "artist": "My Friend"})
    s = d["songs"][d["months"][0]["sotm"]]
    assert (s["title"], s["artist"], s["count"], s["wins"], s["uri"]) == ("Demo", "My Friend", 1, [0], "")
    assert d["months"][0]["size"] == 3  # counts as part of the month


def test_link_to_a_song_in_another_playlist(library):
    d = with_song(library, {"link": f"https://open.spotify.com/intl-es/track/{ID}?si=abc"})
    s = d["songs"][d["months"][0]["sotm"]]
    assert (s["title"], s["count"], s["wins"], s["uri"]) == ("Linked", 2, [0, 1], ID)


def test_link_to_an_unknown_song_needs_a_name(library):
    link = "spotify:track:" + "A" * 22
    with pytest.raises(ValueError, match="needs a title and an artist"):
        with_song(library, {"link": link})
    d = with_song(library, {"link": link, "title": "New", "artist": "N"})
    assert d["songs"][d["months"][0]["sotm"]]["uri"] == "A" * 22


def test_typed_song_already_in_the_playlist_is_not_doubled(library):
    d = with_song(library, {"title": "two (Remastered)", "artist": "y"})
    assert d["months"][0]["size"] == 2
    assert d["songs"][d["months"][0]["sotm"]]["title"] == "Two"


def test_empty_playlist_can_have_a_typed_song(library):
    assert with_song(library, {"title": "Demo", "artist": "F"}, pid="c")["summary"]["months"] == 3


def test_pick_and_none_rules(library):
    d = with_song(library, 1, sotm="pick")
    assert [m["sotm"] for m in d["months"]] == ["two|y", None]
    assert with_song(library, {"title": "", "artist": ""}, sotm="none")["sotm"] is None


@pytest.mark.parametrize("link, message", [
    ("https://spotify.link/abc", "Short"), (f"https://open.spotify.com/album/{ID}", "an album"),
    (f"https://open.spotify.com/playlist/{ID}", "a playlist"), ("hello", "song link"), ("https://open.spotify.com/track/short", "song link"),
])
def test_unusable_links_explain_themselves(library, link, message):
    with pytest.raises(ValueError, match=message):
        with_song(library, {"link": link})


def by_artist(months, **options):
    """``{"2022-05": "a1 a2 b1"}``: songs named by artist letter and number."""
    lists = [Playlist(m, m, [Track(x, x[0]) for x in songs.split()]) for m, songs in months.items()]
    return run(lists, {p.id: p.name for p in lists}, **options)


def test_variety_and_discovery():
    d = by_artist({"2022-01": "a1 a2 a3 a4 a5", "2022-02": "a1 a2 a3 a4 b1", "2022-03": "a1 b1 c1 d1 e1 f1", "2022-04": "a1 a2 b1 b2 c1 g1", "2022-05": "z1"})
    assert [round(m["variety"], 3) if m["variety"] is not None else None for m in d["months"]] == [0, 0.4, 1, 0.867, None]
    assert d["variety"]["most"] == [2, 3] and d["variety"]["least"] == [0, 1]  # one song is too few to judge
    assert [(i, d["months"][i]["new_artists"]) for i in d["variety"]["discovery"]] == [(2, 4), (1, 1), (3, 1), (4, 1)]
    assert (d["months"][1]["main_artist"], d["months"][1]["main_count"]) == ("a", 4)


def test_artist_records():
    d = by_artist({"2022-01": "a1 b1 b2 b3", "2022-02": "a2 b1", "2022-03": "a3 b4", "2022-04": "c1 b4", "2022-05": "c2 a1"})
    r, p = d["artist_records"], d["people"]
    assert r["takeovers"] == ["b"] and p["b"]["peak"] == {"month": 0, "count": 3}
    assert r["bridesmaids"] == ["b"]  # a and c have won
    assert [(a, p[a]["streak"]["length"]) for a in r["streaks"]] == [("b", 4), ("a", 3), ("c", 2)]
    assert p["a"]["songs"][0] == "a1|a" and p["a"]["wins"] == [0, 1, 2]
    assert by_artist({"2022-01": "a1", "2022-02": "a1"}, sotm="none")["artist_records"]["bridesmaids"] == []


def test_artist_streak_can_break_on_a_skipped_month():
    months = {"2022-01": "a1", "2022-02": "a2", "2022-04": "a3"}
    assert by_artist(months)["people"]["a"]["streak"]["length"] == 3
    assert by_artist(months, gaps_break_streaks=True)["people"]["a"]["streak"]["length"] == 2


def test_together():
    d = by_artist({"2022-01": "a1 b1 c1", "2022-02": "b1 a1 d1", "2022-03": "a1 c2 b2"})["together"]
    assert [(x["pair"], x["months"]) for x in d["artists"]] == [(("a", "b"), [0, 1, 2]), (("a", "c"), [0, 2]), (("b", "c"), [0, 2])]
    assert [(x["pair"], x["months"]) for x in d["songs"]] == [(("a1|a", "b1|b"), [0, 1])]


def test_pairs_with_less_time_apart_come_first():
    d = by_artist({"2022-01": "a1 b1 z1 y1", "2022-02": "a1 b1 z1 y1", "2022-03": "a1", "2022-04": "a1"})["together"]["songs"]
    assert d[0]["pair"] == ("b1|b", "y1|y") and d[-1]["pair"][0] == "a1|a"


def test_months_hosting_other_winners():
    d = build({"2022-01": "A B", "2022-02": "B A", "2022-03": "C A B", "2022-04": "D"})
    assert [(h["month"], titles(d, h["songs"])) for h in d["sotm"]["hosts"]] == [(2, ["A", "B"]), (0, ["B"]), (1, ["A"])]


def test_same_title_different_artist():
    lists = [Playlist("2022-01", "2022-01", [Track("Attitude", "a"), Track("ATTITUDE (Remix)", "b"), Track("Attitude - Live", "a"), Track("Other", "c")])]
    same = run(lists, {"2022-01": "2022-01"})["same_title"]
    assert [(x["title"], len(x["songs"])) for x in same] == [("Attitude", 2)]


def test_years_know_their_months():
    d = by_artist({"2022-12": "a1 a2 a3 a4 a5", "2023-01": "a1 a2 a3 b1 c1", "2023-02": "a1 b1 c1 d1 e1"})
    assert [(y["year"], y["at"], y["varied"]) for y in d["years"]] == [("2022", [0], 0), ("2023", [1, 2], 2)]


def test_artists_who_leave_and_return():
    months = {f"2022-{m:02d}": "z1" for m in range(1, 13)}
    for m in (1, 2, 9):
        months[f"2022-{m:02d}"] += " r1"  # returns after six months
    for m in (1, 2, 3, 4, 5):
        months[f"2022-{m:02d}"] += " g1"  # a regular who never came back
    d = by_artist({**months, "2023-01": "z1 n1", "2023-02": "z1 n1"})
    r, p = d["artist_records"], d["people"]
    assert p["r"]["gap"] == {"left": 1, "back": 8, "away": 6} and r["comebacks"] == ["r"]
    assert p["g"]["away"] == 9 and p["g"]["gap"] is None and r["ghosted"] == ["g"]
    assert r["newcomers"] == ["n"]
    assert r["winners"] == ["z"]


def test_a_month_without_a_playlist_is_not_an_absence():
    d = by_artist({"2022-01": "a1", "2022-06": "a1", "2022-07": "a1"})
    assert d["people"]["a"]["gap"] is None and d["artist_records"]["comebacks"] == []
