"""Release dates and genres. The MusicBrainz answers follow the format in its documentation."""

import json

import pytest

from mixtape_almanac import Playlist, Track, compute, details, settings
from mixtape_almanac.bridge import Session
from mixtape_almanac.cli import main
from mixtape_almanac.details import Lookup, earliest, genres_of, match, match_artist
from mixtape_almanac.songs import base_title


def recording(title, artist, date, mbid="id-1", **extra):
    return {"score": 100, "title": title, "first-release-date": date, "artist-credit": [{"name": artist, "artist": {"id": mbid, "name": artist}}], **extra}


def test_earliest_prefers_exact_dates():
    assert earliest(["2001-05-01", "1977", "1977-02-04", "", "1978-01-01"]) == "1977-02-04"
    assert earliest(["1977-02", "1977"]) == "1977-02"
    assert earliest(["", "????"]) == ""


def test_match_ignores_other_songs_and_covers():
    data = {"recordings": [
        recording("Dreams", "Someone Else", "1950", "wrong"), recording("Dreams (live)", "The Band", "1960"), recording("Dreams Tonight", "The Band", "1961"),
        recording("Dreams", "The Band", "1990-01-01"), recording("dreams", "The Band", "1977-02-04"), recording("Dreams (remastered)", "The Band", "")]}
    assert match(data, "Dreams - 2004 Remaster", "The Band") == {"released": "1977-02-04", "artist": "id-1"}
    assert match(data, "Nothing", "Nobody") is None
    assert match({}, "Dreams", "The Band") is None


def test_match_finds_an_artist_credited_second():
    row = recording("Song", "Lead", "2020")
    row["artist-credit"].append({"name": "Guest", "artist": {"id": "id-2", "name": "Guest"}})
    assert match({"recordings": [row]}, "Song", "Guest")["artist"] == "id-2"


def test_genres_by_votes():
    data = {"genres": [{"name": "rock", "count": 5}, {"name": "pop", "count": 9}, {"name": "jazz", "count": 0}, {"name": "folk", "count": 5}, {"name": "blues", "count": 1}]}
    assert genres_of(data) == ["pop", "folk", "rock"]
    assert genres_of({}) == []


def drive(lookup, songs):
    asked = []
    while lookup.url:
        asked.append(lookup.url)
        lookup.answer(songs(lookup.url))
    return asked


def test_lookup_asks_once_per_song_and_artist():
    def answers(url):
        if "/artist/" in url:
            return {"genres": [{"name": "pop", "count": 2}]}
        return {"recordings": [recording("One", "A", "2020-01-01"), recording("Two", "A", "2021-01-01")]} if "Missing" not in url else {"recordings": []}

    songs = [("one|a", "One (feat. B)", "A", True), ("two|a", "Two", "A", True), ("missing|z", 'Missing "x"', "Z", False)]
    lookup = Lookup(songs)
    asked = drive(lookup, answers)
    assert [("artist" if "/artist/" in u else "song") for u in asked] == ["song", "artist", "song", "song"]
    assert "%22One%22%20AND%20artist%3A%22A%22" in asked[0] and "feat" not in asked[0]
    assert "Missing%20%5C%22x%5C%22" in asked[3]  # quotes are escaped
    assert lookup.details == {"songs": {"one|a": {"released": "2020-01-01", "artist": "id-1"}, "two|a": {"released": "2021-01-01", "artist": "id-1"}}, "artists": {"id-1": ["pop"]}}
    assert len(drive(Lookup(songs, lookup.details), answers)) == 1  # only the missing one is asked again


def test_song_missing_falls_back_to_the_artist():
    def answers(url):
        if "recording?" in url:
            return {"recordings": []}
        if "artist?" in url:
            return {"artists": [{"id": "x1", "name": "\uc774\uc815\ud604", "aliases": [{"name": "Lee Jung Hyun"}]}, {"id": "x2", "name": "Lee"}]}
        return {"genres": [{"name": "k-pop", "count": 1}]}

    lookup = Lookup([("s|lee jung hyun", "S", "Lee Jung Hyun", True), ("demo|lee", "Demo", "Lee", False)])
    asked = drive(lookup, answers)
    assert len(asked) == 4  # song, artist by name, genres, then only the song for the one not on Spotify
    assert lookup.details == {"songs": {"s|lee jung hyun": {"released": "", "artist": "x1"}}, "artists": {"x1": ["k-pop"]}}


def test_namesakes_are_not_guessed():
    two = {"artists": [{"id": "1", "name": "Nicole"}, {"id": "2", "name": "NICOLE"}]}
    assert match_artist(two, "Nicole") == "" and match_artist({}, "Nicole") == ""
    assert match_artist({"artists": [{"id": "1", "name": "Nicole"}, {"id": "2", "name": "N", "aliases": [{"name": "Nicole"}]}]}, "Nicole") == "1"


def test_another_version_gives_the_artist_but_no_date():
    data = {"recordings": [recording("Work (album mix)", "Kelly", "2007")]}
    assert match(data, "Work - Someone Radio Edit", "Kelly") == {"released": "", "artist": "id-1"}
    assert [base_title(t) for t in ("Work - Someone Radio Edit", "(It Goes Like) Nanana - Edit", "One, Op. 9: Dance")] == ["Work", "(It Goes Like) Nanana - Edit", "One, Op. 9: Dance"]


def test_january_first_means_only_the_year_is_known():
    a = stats({"2024-01": ("a", "2024-01-01"), "2024-02": ("b", "1994-01-01")}, {"b": ("1994-09-13", [])})["ages"]
    assert a["exact"] == 1 and a["same_month"] == [] and a["oldest"][0]["released"] == "1994-09-13"


def stats(months, found=None):
    """months: {"2024-01": (title, spotify date)}; found: {title: (date, genres)}"""
    lists = [Playlist(m, m, [Track(t, "artist " + t, released=d)]) for m, (t, d) in months.items()]
    extra = {"songs": {}, "artists": {}}
    for t, (date, genres) in (found or {}).items():
        extra["songs"][f"{t}|artist {t}"] = {"released": date, "artist": t}
        extra["artists"][t] = genres
    return compute(lists, {"playlists": {m: {"month": m, "use": True} for m in months}, "details": extra})["sotm"]


def test_ages():
    a = stats({"2024-01": ("a", "2024-01-20"), "2024-02": ("b", "1977"), "2024-03": ("c", "2023-03-01"), "2024-04": ("d", ""), "2024-05": ("e", "2025-01-01")})["ages"]
    assert (a["dated"], a["exact"], a["months"]) == (3, 2, 5)  # d is unknown; e's date is from a later re-release
    assert [x["song"][0] for x in a["same_month"]] == ["a"]
    assert [x["song"][0] for x in a["oldest"]] == ["b", "c", "a"]
    assert a["typical"] == 0
    assert [(x["decade"], x["count"]) for x in a["decades"]] == [(1970, 1), (1980, 0), (1990, 0), (2000, 0), (2010, 0), (2020, 2)]


def test_original_date_beats_the_remaster():
    assert stats({"2024-01": ("a", "2011-05-05")}, {"a": ("1977-02-04", [])})["ages"]["oldest"][0]["released"] == "1977-02-04"


def test_genre_of_each_calendar_month():
    months = {"2022-01": ("a", ""), "2023-01": ("b", ""), "2024-01": ("c", ""), "2023-02": ("d", ""), "2024-02": ("e", ""), "2024-03": ("f", "")}
    g = stats(months, {"a": ("", ["pop", "rock"]), "b": ("", ["pop"]), "c": ("", ["rock", "pop"]), "d": ("", ["jazz"]), "e": ("", ["folk"]), "f": ("", ["soul"])})["genres"]
    assert [(c["genre"], c["count"], c["winners"]) for c in g["calendar"][:4]] == [("pop", 3, 3), (None, 0, 2), ("soul", 1, 1), (None, 0, 0)]
    assert g["top"][0] == {"genre": "pop", "count": 3}


def test_nothing_known_means_no_section():
    s = stats({"2024-01": ("a", "")})
    assert s["ages"] is None and s["genres"] is None


def test_command_line_looks_up_and_remembers(tmp_path, monkeypatch, capsys):
    export = {"playlists": [{"name": "May 2022", "items": [{"track": {"trackName": "One", "artistName": "A"}}]}]}
    (tmp_path / "p.json").write_text(json.dumps(export), "utf-8")
    monkeypatch.setattr(settings, "folder", lambda: tmp_path / "settings")
    monkeypatch.setattr(details.time, "sleep", lambda s: None)
    asked = []

    def get(url, agent):
        asked.append(url)
        assert agent.startswith("MixtapeAlmanac/") and "(" in agent
        return {"genres": [{"name": "pop", "count": 1}]} if "/artist/" in url else {"recordings": [recording("One", "A", "2022-05-02")]}

    monkeypatch.setattr(details, "_get", get)
    for _ in range(2):
        assert main(["report", str(tmp_path / "p.json"), "--details", "-o", str(tmp_path / "r.json")]) == 0
    assert len(asked) == 2  # the second run had nothing left to ask
    s = json.loads((tmp_path / "r.json").read_text("utf-8"))["sotm"]
    assert len(s["ages"]["same_month"]) == 1 and s["genres"]["calendar"][4]["genre"] == "pop"
    monkeypatch.setattr(details, "_get", lambda *_: None)  # MusicBrainz is down: the report is still made
    export["playlists"][0]["items"][0]["track"]["trackName"] = "Two"
    (tmp_path / "p.json").write_text(json.dumps(export), "utf-8")
    assert main(["report", str(tmp_path / "p.json"), "--details", "-o", str(tmp_path / "r.html")]) == 0


@pytest.mark.parametrize("bad", ["", "<html>busy</html>", "[]"])
def test_webpage_survives_bad_answers(bad):
    s = Session()
    ok = lambda text: json.loads(text)["ok"]  # noqa: E731
    setup = json.dumps(ok(s.run("open", {"p.json": json.dumps({"playlists": [{"name": "May 2022", "items": [{"track": {"trackName": "One", "artistName": "A"}}]}]}).encode()}))["setup"])
    assert ok(s.run("details_start", setup))["total"] == 1
    end = ok(s.run("details_next", bad))
    assert end["url"] is None and end["details"] == {"songs": {}, "artists": {}}


def test_missing_certificates_are_explained(monkeypatch):
    import ssl
    import urllib.error

    def refuse(*_, **__):
        raise urllib.error.URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate"))

    monkeypatch.setattr(details.urllib.request, "urlopen", refuse)
    with pytest.raises(ValueError, match="Install Certificates"):
        details._get("https://musicbrainz.org/", "test")
