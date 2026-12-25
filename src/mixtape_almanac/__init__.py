"""Statistics from monthly playlists."""

from .bridge import compute, make_setup
from .loaders import LoadError, load, load_files
from .names import detect, parse_name
from .songs import Playlist, Track, song_key

__version__ = "0.1.0"
__all__ = ["LoadError", "Playlist", "Track", "compute", "detect", "load", "load_files", "make_setup", "parse_name", "song_key"]
