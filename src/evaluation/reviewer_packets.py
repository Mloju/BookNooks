"""Create one blinded review packet per human reviewer, so every response stays separate.

    python3 -m src.evaluation.reviewer_packets --code R01 --role "classmate, not on the team"
    python3 -m src.evaluation.reviewer_packets --list

What it writes (all under results/experiments/human_reviews/):
    reviewers.csv                     registry: one row per reviewer code (name optional)
    recommendations/<CODE>.csv        96 blinded recommendation rows for that reviewer only
    moods/<CODE>.csv                  blinded mood-annotation rows for that reviewer only
    mood_key.csv                      hidden key: review_id -> book, v1 tags, v2 tags, sample

Blinding:
    * Reviewers never see the ranking method, the within-group rank, or the tagger's labels
      in the mood sheet. Keys stay in separate files that reviewers must not open.
    * Each reviewer gets the same rows in a different, seeded order (reduces order effects).
    * Existing reviewer files are never overwritten, so a completed response cannot be lost.

Mood sample (same rows for every reviewer):
    original       the 25 descriptions in human_mood_review.csv (seed 20261023). Note: the
                   AI-judge error summary on these 25 guided the v2 tagger rules.
    holdout_desc   new descriptions >= 50 words that are not in the original 25.
    holdout_subj   books with NO description, shown with title, author and subjects only.
                   v2 tags 2,380 such books from subjects alone, so they must be checked too.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import random
import re
from datetime import date
from pathlib import Path

from src.catalog import load_catalog
from src.config import CATALOG_PATH, EXPERIMENTS_DIR, MIN_DESCRIPTION_WORDS

HUMAN_REVIEWS_DIR = EXPERIMENTS_DIR / "human_reviews"
REGISTRY_PATH = HUMAN_REVIEWS_DIR / "reviewers.csv"
MOOD_KEY_PATH = HUMAN_REVIEWS_DIR / "mood_key.csv"
RECOMMENDATION_MASTER = EXPERIMENTS_DIR / "human_comparison_ratings.csv"
RECOMMENDATION_KEY_PATH = EXPERIMENTS_DIR / "human_comparison_key.csv"
MOOD_MASTER = EXPERIMENTS_DIR / "human_mood_review.csv"
MOOD_MASTER_KEY = EXPERIMENTS_DIR / "human_mood_review_key.csv"

MOODS = ("hopeful", "dark", "suspenseful", "adventurous", "romantic", "reflective", "mysterious", "humorous")
NO_MOOD = "none"  # reviewer's explicit "this text supports no mood judgment" (blank = not reviewed yet)
HOLDOUT_SEED = 20261127
HOLDOUT_PER_STRATUM = 20

REGISTRY_FIELDS = ["reviewer_code", "display_name", "role", "independent_of_development",
                   "assigned_on", "completed_on", "notes"]
RECOMMENDATION_FIELDS = ["reviewer_code", "rating_id", "profile", "profile_description", "description_group",
                         "title", "author", "description", "genres", "mood_tags",
                         "relevance_rating_1_5", "mood_labels_accurate", "reviewer_notes"]
MOOD_FIELDS = ["reviewer_code", "review_id", "evidence_shown", "title", "author", "description", "subjects",
               "human_mood_tags", "reviewer_notes"]
CODE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{2,20}$")


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _is_tagged(tags: str) -> bool:
    return tags.strip() not in ("", "unknown", "undetermined")


def build_mood_key(catalog_path: Path = CATALOG_PATH, per_stratum: int = HOLDOUT_PER_STRATUM,
                   seed: int = HOLDOUT_SEED) -> list[dict]:
    """Return the hidden mood-review key (original 25 + seeded holdouts). Deterministic for a seed."""
    books = {b["book_id"]: b for b in load_catalog(catalog_path)}
    original_key = {row["review_id"]: row for row in read_csv(MOOD_MASTER_KEY)}

    def key_row(review_id: str, book: dict, sample: str, evidence: str) -> dict:
        return {"review_id": review_id, "book_id": book["book_id"], "sample": sample, "evidence_shown": evidence,
                "description_word_count": book.get("description_word_count", ""),
                "model_mood_tags_v1": book.get("mood_tags_v1", ""), "model_mood_tags_v2": book.get("mood_tags", "")}

    key_rows = [key_row(row["review_id"], books[original_key[row["review_id"]]["book_id"]], "original", "description")
                for row in read_csv(MOOD_MASTER)]
    used = {k["book_id"] for k in key_rows}
    rng = random.Random(seed)
    described = sorted(b for b, book in books.items()
                       if b not in used and int(book.get("description_word_count") or 0) >= MIN_DESCRIPTION_WORDS)
    subjects_only = sorted(b for b, book in books.items()
                           if b not in used and not (book.get("description") or "").strip()
                           and (book.get("genres") or "").strip())
    for sample, evidence, pool in (("holdout_desc", "description", described),
                                   ("holdout_subj", "subjects only", subjects_only)):
        for book_id in rng.sample(pool, min(per_stratum, len(pool))):
            review_id = hashlib.sha256(f"{seed}|{sample}|{book_id}".encode()).hexdigest()[:12]
            key_rows.append(key_row(review_id, books[book_id], sample, evidence))
    return key_rows


def ensure_mood_key() -> list[dict]:
    """Write the combined mood key once; later runs reuse it so every reviewer sees the same rows."""
    if MOOD_KEY_PATH.exists():
        return read_csv(MOOD_KEY_PATH)
    key_rows = build_mood_key()
    write_csv(MOOD_KEY_PATH, list(key_rows[0].keys()), key_rows)
    return key_rows


def _mood_items_from_key(key_rows: list[dict]) -> list[dict]:
    books = {b["book_id"]: b for b in load_catalog(CATALOG_PATH)}
    items = []
    for key in key_rows:
        book, subj = books[key["book_id"]], key["evidence_shown"] == "subjects only"
        items.append({"review_id": key["review_id"], "evidence_shown": key["evidence_shown"],
                      "title": book.get("title", ""),
                      "author": (book.get("author") or "Author not listed") if subj else "",
                      "description": "" if subj else book.get("description", ""),
                      "subjects": book.get("genres", "") if subj else ""})
    return items


def add_reviewer(code: str, display_name: str = "", role: str = "", independent: str = "yes",
                 assigned_on: str | None = None, notes: str = "") -> dict[str, Path]:
    if not CODE_PATTERN.match(code):
        raise ValueError("Reviewer code must be 2-20 letters, digits, '_' or '-' (for example R01).")
    if independent not in ("yes", "no"):
        raise ValueError("--independent must be 'yes' or 'no'.")
    registry = read_csv(REGISTRY_PATH)
    rec_path = HUMAN_REVIEWS_DIR / "recommendations" / f"{code}.csv"
    mood_path = HUMAN_REVIEWS_DIR / "moods" / f"{code}.csv"
    if any(r["reviewer_code"] == code for r in registry) or rec_path.exists() or mood_path.exists():
        raise FileExistsError(f"Reviewer {code} already exists; existing responses are never overwritten.")

    order_rng = random.Random(f"{HOLDOUT_SEED}|{code}")
    rec_rows = [{**row, "reviewer_code": code, "relevance_rating_1_5": "", "mood_labels_accurate": "",
                 "reviewer_notes": ""} for row in read_csv(RECOMMENDATION_MASTER)]
    order_rng.shuffle(rec_rows)
    mood_rows = [{**item, "reviewer_code": code, "human_mood_tags": "", "reviewer_notes": ""}
                 for item in _mood_items_from_key(ensure_mood_key())]
    order_rng.shuffle(mood_rows)
    write_csv(rec_path, RECOMMENDATION_FIELDS, rec_rows)
    write_csv(mood_path, MOOD_FIELDS, mood_rows)

    registry.append({"reviewer_code": code, "display_name": display_name, "role": role,
                     "independent_of_development": independent,
                     "assigned_on": assigned_on or date.today().isoformat(), "completed_on": "", "notes": notes})
    write_csv(REGISTRY_PATH, REGISTRY_FIELDS, registry)
    return {"recommendations": rec_path, "moods": mood_path}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--code", help="Reviewer code, e.g. R01. Use codes in the report, not names.")
    parser.add_argument("--name", default="", help="Optional name or alias (kept only in reviewers.csv).")
    parser.add_argument("--role", default="", help="e.g. 'classmate, not on the team' or 'team member'.")
    parser.add_argument("--independent", default="yes", choices=("yes", "no"),
                        help="'no' if the reviewer helped build the recommender or tagger.")
    parser.add_argument("--notes", default="")
    parser.add_argument("--list", action="store_true", help="Show registered reviewers.")
    args = parser.parse_args()
    if args.list or not args.code:
        rows = read_csv(REGISTRY_PATH)
        print("\n".join(f"{r['reviewer_code']}: role={r['role'] or '-'} independent={r['independent_of_development']} "
                        f"assigned={r['assigned_on']} completed={r['completed_on'] or '-'}" for r in rows)
              or "No reviewers registered yet. Add one with --code R01.")
        return
    paths = add_reviewer(args.code, args.name, args.role, args.independent, notes=args.notes)
    print(f"Created packets for {args.code}:\n  {paths['recommendations']}\n  {paths['moods']}\n"
          f"Send the reviewer these two files and {HUMAN_REVIEWS_DIR / 'REVIEWER_INSTRUCTIONS.md'} only.")


if __name__ == "__main__":
    main()
