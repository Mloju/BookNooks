"""Mood-tag coverage for both tagger versions across the whole 5,000-book catalog.

    python3 -m src.evaluation.mood_coverage      -> results/metrics/mood_coverage.json

Coverage = share of books that receive at least one mood. It is reported next to accuracy because
a tagger can look accurate simply by tagging fewer books. Both versions are read from the catalog
the application uses (src/config.py CATALOG_PATH): `mood_tags` = v2, `mood_tags_v1` = v1.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from src.catalog import load_catalog
from src.config import CATALOG_PATH, METRICS_DIR, MIN_DESCRIPTION_WORDS, PROJECT_DIR

MOODS = ("hopeful", "dark", "suspenseful", "adventurous", "romantic", "reflective", "mysterious", "humorous")


def description_stratum(book: dict) -> str:
    words = int(book.get("description_word_count") or 0)
    if words >= MIN_DESCRIPTION_WORDS:
        return f"description_{MIN_DESCRIPTION_WORDS}_plus_words"
    if words > 0 or (book.get("description") or "").strip():
        return f"description_under_{MIN_DESCRIPTION_WORDS}_words"
    return "no_description"


def tag_status(tags: str) -> str:
    tags = (tags or "").strip()
    return tags if tags in ("unknown", "undetermined") else ("undetermined" if not tags else "tagged")


def coverage(catalog_path: Path = CATALOG_PATH) -> dict:
    books = load_catalog(catalog_path)
    result = {"catalog": catalog_path.resolve().relative_to(PROJECT_DIR).as_posix(), "books": len(books),
              "definitions": {"tagged": "at least one of the 8 moods",
                              "undetermined": "text or subjects were available but no rule matched",
                              "unknown": "v1 only: no description, so v1 did not try"}}
    for version, column in (("v1", "mood_tags_v1"), ("v2", "mood_tags")):
        status = Counter(tag_status(b.get(column, "")) for b in books)
        strata = {}
        for stratum in sorted({description_stratum(b) for b in books}):
            group = [b for b in books if description_stratum(b) == stratum]
            tagged = sum(tag_status(b.get(column, "")) == "tagged" for b in group)
            strata[stratum] = {"books": len(group), "tagged": tagged, "coverage": round(tagged / len(group), 4)}
        labels = Counter(t.strip() for b in books for t in (b.get(column) or "").split(";") if t.strip() in MOODS)
        result[version] = {"status_counts": dict(status), "tagged": status["tagged"],
                           "untagged": len(books) - status["tagged"],
                           "coverage": round(status["tagged"] / len(books), 4),
                           "by_description_stratum": strata,
                           "label_counts": {m: labels[m] for m in MOODS}}
    return result


def main() -> None:
    out = METRICS_DIR / "mood_coverage.json"
    data = coverage()
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
