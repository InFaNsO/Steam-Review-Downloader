# Steam Review Downloader

A small Python tool that downloads **all reviews** for any Steam game, given its store URL or app ID. Ships with both a modern dark-themed GUI and a command-line interface.

![Python](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

---

## Features

- **Full coverage** — walks every page via cursor pagination; no artificial cap
- **GUI & CLI** — dark-themed desktop app or scriptable command line
- **Three export formats** — JSON array, JSONL (one record per line), CSV
- **Filters** — language, sentiment (positive / negative), purchase type, off-topic reviews
- **Stream-writes to disk** — memory usage stays flat even for million-review games
- **Resilient** — exponential-backoff retries on transient API errors; stop mid-run and keep what was collected
- **No third-party dependencies for the CLI** — pure Python standard library

---

## Requirements

| | CLI | GUI |
|---|---|---|
| Python | 3.10+ | 3.10+ |
| External packages | none | `customtkinter` |

---

## Installation

```bash
git clone https://github.com/InFaNsO/Steam-Review-Downloader.git
cd Steam-Review-Downloader

# GUI only — install the one dependency
pip install customtkinter
```

---

## Usage

### GUI

```bash
python ui.py
```

1. Paste a Steam store URL or bare app ID into the top field and click **Look up** to confirm the game.
2. Adjust filters (language, review type, purchase type, max reviews).
3. Choose an export format and pick a save destination with **Browse…**
4. Click **▶ Download**. Progress is shown live in the log area.
5. Click **Open folder** when done to open the output file in Explorer / Finder.

### CLI

```bash
# Any Steam store URL works
python steam_reviews.py https://store.steampowered.com/app/570/Dota_2/

# Or just the numeric app ID
python steam_reviews.py 570

# Export as JSONL, English reviews only, max 10 000
python steam_reviews.py 570 --language english --max 10000 --out dota2.jsonl

# Also write a CSV alongside the JSONL
python steam_reviews.py 620 --csv
```

#### CLI options

| Flag | Default | Description |
|---|---|---|
| `--out PATH` | `<appid>_reviews.jsonl` | Output file path |
| `--csv` | off | Also write a flattened CSV |
| `--language` | `all` | e.g. `english`, `schinese`, `russian` … |
| `--review-type` | `all` | `all` / `positive` / `negative` |
| `--purchase-type` | `all` | `all` / `steam` / `non_steam_purchase` |
| `--max N` | unlimited | Stop after N reviews |
| `--delay S` | `0.3` | Seconds between API pages |
| `--include-offtopic` | off | Include review-bomb / off-topic reviews |

Run `python steam_reviews.py --help` for the full reference.

---

## Output formats

### JSON array (`.json`)
A standard JSON file containing an array of review objects. Easy to load in any language.

```python
import json
reviews = json.load(open("570_reviews.json"))
```

### JSONL (`.jsonl`)
One JSON object per line — ideal for large datasets and streaming processing.

```python
import json
reviews = [json.loads(line) for line in open("570_reviews.jsonl")]
```

### CSV (`.csv`)
Flattened tabular format. Key columns: `recommendationid`, `voted_up`, `votes_up`, `review`, `author_*`, `timestamp_created`, `language`, `steam_purchase`, and more.

---

## Review object structure

Each review contains (among other fields):

| Field | Description |
|---|---|
| `recommendationid` | Unique review ID |
| `voted_up` | `true` = positive, `false` = negative |
| `votes_up` / `votes_funny` | Helpfulness vote counts |
| `weighted_vote_score` | Steam's helpfulness score (0–1) |
| `review` | Full review text |
| `language` | Language code |
| `timestamp_created` | Unix timestamp of submission |
| `steam_purchase` | Whether the reviewer bought on Steam |
| `author.steamid` | Reviewer's Steam ID |
| `author.playtime_forever` | Total playtime in minutes |

---

## How it works

Steam exposes a public `appreviews` endpoint:

```
GET https://store.steampowered.com/appreviews/{appid}?json=1&filter=recent&cursor=*
```

The `filter=recent` mode is the only one that supports full cursor-based pagination — the default helpfulness sort silently truncates after a few thousand reviews. The script walks pages (100 reviews each) by following the `cursor` field in each response until it stops advancing.

---

## Notes

- **Large games**: Dota 2, CS2, and similar titles have millions of reviews. A full download can take hours. Use `--max` or `--language english` to scope it down.
- **Rate limiting**: the default 0.3 s delay between pages is polite. Reduce it carefully; Steam may throttle aggressive scrapers.
- **Off-topic reviews**: Steam can flag reviews as off-topic (review bombs etc.) and excludes them from scores. They are excluded by default; pass `--include-offtopic` / check the GUI box to include them.

---

## License

MIT — see [LICENSE](LICENSE).
