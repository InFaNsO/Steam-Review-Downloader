#!/usr/bin/env python3
"""
Steam Review Downloader

Give it any Steam store URL (or a bare app id) and it downloads *all* of a
game's reviews via Steam's public `appreviews` API, writing them to JSONL
(one review per line) and optionally CSV.

Uses only the Python standard library -- no `pip install` needed.

Examples
--------
    python steam_reviews.py https://store.steampowered.com/app/570/Dota_2/
    python steam_reviews.py 570 --csv
    python steam_reviews.py 620 --language english --review-type positive
    python steam_reviews.py 570 --out dota2_reviews.jsonl --max 5000
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API_TEMPLATE = "https://store.steampowered.com/appreviews/{appid}?{query}"
USER_AGENT = "steam-review-downloader/1.0 (+https://store.steampowered.com)"


def parse_appid(url_or_id: str) -> str:
    """Extract the numeric app id from a Steam store URL or a bare id."""
    s = url_or_id.strip()
    if s.isdigit():
        return s
    # Matches .../app/<id>/... in store, community, or steamcommunity URLs.
    m = re.search(r"/app/(\d+)", s)
    if m:
        return m.group(1)
    raise ValueError(
        f"Could not find an app id in {url_or_id!r}. "
        "Pass a URL like https://store.steampowered.com/app/570/... or a bare id like 570."
    )


def fetch_page(appid: str, cursor: str, params: dict, retries: int = 5) -> dict:
    """Fetch one page of reviews. Retries with backoff on transient errors."""
    query = dict(params)
    query["cursor"] = cursor
    url = API_TEMPLATE.format(appid=appid, query=urllib.parse.urlencode(query))

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("success") != 1:
                raise RuntimeError(f"API returned success={data.get('success')}")
            return data
        except (urllib.error.URLError, RuntimeError, json.JSONDecodeError) as e:
            last_err = e
            wait = 2 ** attempt
            print(f"  ! request failed ({e}); retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"Giving up after {retries} retries: {last_err}")


def download_reviews(appid: str, params: dict, max_reviews: int | None,
                     delay: float, on_progress=None):
    """Generator yielding every review dict, paginating via cursor.

    on_progress(count) is called after each completed page if provided;
    otherwise progress is printed to stderr (CLI behaviour).
    """
    cursor = "*"
    seen_cursors: set[str] = set()
    seen_ids: set[str] = set()
    total = 0

    while True:
        data = fetch_page(appid, cursor, params)
        reviews = data.get("reviews", [])
        if not reviews:
            break

        for r in reviews:
            rid = r.get("recommendationid")
            if rid in seen_ids:  # Steam occasionally repeats on cursor edges.
                continue
            seen_ids.add(rid)
            yield r
            total += 1
            if max_reviews is not None and total >= max_reviews:
                return

        next_cursor = data.get("cursor", "")
        # Stop if the cursor stops advancing (end of stream).
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor

        if on_progress is not None:
            on_progress(total)
        else:
            print(f"  ... {total} reviews so far", file=sys.stderr)
        if delay:
            time.sleep(delay)


# Columns flattened into the optional CSV export.
CSV_FIELDS = [
    "recommendationid", "author_steamid", "author_num_games_owned",
    "author_num_reviews", "author_playtime_forever", "author_playtime_at_review",
    "language", "voted_up", "votes_up", "votes_funny", "weighted_vote_score",
    "comment_count", "steam_purchase", "received_for_free",
    "written_during_early_access", "timestamp_created", "timestamp_updated",
    "review",
]


def flatten_for_csv(r: dict) -> dict:
    author = r.get("author", {}) or {}
    return {
        "recommendationid": r.get("recommendationid"),
        "author_steamid": author.get("steamid"),
        "author_num_games_owned": author.get("num_games_owned"),
        "author_num_reviews": author.get("num_reviews"),
        "author_playtime_forever": author.get("playtime_forever"),
        "author_playtime_at_review": author.get("playtime_at_review"),
        "language": r.get("language"),
        "voted_up": r.get("voted_up"),
        "votes_up": r.get("votes_up"),
        "votes_funny": r.get("votes_funny"),
        "weighted_vote_score": r.get("weighted_vote_score"),
        "comment_count": r.get("comment_count"),
        "steam_purchase": r.get("steam_purchase"),
        "received_for_free": r.get("received_for_free"),
        "written_during_early_access": r.get("written_during_early_access"),
        "timestamp_created": r.get("timestamp_created"),
        "timestamp_updated": r.get("timestamp_updated"),
        "review": (r.get("review") or "").replace("\r\n", "\n"),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Download all Steam reviews for a game given its store URL or app id.")
    p.add_argument("url_or_id", help="Steam store URL or numeric app id")
    p.add_argument("--out", help="Output JSONL path (default: <appid>_reviews.jsonl)")
    p.add_argument("--csv", action="store_true",
                   help="Also write a flattened CSV next to the JSONL")
    p.add_argument("--language", default="all",
                   help="Review language, e.g. 'english' or 'all' (default: all)")
    p.add_argument("--review-type", default="all",
                   choices=["all", "positive", "negative"],
                   help="Filter by review sentiment (default: all)")
    p.add_argument("--purchase-type", default="all",
                   choices=["all", "steam", "non_steam_purchase"],
                   help="Filter by how the game was acquired (default: all)")
    p.add_argument("--max", type=int, default=None,
                   help="Stop after this many reviews (default: all)")
    p.add_argument("--delay", type=float, default=0.3,
                   help="Seconds to wait between API pages (default: 0.3)")
    p.add_argument("--include-offtopic", action="store_true",
                   help="Include 'review bomb' off-topic reviews (default: excluded)")
    args = p.parse_args(argv)

    try:
        appid = parse_appid(args.url_or_id)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    out_path = args.out or f"{appid}_reviews.jsonl"
    params = {
        "json": 1,
        "filter": "recent",        # required for full cursor pagination
        "language": args.language,
        "review_type": args.review_type,
        "purchase_type": args.purchase_type,
        "num_per_page": 100,       # API maximum
        "filter_offtopic_activity": 0 if args.include_offtopic else 1,
    }

    print(f"Downloading reviews for app {appid} -> {out_path}", file=sys.stderr)

    count = 0
    csv_writer = None
    csv_file = None
    try:
        with open(out_path, "w", encoding="utf-8") as jf:
            if args.csv:
                csv_path = re.sub(r"\.jsonl?$", "", out_path) + ".csv"
                csv_file = open(csv_path, "w", encoding="utf-8", newline="")
                csv_writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
                csv_writer.writeheader()

            for review in download_reviews(appid, params, args.max, args.delay):
                jf.write(json.dumps(review, ensure_ascii=False) + "\n")
                if csv_writer:
                    csv_writer.writerow(flatten_for_csv(review))
                count += 1
    except KeyboardInterrupt:
        print(f"\nInterrupted. Saved {count} reviews so far.", file=sys.stderr)
        return 130
    finally:
        if csv_file:
            csv_file.close()

    print(f"Done. Wrote {count} reviews to {out_path}", file=sys.stderr)
    if args.csv:
        print(f"Also wrote CSV to {re.sub(r'.jsonl?$', '', out_path) + '.csv'}",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
