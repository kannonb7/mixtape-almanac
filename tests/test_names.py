import pytest

from mixtape_almanac import Playlist, Track, detect, parse_name


def playlists(*names, added=""):
    return [Playlist(n, n, [Track("Song", "Artist", added=added)]) for n in names]


@pytest.mark.parametrize("name, month, year", [
    ("May 2022", 5, 2022), ("mar22", 3, 2022), ("MARCH '22", 3, 2022), ("2022 march", 3, 2022), ("22mar", 3, 2022),
    ("sept.24", 9, 2024), ("\u2728 april \u201924 \u2728", 4, 2024), ("Jul 24 \U0001f30a", 7, 2024),
    ("03/22", 3, 2022), ("2022-03", 3, 2022), ("07-2021", 7, 2021), ("22.03", 3, 2022), ("0322", 3, 2022), ("202203", 3, 2022),
    ("ao\u00fbt 24", 8, 2024), ("M\u00e4rz 2020", 3, 2020), ("mayo 2024", 5, 2024), ("2023\u5e744\u6708", 4, 2023),
    ("12 may 2022", 5, 2022), ("may 22 2023", 5, 2023), ("mar mix, may 2023 edition", 5, 2023),
])
def test_reads_month_and_year(name, month, year):
    best = parse_name(name, latest_year=2027)[0]
    assert (best.month, best.year) == (month, year)


@pytest.mark.parametrize("name", ["gym", "Summer 22", "Best of 2019", "2022", "marching band", "decades", "13/45", ""])
def test_ignores_names_without_a_month(name):
    assert parse_name(name, latest_year=2027) == []


def test_lookalikes_are_not_used():
    found = detect(playlists("January 2023", "February 2023", "March 2023", "songs I may like", "Bruno Mars 2022", "Roadtrip July 2023"))
    assert [k for k, v in found.items() if v["use"]] == ["January 2023", "February 2023", "March 2023"]
    assert found["Roadtrip July 2023"]["month"] == "2023-07"  # offered as a suggestion


def test_shared_pattern_is_accepted():
    found = detect(playlists("jan vibes 23", "feb vibes 23", "mar vibes 23", "may flowers 23"))
    assert [v["use"] for v in found.values()] == [True, True, True, False]


def test_mixed_styles_all_count():
    assert all(v["use"] for v in detect(playlists("May 2022", "jun22", "07/22", "2022-08")).values())


def test_number_order_follows_the_clear_names():
    # 11/12 alone could be Nov 2012 or Dec 2011. The others show that the year comes first.
    assert detect(playlists("11/12", "13/05", "14/06"))["11/12"]["month"] == "2011-12"
    assert detect(playlists("11/12", "05/13", "06/14"))["11/12"]["month"] == "2012-11"


@pytest.mark.parametrize("name, added, month", [
    ("March", "2024-03-04", "2024-03"), ("January", "2023-12-30", "2024-01"), ("December", "2024-01-02", "2023-12"),
])
def test_missing_year_comes_from_dates(name, added, month):
    assert detect(playlists(name, added=added))[name]["month"] == month


def test_missing_year_without_dates_is_not_used():
    assert not detect(playlists("March"))["March"]["use"]


def test_one_playlist_per_month():
    found = detect(playlists("May 2022", "June 2022", "July 2022", "may22"))
    assert found["May 2022"]["use"] and not found["may22"]["use"]
    assert "already covers" in found["may22"]["note"]


def test_lone_four_digit_number_is_not_a_month():
    assert not detect(playlists("0322"))["0322"]["use"]
    assert all(v["use"] for v in detect(playlists("0322", "0422", "0522")).values())
