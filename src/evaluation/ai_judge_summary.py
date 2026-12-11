"""Summarize the AI-judge ratings (NOT human ratings).

Inputs (written by an AI model, clearly labelled with `judge_model`):
    results/experiments/ai_judge_ratings.csv      relevance 1-5 + mood accuracy per blinded row
    results/experiments/ai_judge_mood_review.csv  AI-assigned mood labels for 25 descriptions

The hidden key files are joined only here, after rating:
    archive_v1_packet/human_comparison_key.csv   rating_id -> ranking method (the v1 packet the AI rated)
    human_mood_review_key.csv  review_id -> keyword tagger's mood labels

Output: results/experiments/ai_judge_summary.json
Run:    python3 -m src.evaluation.ai_judge_summary
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from statistics import mean

from src.config import EXPERIMENTS_DIR

METHODS = ("genre", "tfidf", "mood", "guided")
GROUPS = ("usable_description", "no_usable_description")
MOODS = ("hopeful", "dark", "suspenseful", "adventurous", "romantic", "reflective", "mysterious", "humorous")


def _rows(name: str) -> list[dict]:
    with (EXPERIMENTS_DIR / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _labels(text: str) -> set[str]:
    return {t.strip().casefold() for t in (text or "").split(";")} & set(MOODS)


def summarize_methods() -> dict:
    method_of = {k["rating_id"]: k["method"] for k in _rows("archive_v1_packet/human_comparison_key.csv")}
    scores, moods = defaultdict(list), defaultdict(Counter)
    for row in _rows("ai_judge_ratings.csv"):
        method = method_of[row["rating_id"]]
        scores[(method, row["description_group"])].append(int(row["ai_relevance_rating_1_5"]))
        scores[(method, "all")].append(int(row["ai_relevance_rating_1_5"]))
        if row["ai_mood_labels_accurate"]:
            moods[method][row["ai_mood_labels_accurate"]] += 1
    return {
        method: {
            **{group: {"n": len(scores[(method, group)]),
                       "mean_relevance_1_5": round(mean(scores[(method, group)]), 2)}
               for group in (*GROUPS, "all") if scores[(method, group)]},
            "mood_labels_accurate": dict(moods[method]),
        }
        for method in METHODS
    }


def _tagger_v2_labels() -> dict[str, set[str]]:
    """Re-tag the same 25 books with the current (v2) tagger, using description + subjects."""
    from src.catalog import load_catalog
    from src.config import CATALOG_PATH
    from src.features.mood_tagger import tag_mood
    books = {b["book_id"]: b for b in load_catalog(CATALOG_PATH)}
    return {k["review_id"]: _labels(tag_mood(books[k["book_id"]]["description"], books[k["book_id"]]["genres"]))
            for k in _rows("human_mood_review_key.csv")}


def summarize_mood_tagger(tagger: dict[str, set[str]] | None = None) -> dict:
    """Compare a tagger's labels (default: the original v1 labels in the key) with the AI judge's labels."""
    if tagger is None:
        tagger = {k["review_id"]: _labels(k.get("model_mood_tags", "")) for k in _rows("human_mood_review_key.csv")}
    exact, overlaps = 0, []
    per_label = {m: Counter() for m in MOODS}
    for row in _rows("ai_judge_mood_review.csv"):
        judge, auto = _labels(row["ai_mood_tags"]), tagger.get(row["review_id"], set())
        exact += judge == auto
        union = judge | auto
        overlaps.append(len(judge & auto) / len(union) if union else 1.0)
        for m in MOODS:
            per_label[m]["both" if m in judge and m in auto else
                         "tagger_only" if m in auto else
                         "judge_only" if m in judge else "neither"] += 1
    label_stats = {}
    for m, c in per_label.items():
        tagged, judged = c["both"] + c["tagger_only"], c["both"] + c["judge_only"]
        label_stats[m] = {
            "tagger_used": tagged, "judge_used": judged, "agreed": c["both"],
            "precision": round(c["both"] / tagged, 2) if tagged else None,  # when tagger says X, how often judge agrees
            "recall": round(c["both"] / judged, 2) if judged else None,     # of judge's X, how many tagger found
        }
    return {"books": len(overlaps), "exact_match": exact,
            "mean_jaccard_overlap": round(mean(overlaps), 2), "per_label": label_stats}


def main() -> None:
    summary = {
        "rater": "AI judge (claude-opus-5-5), single rater. These are NOT human ratings.",
        "limitations": [
            "One AI rater: no inter-rater agreement can be computed.",
            "AI judgments may differ systematically from human readers.",
            "Sample covers the top 3 recommendations per profile/method/description stratum only.",
            "Many rows repeat the same book across methods; the same book was given the same score each time.",
        ],
        "method_relevance": summarize_methods(),
        "mood_tagger_vs_ai_judge": summarize_mood_tagger(),
        "mood_tagger_v2_vs_ai_judge": summarize_mood_tagger(_tagger_v2_labels()),
    }
    out = EXPERIMENTS_DIR / "ai_judge_summary.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
