import io
import json
import zipfile

import pytest

from mixtape_almanac import LoadError, load, load_files, song_key


@pytest.mark.parametrize("a, b", [
    ("Dreams - 2004 Remaster", "Dreams"), ("Dreams (Remastered 2011)", "dreams"), ("Hey (feat. Someone)", "Hey"),
    ("Hey feat. Someone", "Hey"), ("Caf\u00e9", "Cafe"), ("One (Deluxe Edition) [Explicit]", "One"), ("One - Single Version", "One"),
    ("Rock & Roll", "Rock and Roll"), ("Don\u2019t Go", "Don't Go"), ("One - Radio Edit", "One"),
])
def test_same_song(a, b):
    assert song_key(a, "X") == song_key(b, "X")


@pytest.mark.parametrize("a, b", [
    ("One - Live", "One"), ("One (Acoustic)", "One"), ("One (Somebody Remix)", "One"), ("Style (Taylor's Version)", "Style"),
    ("\u30d0\u30b9", "\u30cf\u30b9"), ("\u00f7", "+"), ("One, Pt. 1", "One, Pt. 2"),
])
def test_different_songs(a, b):
    assert song_key(a, "X") != song_key(b, "X")


def test_artist_matters_and_symbol_names_survive():
    assert song_key("Hello", "A") != song_key("Hello", "B")
    assert song_key("Hello", "!!!") != song_key("Hello", "???")


EXPORT = {"playlists": [{"name": "May 2022", "items": [
    {"track": {"trackName": "A", "artistName": "X", "albumName": "", "trackUri": "spotify:track:123"}, "addedDate": "2022-05-01"},
    {"track": None, "episode": {"episodeName": "Podcast"}, "addedDate": "2022-05-01"},
    {"track": None, "localTrack": {"uri": "spotify:local:Some+One:Album:My+Song:200"}, "addedDate": "2022-05-02"},
]}, {"name": "May 2022", "items": None}]}


def zipped(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buffer.getvalue()


def test_reads_the_export_zip():
    first, second = load_files({"data.zip": zipped({"Spotify Account Data/Playlist1.json": json.dumps(EXPORT), "Spotify Account Data/Userdata.json": "{}"})})
    assert [(t.title, t.artist, t.added) for t in first.tracks] == [("A", "X", "2022-05-01"), ("My Song", "Some One", "2022-05-02")]
    assert first.id != second.id and second.tracks == []


def test_reads_csv(tmp_path):
    (tmp_path / "may_2022.csv").write_text('Track Name,Artist Name(s),Added At\n"A, B",X,2022-05-01T10:00:00Z\n', "utf-8")
    (tmp_path / "all.csv").write_text("Playlist,Song,Artist\njun22,C,Y\njul22,D,Z\n", "utf-8")
    assert {p.name: [t.title for t in p.tracks] for p in load(tmp_path)} == {"may 2022": ["A, B"], "jun22": ["C"], "jul22": ["D"]}


@pytest.mark.parametrize("files, message", [
    ({"x.zip": zipped({"StreamingHistory_music_0.json": "[]"})}, "Account data"),
    ({"x.zip": b"PK\x03\x04broken"}, "damaged"),
    ({"Playlist1.json": b"{oops"}, "not valid JSON"),
])
def test_unusable_files_explain_themselves(files, message):
    with pytest.raises(LoadError, match=message):
        load_files(files)
