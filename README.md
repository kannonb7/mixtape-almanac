# Mixtape Almanac

If you make a Spotify playlist every month, this finds them and works out your longest streaks, biggest comebacks, seasonal favorites, songs of the month and more.

**[Open the webpage](https://kannonb7.github.io/mixtape-almanac/)** and choose "Try it with made-up playlists" to look around first.

![A report made from invented playlists](docs/screenshot.png)

It doesn't matter how you name your playlists or where your song of the month sits. You don't need Premium, a Spotify login or an API key, and your file never leaves your computer.

- [What you get](#what-you-get)
- [Step 1: get your Spotify data](#step-1-get-your-spotify-data)
- [Step 2: make your report](#step-2-make-your-report): on the webpage, or from the command line
- [When something doesn't fit](#when-something-doesnt-fit): odd names, missing songs, unfinished months
- [Fixing problems](#fixing-problems)
- [For developers](#for-developers)

## What you get

- **An intro** to tap through, then the full report
- **Calendar** of every song of the month. Press Replay to watch it fill in, or pick any song to light up the months it was in.
- **Front page**: your biggest stories as newspaper headlines, with an edition for every year
- **High scores**: an arcade table of the songs and artists you kept most, and the longest streaks
- **What happened next**: a departures board showing whether each song of the month came back, vanished, or took years to win
- **Superlatives**: yearbook awards for your artists, such as "Always the bridesmaid" and "Best disappearing act"
- **Around the year**: a wheel showing when an artist or song turns up, and the songs that belong to each season
- **The garden**: a flower for every month, with one petal per song
- **On this month**: what you were playing one, two and three years ago
- **Release dates and genres**: your oldest song of the month, which ones won the month they came out, and the most common genre of each month's winners
- **And more**: comebacks, eras, your most varied and most homogenous months, artists and songs that go together, and a searchable list of every song
- **Share cards**: a year recap, album track list, front page, garden or artist wheel, sized for a post or a phone wallpaper

Pick any artist to see their whole history.

![The front page section](docs/front-page.png)

![The garden section](docs/garden.png)

<img src="docs/recap.png" alt="A year recap card made from invented playlists" width="360">

## Step 1: get your Spotify data

1. Open your [Spotify privacy page](https://www.spotify.com/account/privacy/) and find the option to download your data.
2. Request **Account data**. The streaming history options don't include playlists.
3. Spotify emails you a link, usually within a few days. Download the `.zip`. There's no need to open it.

Already have your playlists as CSV files from another tool? Those work too. See [Using CSV files](#using-csv-files).

## Step 2: make your report

There are two ways. Both give the same report.

| | Webpage | Command line |
| --- | --- | --- |
| Best for | Most people | People comfortable with a terminal, or updating often |
| Install | Nothing | Python 3.10 or newer |
| Fixing months and songs | Menus on the page | A text file, or the page |

### Method 1: the webpage

1. Open the [webpage](https://kannonb7.github.io/mixtape-almanac/).
2. Drop Spotify's `.zip` on the page. The first time takes a few seconds, because it loads Python into your browser.
3. Say where your song of the month sits: first, last, different each time, or not something you do.
4. Check the list. Fix any month or song that looks wrong.
5. Choose **Make my almanac**.
6. Optional: under **Add genres and release dates**, choose **Look them up**. This takes a couple of minutes.
7. **Download this report** saves it as one file that opens in any browser, even offline.

Your changes are remembered in that browser. **Save these choices** also saves them as a file, which you can drop on the page together with your Spotify data, on any computer.

### Method 2: the command line

```bash
git clone https://github.com/kannonb7/mixtape-almanac
cd mixtape-almanac
pip install .
```

No git? On this page, choose **Code > Download ZIP**, unzip it, open a terminal in that folder and run `pip install .`

Then:

```bash
almanac report my_spotify_data.zip -o report.html             # make a report
almanac report my_spotify_data.zip -o report.html --details   # with genres and release dates
almanac report sample -o report.html                          # try it with made-up playlists
almanac serve                                                 # open the webpage on your own computer
```

| Option for `almanac report` | What it does |
| --- | --- |
| `-o report.html` | Where to save. End the name in `.json` for the raw numbers. |
| `--sotm last` | Where the song of the month sits: `first`, `last`, `pick` or `none` |
| `--setup choices.json` | Use saved choices, from the webpage or from `almanac detect` |
| `--details` | Look up genres and release dates |

To check or change the months without the webpage:

```bash
almanac detect my_spotify_data.zip -o choices.json   # see what it found, and save it
# edit choices.json, then:
almanac report my_spotify_data.zip --setup choices.json -o report.html
```

### About genres and release dates

Spotify's export has neither, so they come from [MusicBrainz](https://musicbrainz.org), an open music database, and only when you ask. Only the titles and artists of your songs of the month are sent. MusicBrainz allows one request a second, which is why it takes a while. Results are kept, so next time only new songs are looked up.

## When something doesn't fit

On the webpage, all of these are fixed on the page that lists your playlists. On the command line, they go in the choices file, which looks like this:

```json
{
  "sotm": "first",
  "hemisphere": "north",
  "gaps_break_streaks": false,
  "playlists": {
    "May 2022": {"month": "2022-05", "use": true},
    "spring forever": {"month": "2022-06", "use": true}
  }
}
```

You only need to list the playlists you want to change.

### Months

| Situation | Webpage | Choices file |
| --- | --- | --- |
| A monthly playlist wasn't found | Choose **Show other playlists** at the bottom of the list, then set its month and year | `"month": "2022-06", "use": true` |
| A playlist was wrongly taken for a month | Untick it | `"use": false` |
| The month or year is wrong | Change the menu or the year | `"month": "2023-06"` |
| Two playlists for one month | Untick one. Only one can count. | `"use": false` on one |
| The name has no year ("March") | The year comes from when songs were added. Check it. | `"month": "2023-03"` |
| Two playlists have the same name | Each has its own row | The second is called `"name (2)"` |
| You skipped a month | Nothing to do. Under **A month with no playlist**, choose whether it ends a streak. | `"gaps_break_streaks": true` |
| You live in the southern hemisphere | Set **Winter is in** to June | `"hemisphere": "south"` |

If you rename a playlist in Spotify, saved choices for the old name no longer apply to it.

### Songs of the month

| Situation | Webpage | Choices file |
| --- | --- | --- |
| It's always the last song | **Song of the month is** the last song | `"sotm": "last"` at the top |
| It's somewhere different each time | Choose **different each time**, then pick each one | `"sotm": "pick"` at the top, and a position for each playlist |
| One month breaks the rule | Pick the right song in that month's menu | `"sotm": 4` for the fifth song (counting starts at 0) |
| It isn't in the playlist | **Paste a Spotify link** | `"sotm": {"link": "https://open.spotify.com/track/..."}` |
| It isn't on Spotify at all | **Type a song that's not on Spotify** | `"sotm": {"title": "Demo", "artist": "My Friend"}` |
| You haven't decided yet, or a month has none | Choose **None** | `"sotm": -1` |
| You don't do songs of the month | Choose **not something I do** | `"sotm": "none"` at the top |

- A Spotify link doesn't contain the song's name. If the song is in any of your playlists the name is filled in for you. If not, add the title and artist too.
- Short share links (`spotify.link/...`) don't work. Open the link, then copy the address that starts with `open.spotify.com/track`.
- A song added by hand counts as part of that month everywhere, so it can have streaks and win more than once. Type it the same way each time. Capital letters and accents don't matter.

### Songs that look counted wrong

- **Remasters, deluxe versions and radio edits** count as the same song. **Live versions, remixes, acoustic versions and re-recordings** count as different songs.
- **A song listed twice** in one playlist counts once.
- **Podcast episodes** are left out. **Local files** are included when Spotify lists their title.
- **Collaborations** count for the first artist listed.
- **Genres describe the artist, not the song.** If an artist has no genre on MusicBrainz, their songs are left out of the genre section. Anyone can add missing genres there.
- **Release dates** are the earliest found. Before a lookup, the report has none, unless your file includes them.
- **An artist's name changed on Spotify**, or is written in two scripts? They count as two artists.

### Using CSV files

Use one file per playlist, where the file name is the playlist name, or one file with a `Playlist` column. Each needs a `Track Name` and an `Artist Name` column. `Added At`, `Track URI` and `Release Date` are used if they are there. Drop them all on the webpage at once, or give the command line the folder they are in.

## Fixing problems

### On the webpage

| What you see | What to do |
| --- | --- |
| "No playlists found" | You probably have the streaming history export. Request **Account data** instead. |
| "is damaged or did not finish downloading" | Download the `.zip` again. Spotify's link expires after a while, so you may need a new request. |
| "Could not load Python" | Check your connection, and turn off script or ad blockers for the page. Some work and school networks block `cdn.jsdelivr.net`. |
| "None of your playlist names look like months" | Tick your monthly playlists and set a month for each. |
| "Make my almanac" can't be pressed | A playlist needs fixing. Look for the red note under its name. |
| "MusicBrainz isn't answering" | Wait a few minutes and choose **Look them up** again. What was already found is kept. |
| Your changes weren't remembered | Private windows and some privacy settings forget them. Use **Save these choices**. |

### On the command line

| What you see | What to do |
| --- | --- |
| `pip: command not found` | Use `python3 -m pip install .` (on Windows, `py -m pip install .`) |
| `almanac: command not found` | Use `python3 -m mixtape_almanac` in place of `almanac` (on Windows, `py -m mixtape_almanac`) |
| `externally-managed-environment` | Run `python3 -m venv .venv`, then `source .venv/bin/activate`, then install again. Run the `activate` line again each time you open a new terminal. |
| `requires a different Python` | Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/) |
| "Python can't check secure connections" | On a Mac, open **Applications**, then the Python folder, and double-click **Install Certificates.command** |
| `Address already in use` | Something else is using that port. Try `almanac serve --port 8010` |
| "needs a month and a year" | A playlist in your choices file has `"use": true` but no `month` |
| "are both set to" | Two playlists in your choices file have the same month. Set `"use": false` on one. |

Still stuck? [Open an issue](https://github.com/kannonb7/mixtape-almanac/issues) with the message you see and an example of how you name your playlists. Please don't attach your Spotify data.

## How things are worked out

**Finding months.** Each name is searched for a month and a year: `May 2022`, `mar22`, `03/22`, `2022-03`, `✨ april '24 ✨`, `août 24`, `2023年4月`. Month names work in English, Spanish, French, German, Italian, Portuguese and Dutch. A name counts when it is nothing but a month, or when at least three different months share its pattern ("march vibes", "april vibes", "may vibes"). That is why "songs I may like" isn't taken for May. One-offs like "Roadtrip July 2023" are listed as suggestions. When names are only numbers, such as `11/12`, the order follows your clearer names.

**Seasons.** A song's score is the share of that season's years it appeared in, minus the share of all other seasons it appeared in. It has to come back in at least two different years.

**Eras.** Months are grouped by shared artists. The split is only shown if it beats 40 random shufflings of your months, so not everyone has eras.

**Variety.** The chance that two songs picked at random from a month are by different artists.

The report explains the rest under "How things are counted".

## For developers

```bash
pip install -e ".[dev]"
pytest
```

The package has no dependencies. The webpage runs the same Python package in the browser with Pyodide.

```python
import mixtape_almanac as ma

playlists = ma.load("my_spotify_data.zip")
setup = ma.make_setup(playlists)      # finds the months; a plain dict you can edit
stats = ma.compute(playlists, setup)  # everything in the report, as a plain dict
```

| File | Purpose |
| --- | --- |
| `names.py` | finds the month in a playlist name |
| `songs.py` | decides when two tracks are the same song |
| `loaders.py` | reads Spotify's export and CSV files |
| `stats.py` | all the statistics |
| `details.py` | release dates and genres from MusicBrainz |
| `settings.py` | small files kept between runs |
| `bridge.py` | the steps shared by the webpage and command line |
| `web/app.js` | the webpage: opening files and checking months |
| `web/report.js` | the report |
| `web/scenes.js` | the themed sections, intro and share cards |

### Hosting your own copy

1. Fork this repository.
2. In `src/mixtape_almanac/details.py`, change `CONTACT` to your own address. MusicBrainz asks for a way to contact whoever runs an app.
3. In **Settings > Pages**, set **Source** to **GitHub Actions**.
4. In the **Actions** tab, run **Publish webpage**. After that it republishes whenever `main` changes.

## Credits

MIT license. The typefaces are Archivo, Playfair Display, Press Start 2P and Share Tech Mono (SIL Open Font License) and Yellowtail (Apache License 2.0). Their licenses are in `src/mixtape_almanac/web/fonts`. The webpage loads [Pyodide](https://pyodide.org) from jsDelivr. Genres and original release dates come from [MusicBrainz](https://musicbrainz.org/doc/About/Data_License).

Not affiliated with, or endorsed by, Spotify.
