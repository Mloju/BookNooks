"""Describe the books mood tagger v2 leaves untagged ("undetermined"). Diagnostic only.

    python3 -m src.evaluation.untagged_analysis

This script does NOT change any tagging rule. It reads the catalogue the app uses and reports what evidence
the untagged books have, compared with the tagged books, so the team can see why coverage stops at ~70%.

Evaluation books are excluded: every book in the human mood-review sample (human_reviews/mood_key.csv, 65 books,
including the 40 held-out books) is removed before anything is counted, so nothing learned here comes from the
examples used to measure tagger accuracy. Any future rule change based on this diagnosis must still be checked
on the held-out samples (or a new one), never developed on them.

Outputs: results/metrics/untagged_analysis.json and results/experiments/untagged_report_section.md
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

from src.config import CATALOG_PATH, EXPERIMENTS_DIR, METRICS_DIR, MIN_DESCRIPTION_WORDS
from src.evaluation.reviewer_packets import read_csv

MOOD_KEY_PATH = EXPERIMENTS_DIR / "human_reviews" / "mood_key.csv"
UNTAGGED = {"undetermined", "unknown", ""}

# Broad catalogue buckets: they name a genre or a shelf, not a feeling. Fixed list, written from the catalogue's
# most frequent labels; it is used only to describe the data, never to tag books.
BROAD_LABELS = frozenset({
    "fiction", "fiction, general", "general", "nonfiction, arts and sciences", "fantasy", "science fiction",
    "children and young adult", "historical fiction", "poetry and drama", "juvenile fiction", "juvenile literature",
    "fiction, science fiction, general", "fiction, fantasy, general", "fiction, historical, general",
    "children's fiction", "children's stories", "fantasy fiction", "drama", "history", "history and criticism",
    "criticism and interpretation", "literature", "english literature", "american literature", "novels",
})


def subjects(genres: str) -> list[str]:
    return [s.strip().casefold() for s in (genres or "").split(";") if s.strip()]


def specific_subjects(genres: str) -> list[str]:
    return [s for s in subjects(genres) if s not in BROAD_LABELS]


def evidence_group(book: dict) -> str:
    words = int(float(book.get("description_word_count") or 0))
    if words >= MIN_DESCRIPTION_WORDS:
        return f"description_{MIN_DESCRIPTION_WORDS}_plus_words"
    return "description_under_50_words" if words > 0 else "no_description"


def specific_group(book: dict) -> str:
    n = len(specific_subjects(book.get("genres", "")))
    return "0" if n == 0 else "1-2" if n <= 2 else "3+"


def _share(counter: Counter, total: int) -> dict:
    return {k: {"books": v, "share": round(v / total, 3)} for k, v in sorted(counter.items())} if total else {}


def profile(books: list[dict]) -> dict:
    n = len(books)
    return {
        "books": n,
        "by_evidence": _share(Counter(evidence_group(b) for b in books), n),
        "by_specific_subject_count": _share(Counter(specific_group(b) for b in books), n),
        "by_catalog_category": _share(Counter(b.get("catalog_category") or "missing" for b in books), n),
        "median_subjects": sorted(len(subjects(b.get("genres", ""))) for b in books)[n // 2] if n else None,
    }


def analyse(catalog_path: Path = CATALOG_PATH, mood_key_path: Path = MOOD_KEY_PATH) -> dict:
    books = read_csv(catalog_path)
    evaluation_ids = {r["book_id"] for r in read_csv(mood_key_path)}
    untagged_all = [b for b in books if (b.get("mood_tags") or "").strip() in UNTAGGED]
    pool = [b for b in books if b["book_id"] not in evaluation_ids]
    untagged = [b for b in pool if (b.get("mood_tags") or "").strip() in UNTAGGED]
    tagged = [b for b in pool if (b.get("mood_tags") or "").strip() not in UNTAGGED]

    no_specific_no_text = [b for b in untagged if specific_group(b) == "0" and evidence_group(b) == "no_description"]
    described_untagged = [b for b in untagged if evidence_group(b).startswith("description_50")]
    top_specific = Counter(s for b in untagged for s in set(specific_subjects(b.get("genres", ""))))
    return {
        "generated_on": date.today().isoformat(),
        "catalog": catalog_path.name,
        "rules_changed": False,
        "untagged_in_catalog": len(untagged_all),
        "evaluation_books_excluded": len(evaluation_ids),
        "untagged_evaluation_books_excluded": len(untagged_all) - len(untagged),
        "untagged": profile(untagged),
        "tagged_for_comparison": profile(tagged),
        "untagged_with_only_broad_labels_and_no_description": len(no_specific_no_text),
        "untagged_with_description_50_plus_words": len(described_untagged),
        "top_specific_subjects_among_untagged": top_specific.most_common(25),
        "broad_labels_used": sorted(BROAD_LABELS),
    }


def _pct(group: dict, key: str) -> str:
    v = group.get(key)
    return f"{v['books']:,} ({v['share']:.0%})" if v else "0 (0%)"


def report_text(r: dict) -> str:
    u, t = r["untagged"], r["tagged_for_comparison"]
    rows = [("No description", "by_evidence", "no_description"),
            ("Description under 50 words", "by_evidence", "description_under_50_words"),
            ("Description of 50+ words", "by_evidence", f"description_{MIN_DESCRIPTION_WORDS}_plus_words"),
            ("No specific subject (broad catalogue labels only)", "by_specific_subject_count", "0"),
            ("1-2 specific subjects", "by_specific_subject_count", "1-2"),
            ("3+ specific subjects", "by_specific_subject_count", "3+")]
    top = ", ".join(f"{s} ({n})" for s, n in r["top_specific_subjects_among_untagged"][:12])
    lines = [
        "## Why 1,518 books have no mood tag (diagnostic, no rules changed)", "",
        f"_Generated on {r['generated_on']} by `python3 -m src.evaluation.untagged_analysis`._", "",
        f"Mood tagger v2 leaves {r['untagged_in_catalog']:,} of 5,000 books untagged. The {r['evaluation_books_excluded']} "
        f"books in the human mood-review sample were removed first ({r['untagged_evaluation_books_excluded']} of them were "
        f"untagged), leaving {u['books']:,} untagged and {t['books']:,} tagged books. The tagging rules were not changed; "
        "this section only describes the evidence available for these books.", "",
        "| Evidence | Untagged | Tagged |", "|---|---|---|"]
    lines += [f"| {label} | {_pct(u[g], k)} | {_pct(t[g], k)} |" for label, g, k in rows]
    lines += ["",
              f"\"Specific\" subjects are those other than broad catalogue labels such as \"Fiction\", \"Fantasy\", "
              f"\"Science fiction\", \"Children and young adult\" or \"Nonfiction, arts and sciences\" (full list in "
              f"`results/metrics/untagged_analysis.json`). These labels name a genre or shelf, not a feeling, and the tagger "
              f"deliberately has no rules for them. {r['untagged_with_only_broad_labels_and_no_description']:,} untagged books "
              "have only broad labels and no description, so there is no mood evidence to read; tagging them would mean "
              "guessing a mood from the genre alone.", "",
              f"Most common specific subjects among untagged books: {top}.", "",
              f"Only {r['untagged_with_description_50_plus_words']} untagged books have a description of 50+ words; these "
              "are where missing description keywords could be the cause.", "",
              "Interpretation: the remaining gap is mainly missing evidence in the source metadata, not a few missing "
              "keywords. Raising coverage would require either a genre-to-mood default (a design choice that should be "
              "evaluated as a separate tagger version on a fresh held-out sample) or more metadata such as descriptions. "
              "The app shows no mood for these books rather than a guessed one.", ""]
    return "\n".join(lines)


def main() -> None:
    result = analyse()
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / "untagged_analysis.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (EXPERIMENTS_DIR / "untagged_report_section.md").write_text(report_text(result), encoding="utf-8")
    print(f"{result['untagged']['books']} untagged books analysed (evaluation books excluded). "
          f"Wrote {METRICS_DIR / 'untagged_analysis.json'} and {EXPERIMENTS_DIR / 'untagged_report_section.md'}")


if __name__ == "__main__":
    main()
