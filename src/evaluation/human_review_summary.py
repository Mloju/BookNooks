"""Summarize the independent, blinded human reviews. Never invents numbers.

    python3 -m src.evaluation.human_review_summary

Reads one file per reviewer (created by src.evaluation.reviewer_packets):
    results/experiments/human_reviews/reviewers.csv
    results/experiments/human_reviews/recommendations/<CODE>.csv
    results/experiments/human_reviews/moods/<CODE>.csv
and only afterwards joins the hidden keys (human_comparison_key.csv, human_reviews/mood_key.csv).

Writes:
    results/experiments/human_comparison_summary.json   four ranking methods vs human ratings
    results/experiments/mood_review_summary.json         mood tagger v1 and v2 vs human labels + coverage
    results/experiments/human_recommendation_responses.csv   every reviewer's answer, one row each
    results/experiments/human_mood_responses.csv             (never averaged or overwritten)
    results/experiments/report_evaluation_section.md     paste-ready report text built from the above

Only sheets where every row is answered count toward results. Partial sheets are listed as in progress.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean, stdev

from src.config import EXPERIMENTS_DIR, PROJECT_DIR
from src.evaluation.agreement import (bootstrap_mean_ci, jaccard, krippendorff_alpha,
                                      pairwise_rating_agreement, spearman)
from src.evaluation.mood_coverage import coverage
from src.evaluation.reviewer_packets import (HUMAN_REVIEWS_DIR, MOOD_KEY_PATH, MOODS, NO_MOOD,
                                             RECOMMENDATION_KEY_PATH, read_csv, write_csv)

METHODS = ("genre", "tfidf", "mood", "guided")
GROUPS = ("usable_description", "no_usable_description")
MOOD_ACCURACY = ("yes", "no", "uncertain")
AI_RATINGS_PATH = EXPERIMENTS_DIR / "ai_judge_ratings.csv"
AI_PACKET_KEY_PATH = EXPERIMENTS_DIR / "archive_v1_packet" / "human_comparison_key.csv"


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_DIR).as_posix()
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------- loading + validation
def _parse_rating(raw: str) -> int | None:
    raw = (raw or "").strip()
    return int(raw) if raw in {"1", "2", "3", "4", "5"} else None


def _parse_moods(raw: str) -> tuple[set[str] | None, list[str]]:
    """Return (labels, invalid tokens). None = not answered yet; empty set = reviewer wrote 'none'."""
    tokens = [t.strip().casefold() for t in (raw or "").replace(",", ";").split(";") if t.strip()]
    if not tokens:
        return None, []
    if tokens == [NO_MOOD]:
        return set(), []
    return {t for t in tokens if t in MOODS}, [t for t in tokens if t not in MOODS]


def load_sheets(kind: str, reviews_dir: Path = HUMAN_REVIEWS_DIR) -> dict[str, dict]:
    """Load every reviewer file of one kind ('recommendations' or 'moods') with validation."""
    sheets = {}
    for path in sorted((reviews_dir / kind).glob("*.csv")):
        code, rows, problems, answered = path.stem, read_csv(path), [], {}
        for row in rows:
            if (row.get("reviewer_code") or code) != code:
                problems.append(f"{row.get('rating_id') or row.get('review_id')}: reviewer_code does not match file")
            if kind == "recommendations":
                raw, rating = row.get("relevance_rating_1_5", ""), _parse_rating(row.get("relevance_rating_1_5", ""))
                accuracy = (row.get("mood_labels_accurate") or "").strip().casefold()
                if raw.strip() and rating is None:
                    problems.append(f"{row['rating_id']}: rating '{raw}' is not 1-5")
                if accuracy and accuracy not in MOOD_ACCURACY:
                    problems.append(f"{row['rating_id']}: mood accuracy '{accuracy}' is not yes/no/uncertain")
                    accuracy = ""
                if rating is not None:
                    answered[row["rating_id"]] = {"rating": rating, "mood_accuracy": accuracy,
                                                  "notes": row.get("reviewer_notes", "")}
            else:
                labels, invalid = _parse_moods(row.get("human_mood_tags", ""))
                if invalid:
                    problems.append(f"{row['review_id']}: unknown mood label(s) {', '.join(invalid)}")
                if labels is not None:
                    answered[row["review_id"]] = {"labels": labels, "notes": row.get("reviewer_notes", "")}
        sheets[code] = {"rows": len(rows), "answered": answered, "problems": problems,
                        "complete": bool(rows) and len(answered) == len(rows) and not problems}
    return sheets


def _reviewer_table(sheets: dict, registry: dict) -> list[dict]:
    return [{"reviewer_code": code, "role": registry.get(code, {}).get("role", ""),
             "independent_of_development": registry.get(code, {}).get("independent_of_development", "unregistered"),
             "rows_answered": len(s["answered"]), "rows_total": s["rows"], "complete": s["complete"],
             "problems": s["problems"][:20]} for code, s in sorted(sheets.items())]


def _status(complete: list[str], started: list[str], noun: str) -> str:
    if not complete:
        return f"pending: no completed {noun} ({len(started)} sheet(s) in progress)"
    if len(complete) == 1:
        return f"1 completed {noun}; inter-rater agreement needs at least 2"
    return f"{len(complete)} completed {noun}s"


# --------------------------------------------------------------------------- recommendations
def summarize_recommendations(reviews_dir: Path = HUMAN_REVIEWS_DIR, key_path: Path = RECOMMENDATION_KEY_PATH,
                              ai_path: Path = AI_RATINGS_PATH,
                              ai_key_path: Path = AI_PACKET_KEY_PATH) -> tuple[dict, list[dict]]:
    registry = {r["reviewer_code"]: r for r in read_csv(reviews_dir / "reviewers.csv")}
    sheets = load_sheets("recommendations", reviews_dir)
    key = {k["rating_id"]: k for k in read_csv(key_path)}
    complete = [c for c, s in sheets.items() if s["complete"]]
    started = [c for c, s in sheets.items() if s["answered"] and not s["complete"]]

    responses = []  # every individual answer, kept separate
    by_item: dict[str, dict[str, int]] = defaultdict(dict)
    accuracy_by_item: dict[str, dict[str, str]] = defaultdict(dict)
    ignored_accuracy = Counter()  # protocol: mood accuracy is judged only when a usable description exists
    for code in complete:
        for rating_id, answer in sheets[code]["answered"].items():
            k = key[rating_id]
            by_item[rating_id][code] = answer["rating"]
            if answer["mood_accuracy"] and k["availability"] != "usable_description":
                ignored_accuracy[code] += 1
            elif answer["mood_accuracy"]:
                accuracy_by_item[rating_id][code] = answer["mood_accuracy"]
            responses.append({"reviewer_code": code, "rating_id": rating_id, "profile": k["profile"],
                              "method": k["method"], "description_group": k["availability"],
                              "book_id": k["book_id"], "relevance_rating_1_5": answer["rating"],
                              "mood_labels_accurate": answer["mood_accuracy"], "reviewer_notes": answer["notes"]})

    def block(item_ids: list[str]) -> dict:
        item_means = [mean(by_item[i].values()) for i in item_ids if by_item.get(i)]
        ratings = [r for i in item_ids for r in by_item.get(i, {}).values()]
        acc = Counter(a for i in item_ids for a in accuracy_by_item.get(i, {}).values())
        judged = acc["yes"] + acc["no"]
        return {"items": len(item_means), "ratings": len(ratings),
                "mean_relevance_1_5": round(mean(item_means), 2) if item_means else None,
                "sd_of_item_means": round(stdev(item_means), 2) if len(item_means) > 1 else None,
                "ci95_bootstrap": bootstrap_mean_ci(item_means),
                "mood_labels_accurate": dict(acc),
                "mood_yes_share_of_yes_no": round(acc["yes"] / judged, 2) if judged else None}

    methods = {}
    for method in METHODS:
        ids = [i for i, k in key.items() if k["method"] == method]
        methods[method] = {"all": block(ids),
                           **{g: block([i for i in ids if key[i]["availability"] == g]) for g in GROUPS},
                           "by_profile": {p: block([i for i in ids if key[i]["profile"] == p])
                                          for p in sorted({key[i]["profile"] for i in ids})},
                           "per_reviewer_mean": {c: round(mean(by_item[i][c] for i in ids if c in by_item.get(i, {})), 2)
                                                 for c in complete},
                           "per_reviewer_ci95_bootstrap": {
                               c: bootstrap_mean_ci([by_item[i][c] for i in ids if c in by_item.get(i, {})])
                               for c in complete}}

    agreement = {"krippendorff_alpha_interval_relevance": krippendorff_alpha([list(v.values()) for v in by_item.values()]),
                 "krippendorff_alpha_nominal_mood_accuracy": krippendorff_alpha(
                     [list(v.values()) for v in accuracy_by_item.values()], "nominal"),
                 **pairwise_rating_agreement(by_item)}

    # The AI judge rated the archived v1 packet. Rows are matched by (profile, book): the judge gave the same
    # book the same score within a profile, so its score carries over to the v2 packet where the book recurs.
    ai_key = {k["rating_id"]: k for k in read_csv(ai_key_path)}
    ai_by_book = {}
    for r in read_csv(ai_path):
        if r.get("ai_relevance_rating_1_5") and r["rating_id"] in ai_key:
            k = ai_key[r["rating_id"]]
            ai_by_book[(k["profile"], k["book_id"])] = int(r["ai_relevance_rating_1_5"])
    ai = {i: ai_by_book[(k["profile"], k["book_id"])] for i, k in key.items() if (k["profile"], k["book_id"]) in ai_by_book}
    shared = [i for i in by_item if i in ai]
    v1_pairs = {(k["profile"], k["book_id"]) for k in ai_key.values()}
    v2_pairs = {(k["profile"], k["book_id"]) for k in key.values()}
    vs_ai = {"note": "The AI judge (claude-opus-5-5) is a single machine rater, not a human. It rated the archived "
                     "v1 packet; scores are matched to this packet by profile and book, so only overlapping rows count.",
             "packets": {"ai_judge": "v1 sheets (archive_v1_packet/, ranked from books_sample_5000_with_moods.csv, "
                                     "mood tagger v1)",
                         "human_reviewers": "v2 sheets (human_comparison_key.csv, ranked from "
                                            "books_sample_5000_with_moods_v2.csv, mood tagger v2)",
                         "distinct_profile_book_pairs_v1": len(v1_pairs),
                         "distinct_profile_book_pairs_v2": len(v2_pairs),
                         "pairs_in_both": len(v1_pairs & v2_pairs)},
             "rows_with_ai_score": len(ai),
             "items_compared": len(shared),
             "spearman_item_mean_vs_ai": spearman([mean(by_item[i].values()) for i in shared], [ai[i] for i in shared]),
             "mean_human_minus_ai": round(mean(mean(by_item[i].values()) - ai[i] for i in shared), 2) if shared else None,
             "ai_mean_by_method": {m: round(mean(v), 2) if (v := [ai[i] for i in ai if key.get(i, {}).get("method") == m])
                                   else None for m in METHODS},
             "ai_rows_by_method": {m: sum(key.get(i, {}).get("method") == m for i in ai) for m in METHODS},
             "per_reviewer": {c: {"items_compared": len(rows := [i for i in shared if c in by_item[i]]),
                                  "spearman_vs_ai": spearman([by_item[i][c] for i in rows], [ai[i] for i in rows]),
                                  "mean_minus_ai": round(mean(by_item[i][c] - ai[i] for i in rows), 2) if rows else None}
                              for c in complete}}

    summary = {"generated_on": date.today().isoformat(),
               "status": _status(complete, started, "reviewer"),
               "reviewer_count": len(complete),
               "reviewer_codes": complete,
               "reviewers": _reviewer_table(sheets, registry),
               "rating_rows_completed": len(responses),
               "rating_distribution": dict(sorted(Counter(r["relevance_rating_1_5"] for r in responses).items())),
               "rating_distribution_by_reviewer": {
                   c: dict(sorted(Counter(r["relevance_rating_1_5"] for r in responses
                                          if r["reviewer_code"] == c).items())) for c in complete},
               "protocol_deviations": {
                   "mood_accuracy_on_rows_without_usable_description_ignored": dict(ignored_accuracy)},
               "catalog_note": "The 96-row packet is ranked from the catalog the app uses, "
                               "data/processed/books_sample_5000_with_moods_v2.csv (mood tagger v2). The earlier v1 "
                               "packet is archived in results/experiments/archive_v1_packet/.",
               "method_results": methods,
               "inter_rater_agreement": agreement,
               "human_vs_ai_judge": vs_ai,
               "interpretation_rules": [
                   "Means are averaged per item first (each book-row weighs the same, whatever the number of raters).",
                   "Overlapping 95% intervals mean the methods are not distinguishable with this sample.",
                   "The sample is the top 3 per profile/method/description group; it does not measure the whole catalog."],
               "keys": {"reviewer_sheets": _rel(reviews_dir / "recommendations"),
                        "method_key_file": _rel(key_path)}}
    return summary, responses


# --------------------------------------------------------------------------- moods
def _tagger_labels(tags: str) -> set[str]:
    return {t.strip() for t in (tags or "").split(";")} & set(MOODS)


def tagger_scores(pairs: list[tuple[set[str], set[str]]]) -> dict:
    """pairs = (human labels, tagger labels). 'Untagged' tagger output = empty set."""
    if not pairs:
        return {"items": 0}
    tp = sum(len(h & t) for h, t in pairs)
    used = sum(len(t) for _, t in pairs)
    gold = sum(len(h) for h, _ in pairs)
    precision, recall = (tp / used if used else None), (tp / gold if gold else None)
    tagged = [(h, t) for h, t in pairs if t]
    per_label = {}
    for m in MOODS:
        both = sum(m in h and m in t for h, t in pairs)
        t_used, h_used = sum(m in t for _, t in pairs), sum(m in h for h, _ in pairs)
        per_label[m] = {"tagger_used": t_used, "human_used": h_used, "agreed": both,
                        "precision": round(both / t_used, 2) if t_used else None,
                        "recall": round(both / h_used, 2) if h_used else None}
    return {"items": len(pairs),
            "coverage_tagger_gave_a_mood": round(len(tagged) / len(pairs), 4),
            "human_gave_a_mood": round(sum(bool(h) for h, _ in pairs) / len(pairs), 4),
            "missed_human_had_mood_tagger_none": sum(bool(h) and not t for h, t in pairs),
            "exact_set_match": round(sum(h == t for h, t in pairs) / len(pairs), 4),
            "mean_jaccard": round(mean(jaccard(h, t) for h, t in pairs), 4),
            "mean_jaccard_on_tagged_items": round(mean(jaccard(h, t) for h, t in tagged), 4) if tagged else None,
            "micro_precision": round(precision, 4) if precision is not None else None,
            "micro_recall": round(recall, 4) if recall is not None else None,
            "micro_f1": round(2 * precision * recall / (precision + recall), 4) if precision and recall else None,
            "per_label": per_label}


def _average(scores: list[dict], field: str) -> float | None:
    values = [s[field] for s in scores if s.get(field) is not None]
    return round(mean(values), 4) if values else None


def summarize_moods(reviews_dir: Path = HUMAN_REVIEWS_DIR, key_path: Path = MOOD_KEY_PATH) -> tuple[dict, list[dict]]:
    registry = {r["reviewer_code"]: r for r in read_csv(reviews_dir / "reviewers.csv")}
    sheets = load_sheets("moods", reviews_dir)
    key = {k["review_id"]: k for k in read_csv(key_path)}
    complete = [c for c, s in sheets.items() if s["complete"]]
    started = [c for c, s in sheets.items() if s["answered"] and not s["complete"]]
    samples = sorted({k["sample"] for k in key.values()})

    responses, by_item = [], defaultdict(dict)
    for code in complete:
        for review_id, answer in sheets[code]["answered"].items():
            k = key[review_id]
            by_item[review_id][code] = answer["labels"]
            responses.append({"reviewer_code": code, "review_id": review_id, "book_id": k["book_id"],
                              "sample": k["sample"], "evidence_shown": k["evidence_shown"],
                              "human_mood_tags": "; ".join(sorted(answer["labels"])) or NO_MOOD,
                              "model_mood_tags_v1": k["model_mood_tags_v1"], "model_mood_tags_v2": k["model_mood_tags_v2"],
                              "reviewer_notes": answer["notes"]})

    versions = {}
    for version in ("v1", "v2"):
        column = f"model_mood_tags_{version}"
        per_sample = {}
        for sample in (*samples, "all"):
            ids = [i for i in key if sample in ("all", key[i]["sample"])]
            per_reviewer = {c: tagger_scores([(by_item[i][c], _tagger_labels(key[i][column]))
                                              for i in ids if c in by_item.get(i, {})]) for c in complete}
            per_sample[sample] = {
                "per_reviewer": per_reviewer,
                "mean_over_reviewers": {f: _average(list(per_reviewer.values()), f) for f in
                                        ("coverage_tagger_gave_a_mood", "exact_set_match", "mean_jaccard",
                                         "mean_jaccard_on_tagged_items", "micro_precision", "micro_recall", "micro_f1")}}
        versions[version] = per_sample

    v2_minus_v1 = {}
    for sample in (*samples, "all"):
        ids = [i for i in key if sample in ("all", key[i]["sample"])]
        v2_minus_v1[sample] = {}
        for c in complete:
            diffs = [jaccard(by_item[i][c], _tagger_labels(key[i]["model_mood_tags_v2"]))
                     - jaccard(by_item[i][c], _tagger_labels(key[i]["model_mood_tags_v1"]))
                     for i in ids if c in by_item.get(i, {})]
            v2_minus_v1[sample][c] = {"items": len(diffs),
                                      "mean_jaccard_difference": round(mean(diffs), 4) if diffs else None,
                                      "ci95_bootstrap": bootstrap_mean_ci(diffs),
                                      "v2_better": sum(d > 0 for d in diffs), "v1_better": sum(d < 0 for d in diffs),
                                      "same": sum(d == 0 for d in diffs)}

    human_agreement = {"mean_pairwise_jaccard": None, "per_label_krippendorff_alpha_nominal": {}}
    pairs = [jaccard(labels[a], labels[b]) for labels in by_item.values()
             for n, a in enumerate(sorted(labels)) for b in sorted(labels)[n + 1:]]
    if pairs:
        human_agreement["mean_pairwise_jaccard"] = round(mean(pairs), 4)
    for m in MOODS:
        human_agreement["per_label_krippendorff_alpha_nominal"][m] = krippendorff_alpha(
            [[m in labels for labels in item.values()] for item in by_item.values()], "nominal")

    summary = {"generated_on": date.today().isoformat(),
               "status": _status(complete, started, "mood reviewer"),
               "reviewer_count": len(complete),
               "reviewer_codes": complete,
               "reviewers": _reviewer_table(sheets, registry),
               "reviewed_items_per_reviewer": len(key),
               "samples": {s: sum(k["sample"] == s for k in key.values()) for s in samples},
               "sample_notes": {
                   "original": "25 descriptions >= 50 words (seed 20261023). The AI-judge error summary on these "
                               "books guided the v2 rules, so v2 results here are optimistic.",
                   "holdout_desc": "New descriptions >= 50 words, not used during v2 development.",
                   "holdout_subj": "Books with no description; reviewers see title, author and subjects only. "
                                   "This is the evidence v2 uses for most of its extra coverage."},
               "tagger_vs_humans": versions,
               "v2_minus_v1_jaccard_per_reviewer": v2_minus_v1,
               "human_human_agreement": human_agreement,
               "catalog_coverage": coverage(),
               "keys": {"reviewer_sheets": _rel(reviews_dir / "moods"),
                        "model_key_file": _rel(key_path)}}
    return summary, responses


# --------------------------------------------------------------------------- report text
def _fmt(value, pct: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:.0%}" if pct else f"{value:.2f}"


def report_section(rec: dict, mood: dict) -> str:
    cov = mood["catalog_coverage"]
    v1, v2 = cov["v1"], cov["v2"]
    no_desc = v2["by_description_stratum"].get("no_description", {})
    lines = [
        "## Evaluation",
        "",
        f"_Generated on {rec['generated_on']} by `python3 -m src.evaluation.human_review_summary`._",
        "",
        "### Which mood catalogue the application uses",
        "",
        f"The web app (`app.py`) and the terminal recommender both load `{cov['catalog']}` "
        "(set in `src/config.py` as `CATALOG_PATH`). Its `mood_tags` column comes from mood tagger v2, which scores "
        "Open Library subjects and description keywords. The column `mood_tags_v1` keeps the earlier "
        "description-only tags for comparison. The 96-row blinded recommendation packet rated by reviewers was "
        "ranked from this same v2 catalogue, so the method results describe the system as it is deployed. "
        "Mood-tagger v1 and v2 are compared separately on the mood-annotation sample.",
        "",
        "### Mood-tag coverage",
        "",
        "| Tagger | Books with at least one mood | Untagged | Coverage | Coverage, no-description books |",
        "|---|---|---|---|---|",
        f"| v1 (description only) | {v1['tagged']:,} | {v1['untagged']:,} | {_fmt(v1['coverage'], True)} | "
        f"{_fmt(v1['by_description_stratum'].get('no_description', {}).get('coverage'), True)} |",
        f"| v2 (subjects + description, used by the app) | {v2['tagged']:,} | {v2['untagged']:,} | "
        f"{_fmt(v2['coverage'], True)} | {_fmt(no_desc.get('coverage'), True)} |",
        "",
        f"{v2['untagged']:,} of {cov['books']:,} books ({_fmt(v2['untagged'] / cov['books'], True)}) are still untagged "
        "under v2. The app does not show a mood for them. Of the v2-tagged books, "
        f"{no_desc.get('tagged', 0):,} have no description and were tagged from subjects alone.",
        "",
    ]

    lines += ["### Mood-tag accuracy against human annotations", ""]
    if not mood["reviewer_count"]:
        lines += [f"Status: {mood['status']}. No human mood accuracy is reported.", ""]
    else:
        samples = mood["samples"]
        lines += [f"Completed mood sheets: {mood['reviewer_count']} ({', '.join(mood['reviewer_codes'])}). Each reviewer "
                  f"annotated the same {mood['reviewed_items_per_reviewer']} books independently ("
                  + ", ".join(f"{n} `{s}`" for s, n in samples.items()) + "). Results are shown for each reviewer "
                  "first; combined figures are given only when at least two reviewers have finished.", ""]
        for code in mood["reviewer_codes"]:
            lines += [f"#### Reviewer {code}", "",
                      "| Sample | n | Tagger | Coverage | Exact match | Mean Jaccard | Micro F1 |",
                      "|---|---|---|---|---|---|---|"]
            for sample in (*samples, "all"):
                for version in ("v1", "v2"):
                    m = mood["tagger_vs_humans"][version][sample]["per_reviewer"][code]
                    lines.append(f"| {sample} | {m['items']} | {version} | "
                                 f"{_fmt(m['coverage_tagger_gave_a_mood'], True)} | {_fmt(m['exact_set_match'], True)} | "
                                 f"{_fmt(m['mean_jaccard'])} | {_fmt(m['micro_f1'])} |")
            lines += ["", "Paired difference, v2 minus v1 mean Jaccard (same books, same reviewer):", ""]
            for sample in (*samples, "all"):
                d = mood["v2_minus_v1_jaccard_per_reviewer"][sample][code]
                ci = d["ci95_bootstrap"]
                lines.append(f"- `{sample}` (n = {d['items']}): {_fmt(d['mean_jaccard_difference'])}, 95% CI "
                             f"{f'{ci[0]:.2f} to {ci[1]:.2f}' if ci else 'n/a'}; v2 closer on {d['v2_better']}, "
                             f"v1 closer on {d['v1_better']}, tied on {d['same']}.")
            lines.append("")
        if mood["reviewer_count"] >= 2:
            lines += ["#### Combined across reviewers", "",
                      "Each reviewer is scored separately, then the scores are averaged.", "",
                      "| Sample | Tagger | Coverage | Exact match | Mean Jaccard | Jaccard on tagged | Micro F1 |",
                      "|---|---|---|---|---|---|---|"]
            for sample in (*samples, "all"):
                for version in ("v1", "v2"):
                    m = mood["tagger_vs_humans"][version][sample]["mean_over_reviewers"]
                    lines.append(f"| {sample} | {version} | {_fmt(m['coverage_tagger_gave_a_mood'], True)} | "
                                 f"{_fmt(m['exact_set_match'], True)} | {_fmt(m['mean_jaccard'])} | "
                                 f"{_fmt(m['mean_jaccard_on_tagged_items'])} | {_fmt(m['micro_f1'])} |")
            ha = mood["human_human_agreement"]
            alphas = {k: v for k, v in ha["per_label_krippendorff_alpha_nominal"].items() if v is not None}
            lines += ["", f"Human-human mean pairwise Jaccard: {_fmt(ha['mean_pairwise_jaccard'])} "
                          "(an approximate ceiling for any tagger on this sample)."]
            if alphas:
                lines.append("Agreement between reviewers per mood (Krippendorff's alpha, nominal, label present or "
                             "absent): " + ", ".join(f"{k} {_fmt(v)}" for k, v in alphas.items())
                             + f" (range {_fmt(min(alphas.values()))} to {_fmt(max(alphas.values()))}).")
            lines.append("")
        else:
            lines += ["Combined results and human-human agreement are not reported: only one reviewer has finished.", ""]
        holdout = sum(n for s, n in samples.items() if s.startswith("holdout"))
        lines += [f"Scope: the held-out samples total {holdout} books "
                  f"({', '.join(f'{n} `{s}`' for s, n in samples.items() if s.startswith('holdout'))}). "
                  "Intervals on samples this small are wide, so these figures describe agreement on these books only. "
                  "They do not establish the tagger's accuracy across the 5,000-book catalogue or for other readers. "
                  "The `original` sample informed v2 development, so its v2 figures are optimistic.", ""]

    lines += ["### Recommendation methods against human ratings", ""]
    ai = rec["human_vs_ai_judge"]
    pk = ai["packets"]
    packet_note = (f"Sheet versions: human reviewers rated the v2 sheets, ranked from `books_sample_5000_with_moods_v2.csv` "
                   f"(mood tagger v2, the catalogue the app uses). The earlier AI-judge ratings (claude-opus-5-5, one "
                   f"machine rater) were made on the v1 sheets, ranked from `books_sample_5000_with_moods.csv` (mood "
                   f"tagger v1) and archived in `results/experiments/archive_v1_packet/`. The two sheets share "
                   f"{pk['pairs_in_both']} of {pk['distinct_profile_book_pairs_v2']} distinct profile-book pairs; most "
                   "differences are in the `mood` and `guided` rows. AI-judge method means therefore describe a "
                   "different set of books from the human method means and must not be compared with them directly. "
                   f"Human-vs-AI comparisons below use only the {ai['rows_with_ai_score']} of 96 v2 rows whose profile "
                   "and book also appear in the v1 sheets.")
    if not rec["reviewer_count"]:
        lines += [f"Status: {rec['status']}. No human method comparison is reported.", "", packet_note, ""]
    else:
        lines += [f"Completed recommendation sheets: {rec['reviewer_count']} ({', '.join(rec['reviewer_codes'])}). "
                  "Each reviewer rated all 96 blinded rows (24 per method) independently; method keys were joined "
                  "only after rating. Results are shown for each reviewer first.", "", packet_note, "",
                  "#### By reviewer", "",
                  "| Reviewer | " + " | ".join(f"{m} mean (95% CI)" for m in METHODS)
                  + " | Rating distribution | Spearman vs AI judge (n) |",
                  "|---|" + "---|" * (len(METHODS) + 2)]
        for code in rec["reviewer_codes"]:
            cells = []
            for method in METHODS:
                r = rec["method_results"][method]
                ci = r["per_reviewer_ci95_bootstrap"].get(code)
                cells.append(f"{_fmt(r['per_reviewer_mean'].get(code))} "
                             f"({f'{ci[0]:.2f}-{ci[1]:.2f}' if ci else 'n/a'})")
            dist = rec["rating_distribution_by_reviewer"][code]
            per_ai = ai["per_reviewer"][code]
            lines.append(f"| {code} | " + " | ".join(cells) + " | "
                         + ", ".join(f"{v} x {k}" for k, v in dist.items()) + " | "
                         f"{_fmt(per_ai['spearman_vs_ai'])} ({per_ai['items_compared']}) |")
        lines.append("")
        for code in rec["reviewer_codes"]:
            dist = rec["rating_distribution_by_reviewer"][code]
            top = dist.get(5, 0) / sum(dist.values()) if dist else 0
            if top >= 0.8:
                lines.append(f"Reviewer {code} gave the top score to {dist.get(5, 0)} of {sum(dist.values())} rows. "
                             "This ceiling effect means the 1-5 sheet cannot separate the methods for this reviewer; "
                             "a pairwise-preference pilot is kept separately in `results/experiments/pairwise_pilot/`.")
        lines.append("")
        if rec["reviewer_count"] >= 2:
            ag = rec["inter_rater_agreement"]
            lines += ["#### Combined across reviewers", "",
                      "Item means are averaged over reviewers first, so each row weighs the same.", "",
                      "| Method | Mean relevance (1-5) | 95% CI | Usable description | No usable description |",
                      "|---|---|---|---|---|"]
            for method in METHODS:
                r = rec["method_results"][method]
                ci = r["all"]["ci95_bootstrap"]
                lines.append(f"| {method} | {_fmt(r['all']['mean_relevance_1_5'])} | "
                             f"{f'{ci[0]:.2f}-{ci[1]:.2f}' if ci else 'n/a'} | "
                             f"{_fmt(r['usable_description']['mean_relevance_1_5'])} | "
                             f"{_fmt(r['no_usable_description']['mean_relevance_1_5'])} |")
            alpha = ag["krippendorff_alpha_interval_relevance"]
            lines += ["", f"Inter-rater agreement: Krippendorff's alpha (interval) = "
                          f"{_fmt(alpha)}; exact agreement "
                          f"{_fmt(ag['exact_agreement'], True)}; within one point {_fmt(ag['within_one_point'], True)}."
                          + (" Alpha near or below zero means the reviewers agreed on which rows fit better no more "
                             "than chance would predict; the high within-one-point figure mainly reflects that both "
                             "used only the top of the scale." if alpha is not None and alpha < 0.2 else ""),
                      f"Agreement on the mood-accuracy column (yes / no / uncertain, rows with a usable description): "
                      f"Krippendorff's alpha (nominal) = {_fmt(ag['krippendorff_alpha_nominal_mood_accuracy'])}.",
                      f"Combined human vs AI judge: Spearman rho = {_fmt(ai['spearman_item_mean_vs_ai'])} over "
                      f"{ai['items_compared']} matched rows; mean human minus AI = {_fmt(ai['mean_human_minus_ai'])}.",
                      ""]
        else:
            lines += ["Combined results and inter-rater agreement are not reported: only one reviewer has finished.", ""]
        lines += ["Where the 95% intervals overlap, this sample does not show that one method is better. "
                  "The sample is the top 3 per profile and description group, so it does not measure the whole catalogue.",
                  ""]
    return "\n".join(lines)


def main() -> None:
    rec, rec_responses = summarize_recommendations()
    mood, mood_responses = summarize_moods()
    (EXPERIMENTS_DIR / "human_comparison_summary.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    (EXPERIMENTS_DIR / "mood_review_summary.json").write_text(json.dumps(mood, indent=2), encoding="utf-8")
    write_csv(EXPERIMENTS_DIR / "human_recommendation_responses.csv",
              ["reviewer_code", "rating_id", "profile", "method", "description_group", "book_id",
               "relevance_rating_1_5", "mood_labels_accurate", "reviewer_notes"], rec_responses)
    write_csv(EXPERIMENTS_DIR / "human_mood_responses.csv",
              ["reviewer_code", "review_id", "book_id", "sample", "evidence_shown", "human_mood_tags",
               "model_mood_tags_v1", "model_mood_tags_v2", "reviewer_notes"], mood_responses)
    (EXPERIMENTS_DIR / "report_evaluation_section.md").write_text(report_section(rec, mood) + "\n", encoding="utf-8")
    print(f"Recommendations: {rec['status']}\nMoods: {mood['status']}")
    for sheet in rec["reviewers"] + mood["reviewers"]:
        for problem in sheet["problems"]:
            print(f"  [{sheet['reviewer_code']}] {problem}")
    print(f"Wrote summaries, per-response CSVs and {EXPERIMENTS_DIR / 'report_evaluation_section.md'}")


if __name__ == "__main__":
    main()
