"""Pipeline step 2: re-tag every book's moods with the current tagger and save a new catalog.

    python3 -m src.features.build_mood_catalog

Reads  data/processed/books_sample_5000_with_moods.csv     (v1 tags, kept unchanged for the
                                                            evaluation packet's records)
Writes data/processed/books_sample_5000_with_moods_v2.csv  (what the app reads; see src/config.py)

The v2 file keeps every column, replaces `mood_tags` with the new tags, and keeps the old tags
in `mood_tags_v1` so you can compare them side by side.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

from src.catalog import load_catalog
from src.config import PROCESSED_DIR
from src.features.mood_tagger import tag_mood

SOURCE = PROCESSED_DIR / "books_sample_5000_with_moods.csv"
OUTPUT = PROCESSED_DIR / "books_sample_5000_with_moods_v2.csv"


def build(source: Path = SOURCE, output: Path = OUTPUT) -> Counter:
    books = load_catalog(source)
    for book in books:
        book["mood_tags_v1"] = book.get("mood_tags", "")
        book["mood_tags"] = tag_mood(book.get("description", ""), book.get("genres", ""))
    with output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(books[0].keys()))
        writer.writeheader()
        writer.writerows(books)
    return Counter(tag.strip() for book in books for tag in book["mood_tags"].split(";"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    counts = build(args.source, args.output)
    print(f"Wrote {args.output}")
    for tag, count in counts.most_common():
        print(f"  {tag:<13} {count:>5}")


if __name__ == "__main__":
    main()
