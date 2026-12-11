# Before submitting a report

Work through this list for every progress or final report.

## 1. Regenerate the numbers

```bash
python3 -m src.evaluation.mood_coverage          # coverage for mood tagger v1 and v2
python3 -m src.evaluation.human_review_summary   # human results + report_evaluation_section.md
python3 -m src.evaluation.ai_judge_summary       # AI-judge results (label them as AI, never as human)
python3 -m src.evaluation.pairwise_pilot summary # pairwise pilot (report separately, never merged)
python3 -m src.evaluation.untagged_analysis      # why 1,518 books are untagged (diagnostic; evaluation books excluded)
python3 -m src.evaluation.workflow_evidence      # end-to-end run, failure case, user-facing errors, app/terminal alignment
python3 -m pytest -q                              # all tests must pass
```

Copy the evaluation text from `results/experiments/report_evaluation_section.md`. It already says
which catalogue the app uses, gives coverage next to accuracy, and names the reviewer codes and counts.
If a section says "pending", report it as pending. Never write numbers that aren't in the summary files.

### Current pairwise pilot status (checked 2026-12-11)

P01's sheet now has 21 of 21 required answers. The summary command was rerun and confirms one complete
reviewer. Copy the current `results/experiments/pairwise_pilot/pairwise_report_section.md` into the
submission report as its own subsection. Do not present the design-limit figures in it as reviewer
results. If another reviewer completes a sheet, rerun:

```bash
python3 -m src.evaluation.pairwise_pilot summary
```

Then replace the report's pairwise subsection with the regenerated
`results/experiments/pairwise_pilot/pairwise_report_section.md`.

## 2. Remove placeholders and draft notes

```bash
python3 -m src.evaluation.check_report path/to/report.docx
```

The checker exits with an error while anything like `[model name/version]`, `[confirm]`, `TODO`,
a bracketed estimate such as `[85]%`, "add reviewer counts" or "contributions to be confirmed" is still in the
file. Run it on the **final file you will submit** (the .docx itself, not a draft) and paste its last line,
"No placeholders or draft notes found.", into the submission notes. Fix every line it
prints. Known facts to fill in:

| Placeholder | Replace with | Source |
|---|---|---|
| AI judge model | `claude-opus-5-5` (a single AI rater, not a human) | `results/experiments/ai_judge_*.csv`, column `judge_model` |
| Catalogue used by the app | `data/processed/books_sample_5000_with_moods_v2.csv` (mood tagger v2) | `src/config.py`, `CATALOG_PATH` |
| Catalogue used for the 96-row human packet | the same v2 catalogue as the app | `results/experiments/human_comparison_protocol.json` |
| Packet the AI judge rated | the earlier **v1** sheets, archived in `results/experiments/archive_v1_packet/` (human reviewers rated the **v2** sheets; say so wherever both appear) | `results/experiments/ai_judge_summary.json`, `human_comparison_summary.json` → `human_vs_ai_judge.packets` |
| Completion estimate | a plain number agreed by the team, e.g. `approximately 85%`, with no brackets | team decision |
| Mood coverage | v1: 806 / 5,000 tagged; v2: 3,482 / 5,000 tagged, 1,518 untagged | `results/metrics/mood_coverage.json` |
| Why books are untagged | evidence breakdown of the untagged books (no rules changed) | `results/experiments/untagged_report_section.md`, `results/metrics/untagged_analysis.json` |
| What the pairwise pilot can show | per-pair profiles compared, shared books, smallest possible p | `pairwise_pilot/pairwise_report_section.md` ("What this design can show") |
| Reviewer count and codes | `reviewer_count` and `reviewer_codes` | `results/experiments/human_comparison_summary.json`, `mood_review_summary.json` |

## 3. Verify individual contributions

## Confirmed Team Contributions

| Member | Contribution (this period) | Evidence | Confirmed by | Date |
|---|---|---|---|---|
| Motunrayo | Contributed to the BookNooks recommendation system through mood-based recommendation evaluation, AI-judge analysis, and improvements to recommendation ranking. Helped evaluate the 96-row recommendation comparison and 25-book mood sample and worked on prioritizing recognized genre matches in the recommendation engine. | `engine.py`, `ai_judge_summary.py`, `ai_judge_ratings.csv`, `ai_judge_mood_review.csv`, `ai_judge_summary.json`, `test_engine_ranking.py` | Mahir | December 11, 2026 |

| Member | Contribution | Evidence | Confirmed by | Date |
|---|---|---|---|---|
| Mahir | Supported the BookNooks experiment workflow by working on scripts used to generate and summarize review artifacts. Reviewed the recommendation-comparison and mood-review CSV files, JSON summaries, and protocol documentation. Also helped ensure generated placeholder values were not presented as genuine human-review results. | `human_review_summary.py`; `complete_human_review.py`; `human_comparison_summary.json`; `mood_review_summary.json`; recommendation-comparison and mood-review CSV files; `research_log/research_log.md` | Motunrayo Aduloju | December 11, 2026 |

## 4. Human review status

- Each reviewer has a code in `results/experiments/human_reviews/reviewers.csv`. Use codes in the report.
  Names are optional and appear only in that registry.
- Say whether each reviewer is independent of development (`independent_of_development`). Team members
  who built the tagger or ranker should not be the only reviewers.
- Report how many sheets were complete. Partial sheets are listed by the summary but not counted.
- Report results **by reviewer first**, then combined. `report_evaluation_section.md` does this and leaves out
  combined figures and agreement until at least two reviewers have finished.
- Keep claims to the sample. The held-out mood sample is 40 books (20 described, 20 subject-only): report the
  per-reviewer figures and intervals, and do not describe them as catalogue-wide accuracy.
- The 1-5 recommendation sheet showed a ceiling effect (R01: 86 of 96 rated 5). The pairwise pilot in
  `results/experiments/pairwise_pilot/` is a separate, revised task. Report it in its own subsection and never
  merge its results with the 1-5 ratings.
