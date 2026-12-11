"""PILOT: blinded pairwise preferences between ranking methods (kept separate from the 1-5 rating results).

Why: in the original 1-5 relevance sheet, reviewer R01 gave 86 of 96 rows a 5, so the ratings could not
separate the four methods (a ceiling effect). Asking "which of these two lists would this reader rather get?"
forces a comparison and is usually more discriminating. This module is a pilot of that task. Its files live
only in results/experiments/pairwise_pilot/ and never feed into human_comparison_summary.json.

    python3 -m src.evaluation.pairwise_pilot packet --code P01 --role "classmate, not on the team"
    python3 -m src.evaluation.pairwise_pilot summary

What a reviewer sees (sheets/<CODE>.csv), one row per comparison:
    profile_description, list_a, list_b (each the top 5 books, as the app would show them),
    and answers: preference (A / B / same), strength (slight / clear), reviewer_notes.

Design:
    * All 4 reader profiles x all 6 method pairs. Pairs whose top-5 lists contain the same books are
      dropped (no visible difference to judge) and recorded in protocol.json.
    * Which method is shown as A, and the row order, are randomized per reviewer (seeded by the code).
      The hidden side assignment is in keys/<CODE>.csv; reviewers must not open it.
    * Two comparisons are repeated with the sides swapped, to check consistency. Repeats are scored
      for consistency only, never counted twice in win rates.
    * Results are reported per reviewer first. Combined figures appear only with 2+ complete reviewers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from datetime import date
from itertools import combinations
from math import comb
from pathlib import Path

from src.catalog import load_catalog
from src.config import CATALOG_PATH, EXPERIMENTS_DIR, PROJECT_DIR
from src.evaluation.reviewer_packets import read_csv, write_csv
from src.recommendation.engine import READER_PROFILES, recommend

PILOT_DIR = EXPERIMENTS_DIR / "pairwise_pilot"
METHODS = ("genre", "tfidf", "mood", "guided")
TOP_K = 5
SEED = 20261204
REPEATS = 2
DESCRIPTION_WORDS_SHOWN = 45
SUBJECTS_SHOWN = 6
PREFERENCES = ("a", "b", "same")
STRENGTHS = ("slight", "clear")
CODE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{2,20}$")

REGISTRY_FIELDS = ["reviewer_code", "role", "independent_of_development", "also_rated_original_sheets",
                   "assigned_on", "completed_on", "notes"]
SHEET_FIELDS = ["reviewer_code", "comparison_id", "profile", "profile_description", "list_a", "list_b",
                "preference_a_b_same", "strength_slight_clear", "reviewer_notes"]
KEY_FIELDS = ["comparison_id", "profile", "method_a", "method_b", "repeat_of", "books_a", "books_b"]


def _book_text(rank: int, book: dict) -> str:
    words = (book.get("description") or "").split()
    description = " ".join(words[:DESCRIPTION_WORDS_SHOWN]) + (" ..." if len(words) > DESCRIPTION_WORDS_SHOWN else "")
    subjects = "; ".join([s.strip() for s in (book.get("genres") or "").split(";") if s.strip()][:SUBJECTS_SHOWN])
    return (f"{rank}. {book.get('title', '')} by {book.get('author') or 'Author not listed'}\n"
            f"   Subjects: {subjects or 'none listed'}\n"
            f"   Description: {description or 'none available'}")


def build_comparisons(books: list[dict]) -> tuple[list[dict], list[dict]]:
    """Return (comparisons, dropped). Each comparison holds the two methods' top-5 lists for one profile."""
    comparisons, dropped = [], []
    for profile, spec in READER_PROFILES.items():
        lists = {m: recommend(books, spec["genres"], spec["moods"], strategy=m, limit=TOP_K) for m in METHODS}
        for x, y in combinations(METHODS, 2):
            ids_x, ids_y = [b["book_id"] for b in lists[x]], [b["book_id"] for b in lists[y]]
            if set(ids_x) == set(ids_y):
                dropped.append({"profile": profile, "methods": [x, y], "reason": "same five books"})
                continue
            comparisons.append({"profile": profile, "methods": (x, y), "lists": {x: lists[x], y: lists[y]},
                                "shared_books": len(set(ids_x) & set(ids_y))})
    return comparisons, dropped


def _registry_path(pilot_dir: Path) -> Path:
    return pilot_dir / "reviewers.csv"


def create_packet(code: str, role: str = "", independent: str = "yes", also_rated_original: str = "no",
                  notes: str = "", pilot_dir: Path = PILOT_DIR, catalog_path: Path = CATALOG_PATH) -> dict[str, Path]:
    if not CODE_PATTERN.match(code):
        raise ValueError("Reviewer code must be 2-20 letters, digits, '_' or '-' (for example P01).")
    sheet_path, key_path = pilot_dir / "sheets" / f"{code}.csv", pilot_dir / "keys" / f"{code}.csv"
    registry = read_csv(_registry_path(pilot_dir))
    if any(r["reviewer_code"] == code for r in registry) or sheet_path.exists() or key_path.exists():
        raise FileExistsError(f"Pilot reviewer {code} already exists; existing responses are never overwritten.")

    books = load_catalog(catalog_path)
    comparisons, dropped = build_comparisons(books)
    rng = random.Random(f"{SEED}|{code}")
    sheet, key = [], []

    def add(comp: dict, method_a: str, method_b: str, repeat_of: str = "") -> str:
        cid = hashlib.sha256(f"{SEED}|{code}|{comp['profile']}|{method_a}|{method_b}|{repeat_of}".encode()).hexdigest()[:10]
        list_a, list_b = comp["lists"][method_a], comp["lists"][method_b]
        sheet.append({"reviewer_code": code, "comparison_id": cid, "profile": comp["profile"],
                      "profile_description": READER_PROFILES[comp["profile"]]["description"],
                      "list_a": "\n".join(_book_text(i, b) for i, b in enumerate(list_a, 1)),
                      "list_b": "\n".join(_book_text(i, b) for i, b in enumerate(list_b, 1)),
                      "preference_a_b_same": "", "strength_slight_clear": "", "reviewer_notes": ""})
        key.append({"comparison_id": cid, "profile": comp["profile"], "method_a": method_a, "method_b": method_b,
                    "repeat_of": repeat_of, "books_a": "; ".join(b["book_id"] for b in list_a),
                    "books_b": "; ".join(b["book_id"] for b in list_b)})
        return cid

    originals = []
    for comp in comparisons:
        a, b = comp["methods"] if rng.random() < 0.5 else comp["methods"][::-1]
        originals.append((comp, a, b, add(comp, a, b)))
    for comp, a, b, cid in rng.sample(originals, min(REPEATS, len(originals))):
        add(comp, b, a, repeat_of=cid)  # same pair, sides swapped
    order = list(range(len(sheet)))
    rng.shuffle(order)
    sheet = [sheet[i] for i in order]

    write_csv(sheet_path, SHEET_FIELDS, sheet)
    write_csv(key_path, KEY_FIELDS, key)
    registry.append({"reviewer_code": code, "role": role, "independent_of_development": independent,
                     "also_rated_original_sheets": also_rated_original, "assigned_on": date.today().isoformat(),
                     "completed_on": "", "notes": notes})
    write_csv(_registry_path(pilot_dir), REGISTRY_FIELDS, registry)
    _write_protocol(pilot_dir, catalog_path, comparisons, dropped)
    return {"sheet": sheet_path, "key": key_path}


def _write_protocol(pilot_dir: Path, catalog_path: Path, comparisons: list[dict], dropped: list[dict]) -> None:
    try:
        catalog = catalog_path.resolve().relative_to(PROJECT_DIR).as_posix()
    except ValueError:
        catalog = str(catalog_path)
    protocol = {
        "status": "PILOT. Kept separate from the original 1-5 rating results; not merged with them.",
        "reason": "Ceiling effect in the 1-5 relevance sheet (R01: 86 of 96 rows rated 5).",
        "catalog": catalog,
        "catalog_sha256": hashlib.sha256(catalog_path.read_bytes()).hexdigest(),
        "seed": SEED, "top_k": TOP_K, "profiles": list(READER_PROFILES), "methods": list(METHODS),
        "comparisons_per_reviewer": len(comparisons) + min(REPEATS, len(comparisons)),
        "unique_comparisons": len(comparisons), "consistency_repeats": min(REPEATS, len(comparisons)),
        "dropped_pairs": dropped,
        "shown_per_book": f"title, author, first {SUBJECTS_SHOWN} subjects, first {DESCRIPTION_WORDS_SHOWN} "
                          "words of the description. Mood tags, scores and method names are hidden.",
        "question": "For a reader who wants <profile description>, which list would they rather receive? "
                    "A, B, or same; then slight or clear.",
        "analysis": "Per reviewer: wins/losses/ties per method pair (repeats excluded), each method's win share "
                    "(ties count half), exact two-sided sign test per pair with ties excluded, share of non-tie "
                    "answers, and consistency on the side-swapped repeats. Combined only with 2+ reviewers.",
        "limitations": "Pilot size: 4 profiles, so each method pair has at most 4 judgments per reviewer. "
                       "It tests whether the task discriminates, not which method is best."}
    pilot_dir.mkdir(parents=True, exist_ok=True)
    (pilot_dir / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------- summary
def sign_test_p(wins: int, losses: int) -> float | None:
    """Exact two-sided binomial sign test (ties excluded)."""
    n = wins + losses
    if not n:
        return None
    tail = sum(comb(n, k) for k in range(0, min(wins, losses) + 1)) / 2 ** n
    return round(min(1.0, 2 * tail), 4)


def load_answers(code: str, pilot_dir: Path = PILOT_DIR) -> dict:
    rows, key = read_csv(pilot_dir / "sheets" / f"{code}.csv"), {k["comparison_id"]: k
                                                                 for k in read_csv(pilot_dir / "keys" / f"{code}.csv")}
    answers, problems = {}, []
    for row in rows:
        pref = (row.get("preference_a_b_same") or "").strip().casefold()
        strength = (row.get("strength_slight_clear") or "").strip().casefold()
        if not pref:
            continue
        if pref not in PREFERENCES:
            problems.append(f"{row['comparison_id']}: preference '{pref}' is not A, B or same")
            continue
        if strength and strength not in STRENGTHS:
            problems.append(f"{row['comparison_id']}: strength '{strength}' is not slight or clear")
        k = key[row["comparison_id"]]
        winner = {"a": k["method_a"], "b": k["method_b"], "same": None}[pref]
        answers[row["comparison_id"]] = {**k, "winner": winner, "strength": strength}
    return {"rows": len(rows), "answers": answers, "problems": problems,
            "complete": bool(rows) and len(answers) == len(rows) and not problems}


def _score(answers: list[dict]) -> dict:
    pairs = {}
    for x, y in combinations(METHODS, 2):
        relevant = [a for a in answers if {a["method_a"], a["method_b"]} == {x, y}]
        wx, wy = sum(a["winner"] == x for a in relevant), sum(a["winner"] == y for a in relevant)
        pairs[f"{x} vs {y}"] = {"judgments": len(relevant), f"{x}_wins": wx, f"{y}_wins": wy,
                                "same": len(relevant) - wx - wy, "sign_test_p": sign_test_p(wx, wy)}
    methods = {}
    for m in METHODS:
        involved = [a for a in answers if m in (a["method_a"], a["method_b"])]
        wins = sum(a["winner"] == m for a in involved)
        ties = sum(a["winner"] is None for a in involved)
        methods[m] = {"judgments": len(involved), "wins": wins, "ties": ties, "losses": len(involved) - wins - ties,
                      "win_share_ties_half": round((wins + 0.5 * ties) / len(involved), 3) if involved else None}
    decided = [a for a in answers if a["winner"]]
    return {"judgments": len(answers), "non_tie_share": round(len(decided) / len(answers), 3) if answers else None,
            "clear_share_of_non_ties": round(sum(a["strength"] == "clear" for a in decided) / len(decided), 3)
            if decided else None,
            "methods": methods, "pairs": pairs}


def design_limits(pilot_dir: Path = PILOT_DIR) -> dict | None:
    """What the pilot design can show at best, from the hidden keys only (no reviewer answers are read).

    For each method pair: how many profiles still have two different lists to compare (identical lists
    are dropped), how many books the two lists share, and the smallest sign-test p-value reachable if
    every non-tie answer favoured the same method, for 1 and for 2 reviewers.
    """
    keys = sorted((pilot_dir / "keys").glob("*.csv")) if (pilot_dir / "keys").exists() else []
    if not keys:
        return None
    # Book lists depend only on catalogue and profile, so any reviewer's key gives the same comparisons.
    primary = [k for k in read_csv(keys[0]) if not k["repeat_of"]]
    pairs = {}
    for x, y in combinations(METHODS, 2):
        rows = [k for k in primary if {k["method_a"], k["method_b"]} == {x, y}]
        shared = [len(set(k["books_a"].split("; ")) & set(k["books_b"].split("; "))) for k in rows]
        pairs[f"{x} vs {y}"] = {
            "profiles_compared": len(rows),
            "profiles_dropped_identical_lists": len(READER_PROFILES) - len(rows),
            "shared_books_of_5": shared,
            "min_p_one_reviewer": sign_test_p(len(rows), 0),
            "min_p_two_reviewers": sign_test_p(2 * len(rows), 0),
        }
    shared_all = [s for p in pairs.values() for s in p["shared_books_of_5"]]
    return {"source": f"keys/{keys[0].name} (book lists only; identical for every reviewer)",
            "unique_comparisons": len(primary),
            "dropped_identical_lists": sum(p["profiles_dropped_identical_lists"] for p in pairs.values()),
            "comparisons_sharing_4_of_5_books": sum(s == 4 for s in shared_all),
            "pairs": pairs,
            "pairs_that_could_reach_p_below_0.05_with_two_unanimous_reviewers":
                [p for p, v in pairs.items() if v["min_p_two_reviewers"] is not None and v["min_p_two_reviewers"] < 0.05],
            "bonferroni_alpha_six_pairs": round(0.05 / len(pairs), 4),
            "pairs_that_could_pass_bonferroni_with_two_unanimous_reviewers":
                [p for p, v in pairs.items()
                 if v["min_p_two_reviewers"] is not None and v["min_p_two_reviewers"] < 0.05 / len(pairs)]}


def summarize(pilot_dir: Path = PILOT_DIR) -> dict:
    registry = {r["reviewer_code"]: r for r in read_csv(_registry_path(pilot_dir))}
    codes = sorted(p.stem for p in (pilot_dir / "sheets").glob("*.csv")) if (pilot_dir / "sheets").exists() else []
    sheets = {c: load_answers(c, pilot_dir) for c in codes}
    complete = [c for c in codes if sheets[c]["complete"]]
    per_reviewer = {}
    for c in complete:
        answers = list(sheets[c]["answers"].values())
        primary = [a for a in answers if not a["repeat_of"]]
        repeats = [a for a in answers if a["repeat_of"]]
        consistent = sum(sheets[c]["answers"][r["repeat_of"]]["winner"] == r["winner"] for r in repeats)
        per_reviewer[c] = {**_score(primary),
                           "consistency_on_repeats": f"{consistent} of {len(repeats)}" if repeats else "n/a"}
    combined = None
    if len(complete) >= 2:
        combined = _score([a for c in complete for a in sheets[c]["answers"].values() if not a["repeat_of"]])
    return {"generated_on": date.today().isoformat(),
            "status": "PILOT, separate from the original 1-5 rating results",
            "complete_reviewers": complete,
            "reviewers": [{"reviewer_code": c, "role": registry.get(c, {}).get("role", ""),
                           "independent_of_development": registry.get(c, {}).get("independent_of_development", ""),
                           "also_rated_original_sheets": registry.get(c, {}).get("also_rated_original_sheets", ""),
                           "answered": len(sheets[c]["answers"]), "rows": sheets[c]["rows"],
                           "complete": sheets[c]["complete"], "problems": sheets[c]["problems"]} for c in codes],
            "per_reviewer": per_reviewer,
            "combined": combined,
            "combined_note": None if combined else "Not computed: needs at least 2 complete pilot reviewers.",
            "design_limits": design_limits(pilot_dir),
            "interpretation": "Pilot only: at most 4 judgments per method pair per reviewer, so sign-test p-values "
                              "are expected to be large. The pilot asks whether reviewers can express preferences "
                              "(non-tie share, consistency), not which method is best."}


def _design_text(limits: dict | None) -> list[str]:
    if not limits:
        return []
    fmt = lambda p: "n/a" if p is None else f"{p:.3g}"
    lines = ["### What this design can show (from the method key, not from answers)", "",
             f"{limits['unique_comparisons']} comparisons per reviewer remain after dropping "
             f"{limits['dropped_identical_lists']} profile-pair combinations where both methods return the same five "
             f"books; in {limits['comparisons_sharing_4_of_5_books']} of the remaining comparisons the two lists share "
             "4 of 5 books. The methods therefore often produce identical or near-identical lists for these profiles.", "",
             "| Method pair | Profiles compared | Books shared (of 5) | Smallest possible p, 1 reviewer | 2 reviewers |",
             "|---|---|---|---|---|"]
    lines += [f"| {p} | {v['profiles_compared']} | {', '.join(map(str, v['shared_books_of_5'])) or '-'} | "
              f"{fmt(v['min_p_one_reviewer'])} | {fmt(v['min_p_two_reviewers'])} |" for p, v in limits["pairs"].items()]
    reachable = limits["pairs_that_could_reach_p_below_0.05_with_two_unanimous_reviewers"]
    corrected = limits["pairs_that_could_pass_bonferroni_with_two_unanimous_reviewers"]
    lines += ["", "The smallest possible p assumes every non-tie answer favours the same method (exact two-sided sign "
              "test). With one reviewer no pair can reach p < 0.05. With two reviewers, "
              f"{len(reachable)} of {len(limits['pairs'])} pairs could reach p < 0.05, but only if every answer agrees; "
              f"after correcting for {len(limits['pairs'])} pairs (Bonferroni, p < {limits['bonferroni_alpha_six_pairs']}) "
              + (", ".join(corrected) if corrected else "no pair") + " could. "
              "So even a fully completed pilot cannot establish an ordering of the four methods. It can show whether "
              "reviewers give consistent, non-tie preferences, which would justify a larger study with more profiles.", ""]
    return lines


def report_text(summary: dict) -> str:
    lines = ["## Pairwise-preference pilot (separate from the 1-5 rating results)", "",
             f"_Generated on {summary['generated_on']} by `python3 -m src.evaluation.pairwise_pilot summary`._", ""]
    design = _design_text(summary.get("design_limits"))
    if not summary["complete_reviewers"]:
        return "\n".join(lines + ["Status: pending. No pilot sheets are complete, so no pilot preferences are reported.", ""]
                         + design)
    for code, r in summary["per_reviewer"].items():
        lines += [f"### Reviewer {code}", "",
                  f"{r['judgments']} comparisons (repeats excluded); preferred one list in {r['non_tie_share']:.0%}; "
                  f"consistency on side-swapped repeats: {r['consistency_on_repeats']}.", "",
                  "| Method | Judgments | Wins | Ties | Losses | Win share (ties = half) |", "|---|---|---|---|---|---|"]
        lines += [f"| {m} | {v['judgments']} | {v['wins']} | {v['ties']} | {v['losses']} | "
                  f"{v['win_share_ties_half'] if v['win_share_ties_half'] is not None else 'n/a'} |"
                  for m, v in r["methods"].items()]
        lines.append("")
    if summary["combined"]:
        c = summary["combined"]
        lines += ["### Combined across reviewers", "", f"Preferred one list in {c['non_tie_share']:.0%} of judgments.", "",
                  "| Method pair | Judgments | Same | Sign test p |", "|---|---|---|---|"]
        lines += [f"| {p} | {v['judgments']} | {v['same']} | {v['sign_test_p'] if v['sign_test_p'] is not None else 'n/a'} |"
                  for p, v in c["pairs"].items()]
        lines.append("")
    else:
        lines += [summary["combined_note"], ""]
    lines += [summary["interpretation"], ""]
    return "\n".join(lines + design)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    packet = sub.add_parser("packet", help="Create a blinded pilot sheet for one reviewer.")
    packet.add_argument("--code", required=True)
    packet.add_argument("--role", default="")
    packet.add_argument("--independent", default="yes", choices=("yes", "no"))
    packet.add_argument("--also-rated-original", default="no", choices=("yes", "no"),
                        help="'yes' if this person also filled in the original 1-5 sheets (e.g. R01).")
    packet.add_argument("--notes", default="")
    sub.add_parser("summary", help="Summarize completed pilot sheets.")
    args = parser.parse_args()
    if args.command == "packet":
        paths = create_packet(args.code, args.role, args.independent, args.also_rated_original, args.notes)
        print(f"Created pilot sheet {paths['sheet']}\nHidden key (do not send): {paths['key']}\n"
              f"Send the reviewer the sheet and {PILOT_DIR / 'INSTRUCTIONS.md'} only.")
        return
    summary = summarize()
    (PILOT_DIR / "pairwise_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (PILOT_DIR / "pairwise_report_section.md").write_text(report_text(summary), encoding="utf-8")
    print(f"{len(summary['complete_reviewers'])} complete pilot reviewer(s). Wrote {PILOT_DIR / 'pairwise_summary.json'}")
    for r in summary["reviewers"]:
        for problem in r["problems"]:
            print(f"  [{r['reviewer_code']}] {problem}")


if __name__ == "__main__":
    main()
