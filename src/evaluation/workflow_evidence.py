"""Evidence for the capstone's final-week checks: one end-to-end run, one failure case, user-facing
error counts, and whether the app and terminal give the same answers.

    python3 -m src.evaluation.workflow_evidence

Nothing here changes the recommender or the tagger. It runs the same functions the app uses
(understand_genres / understand_feelings / find_books) and the terminal uses (recommend), and it
re-reads the saved human-review responses. Outputs:
    results/experiments/workflow_evidence.json
    results/experiments/workflow_evidence.md
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date

from src.catalog import load_catalog
from src.config import CATALOG_PATH, EXPERIMENTS_DIR
from src.evaluation.reviewer_packets import read_csv
from src.recommendation.engine import READER_PROFILES, recommend
from src.recommendation.preferences import find_books, understand_feelings, understand_genres

METHODS = ("genre", "tfidf", "mood", "guided")
UNTAGGED = {"undetermined", "unknown", ""}
# A fixed example of a normal request, and a fixed request outside the catalogue's coverage.
EXAMPLE = {"picked_genres": ["Mystery"], "typed_genres": "", "picked_feelings": [], "typed_feeling": "suspenseful",
           "strategy": "guided"}
FAILURE = {"picked_genres": [], "typed_genres": "cookbook", "picked_feelings": [], "typed_feeling": "cozy",
           "strategy": "guided"}


def _labels(value: str) -> set[str]:
    return {x.strip() for x in (value or "").split(";") if x.strip() and x.strip() not in UNTAGGED | {"none"}}


def _card(book: dict) -> dict:
    return {"title": book.get("title", ""), "book_id": book.get("book_id", ""),
            "matched_genres": (book.get("matched_genres") or [])[:4],
            "genre_match": round(float(book.get("genre_match") or 0), 3),
            "mood_tags": book.get("mood_tags", ""),
            "description_words": int(float(book.get("description_word_count") or 0))}


def app_run(books: list[dict], request: dict) -> dict:
    """Exactly what app.py does after the reader presses the button (no profile, no translation filter)."""
    genres = understand_genres(request["picked_genres"], request["typed_genres"])
    moods = understand_feelings(request["picked_feelings"], request["typed_feeling"])
    picks = find_books(books, genres, moods, "", request["strategy"], "")
    return {"request": request, "understood_genres": genres, "understood_moods": moods,
            "results": [_card(b) for b in picks],
            "results_with_no_genre_match": sum(not b.get("genre_match") for b in picks)}


def path_alignment(books: list[dict]) -> dict:
    """Same profile and method through the app path and the terminal path."""
    rows = []
    for profile, spec in READER_PROFILES.items():
        for method in METHODS:
            terminal = [b["book_id"] for b in recommend(books, spec["genres"], spec["moods"], strategy=method, limit=5)]
            app = [b["book_id"] for b in find_books(books, "", "", strategy=method, profile=profile)]
            rows.append({"profile": profile, "method": method, "identical_top5": terminal == app})
    return {"combinations": len(rows), "identical": sum(r["identical_top5"] for r in rows), "rows": rows,
            "default_method": {"app": "guided, labelled \"Guided blend (recommended)\" in the sidebar",
                               "terminal": "genre (--strategy default)"}}


def recommendation_errors() -> dict:
    responses = read_csv(EXPERIMENTS_DIR / "human_recommendation_responses.csv")
    by_row: dict[str, dict] = {}
    for r in responses:
        by_row.setdefault(r["rating_id"], {"method": r["method"], "ratings": {}})["ratings"][r["reviewer_code"]] = int(r["relevance_rating_1_5"])
    low = {rid: v for rid, v in by_row.items() if min(v["ratings"].values()) <= 3}
    return {"rows": len(by_row), "reviewers": sorted({c for v in by_row.values() for c in v["ratings"]}),
            "rows_rated_3_or_lower_by_any_reviewer": len(low),
            "by_method": dict(Counter(v["method"] for v in low.values())),
            "rows_rated_2_or_lower_by_any_reviewer": sum(min(v["ratings"].values()) <= 2 for v in by_row.values())}


def mood_errors() -> dict:
    """Per held-out sample: tags the app would show that NO reviewer chose (false alarms), and moods
    BOTH reviewers chose that the tagger missed."""
    key = {r["review_id"]: r for r in read_csv(EXPERIMENTS_DIR / "human_reviews" / "mood_key.csv")}
    human: dict[str, list[set]] = {}
    for r in read_csv(EXPERIMENTS_DIR / "human_mood_responses.csv"):
        human.setdefault(r["review_id"], []).append(_labels(r["human_mood_tags"]))
    out = {}
    for sample in ("holdout_desc", "holdout_subj"):
        shown = false_alarm = missed = agreed_total = books_with_false_alarm = 0
        ids = [i for i, k in key.items() if k["sample"] == sample and i in human]
        for i in ids:
            tags = _labels(key[i]["model_mood_tags_v2"])
            anyone, everyone = set().union(*human[i]), set.intersection(*human[i])
            shown += len(tags)
            fa = tags - anyone
            false_alarm += len(fa)
            books_with_false_alarm += bool(fa)
            agreed_total += len(everyone)
            missed += len(everyone - tags)
        out[sample] = {"books": len(ids), "tags_shown": shown,
                       "tags_no_reviewer_chose": false_alarm,
                       "books_with_at_least_one_such_tag": books_with_false_alarm,
                       "moods_both_reviewers_chose": agreed_total,
                       "of_which_tagger_missed": missed}
    return out


def build() -> dict:
    books = load_catalog(CATALOG_PATH)
    untagged = sum((b.get("mood_tags") or "").strip() in UNTAGGED for b in books)
    return {"generated_on": date.today().isoformat(), "catalog": CATALOG_PATH.name,
            "example_run": app_run(books, EXAMPLE), "failure_case": app_run(books, FAILURE),
            "path_alignment": path_alignment(books),
            "recommendation_errors": recommendation_errors(), "mood_errors": mood_errors(),
            "books_shown_with_no_mood": untagged, "catalog_size": len(books)}


def report_text(e: dict) -> str:
    ex, fail, al = e["example_run"], e["failure_case"], e["path_alignment"]
    rec, mood = e["recommendation_errors"], e["mood_errors"]

    def table(run):
        rows = ["| # | Title | Matched genres | Moods shown | Description words |", "|---|---|---|---|---|"]
        rows += [f"| {i} | {b['title']} | {', '.join(b['matched_genres']) or 'none'} | "
                 f"{b['mood_tags'] if b['mood_tags'] not in UNTAGGED else 'none'} | {b['description_words']} |"
                 for i, b in enumerate(run["results"], 1)]
        return rows

    lines = ["## Workflow evidence (end-to-end run, failure case, user-facing errors)", "",
             f"_Generated on {e['generated_on']} by `python3 -m src.evaluation.workflow_evidence`, using the app's own "
             f"functions on `{e['catalog']}`._", "",
             "### 1. A normal request through the app path", "",
             f"Input: genre button \"Mystery\", feeling typed \"suspenseful\", method `guided`. The app understood "
             f"genres = \"{ex['understood_genres']}\" and moods = \"{ex['understood_moods']}\".", "", *table(ex), "",
             "### 2. Failure case: a request the catalogue cannot serve", "",
             f"Input: genre typed \"cookbook\", feeling typed \"cozy\", method `guided`. The app understood "
             f"genres = \"{fail['understood_genres'] or '(nothing)'}\" and moods = \"{fail['understood_moods'] or '(nothing)'}\".", "",
             *table(fail), "",
             f"{fail['results_with_no_genre_match']} of {len(fail['results'])} results have no genre match. The app's "
             "only warning fires when it returns no books at all, so here it shows these under \"Picked from the shelves "
             "for you\" with no sign that nothing matched; with all genre scores at zero, the order comes from the mood "
             "score and then reverse alphabetical title. A reader cannot tell a weak fallback from a real match.", "",
             "### 3. Errors a reader would experience", "",
             f"- Poor recommendations: {rec['rows_rated_3_or_lower_by_any_reviewer']} of {rec['rows']} rated rows got 3 "
             f"or lower from at least one reviewer ({', '.join(f'{m} {n}' for m, n in sorted(rec['by_method'].items()))}); "
             f"{rec['rows_rated_2_or_lower_by_any_reviewer']} got 2 or lower. Both reviewers rated near the top of the "
             "scale, so this undercounts weak fits.",
             f"- Books shown with no mood: {e['books_shown_with_no_mood']:,} of {e['catalog_size']:,}.",
             ]
    for sample, m in mood.items():
        lines.append(f"- Mood tags no reviewer agreed with (`{sample}`, {m['books']} books): "
                     f"{m['tags_no_reviewer_chose']} of {m['tags_shown']} tags shown, on "
                     f"{m['books_with_at_least_one_such_tag']} books; the tagger missed "
                     f"{m['of_which_tagger_missed']} of {m['moods_both_reviewers_chose']} moods both reviewers chose.")
    lines += ["", "### 4. Do the app and terminal give the same answers?", "",
              f"For the 4 reader profiles x 4 methods, the app path (`find_books`) and the terminal path (`recommend`) "
              f"returned identical top-5 lists in {al['identical']} of {al['combinations']} cases. Their default methods "
              f"differ: app {al['default_method']['app']}, terminal {al['default_method']['terminal']}. A reader using "
              "the defaults therefore gets different lists from the two interfaces. The \"recommended\" label is not "
              "supported by the human ratings, which do not separate the four methods.", ""]
    return "\n".join(lines)


def main() -> None:
    evidence = build()
    (EXPERIMENTS_DIR / "workflow_evidence.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
    (EXPERIMENTS_DIR / "workflow_evidence.md").write_text(report_text(evidence), encoding="utf-8")
    print(f"Wrote {EXPERIMENTS_DIR / 'workflow_evidence.md'}")


if __name__ == "__main__":
    main()
