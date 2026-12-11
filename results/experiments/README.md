# Human evaluation packet

## Current status

The 5,000-row audit found 731 records (14.62%) with descriptions of at least 50 words. Earlier AI-assisted proxy ratings and the AI-assisted mood template were removed on 2026-11-27 (still in git history); they were never human judgments.

`human_comparison_ratings.csv` is the blinded rating sheet. Since 2026-11-27 it is ranked from the v2 catalogue the app uses (`books_sample_5000_with_moods_v2.csv`). The earlier v1 packet, which the AI judge rated, is in `archive_v1_packet/`. It contains 96 rows: four fixed profiles × four ranking methods × two description strata × three recommendations. The methods are `genre`, `tfidf`, `mood`, and `guided`. `human_comparison_key.csv` maps randomized rating IDs back to methods and original catalog IDs; keep this file away from raters until their ratings are complete. `human_comparison_protocol.json` records the catalog hash, seed, cutoff, and procedure.

`human_mood_review.csv` is a separate blind sheet of up to 25 randomly selected descriptions of at least 50 words. Reviewers enter zero or more mood labels from `hopeful`, `dark`, `suspenseful`, `adventurous`, `romantic`, `reflective`, `mysterious`, and `humorous` (semicolon-separated). `human_mood_review_key.csv` holds model labels and IDs; keep it hidden until annotation is complete. This makes it possible to assess mood-tag quality without exposing the model label first.

## AI-judge ratings (not human)

`ai_judge_ratings.csv` and `ai_judge_mood_review.csv` hold blinded ratings from a single AI rater (claude-opus-5-5) on the archived v1 packet (`archive_v1_packet/`). `python3 -m src.evaluation.ai_judge_summary` joins them with the keys and writes `ai_judge_summary.json`. Report these as AI-judge results, never as human ratings. The human sheets remain blank until people complete them.

## Per-reviewer packets (use these, not the master sheets)

`human_comparison_ratings.csv` and `human_mood_review.csv` are the master blank sheets. Reviewers fill their own copies under `human_reviews/`, created with `python3 -m src.evaluation.reviewer_packets --code <CODE>`:

- `human_reviews/reviewers.csv`: reviewer code, role, whether the reviewer is independent of development, assigned and completed dates. Report codes, not names.
- `human_reviews/recommendations/<CODE>.csv`: the same 96 rows in a reviewer-specific order, without the method or the within-group rank.
- `human_reviews/moods/<CODE>.csv`: 65 rows. These are the original 25 descriptions, 20 new held-out descriptions (`holdout_desc`), and 20 books with no description shown by subjects only (`holdout_subj`). Blank means not reviewed; `none` means no mood can be judged.
- `human_reviews/mood_key.csv` (hidden): book ID, sample, and both tagger versions' labels (`model_mood_tags_v1`, `model_mood_tags_v2`). The original 25 rows match `human_mood_review_key.csv`.

The held-out rows exist because the AI-judge error summary on the original 25 guided the v2 rules, and because v2 tags 2,380 books from subjects alone, which a description-only sample can't check.

`python3 -m src.evaluation.human_review_summary` counts only complete, valid sheets. It writes one row per reviewer answer to `human_recommendation_responses.csv` and `human_mood_responses.csv`, and summary metrics to `human_comparison_summary.json` and `mood_review_summary.json`. The summary metrics are method means with bootstrap 95% intervals, Krippendorff's alpha, human-vs-AI Spearman, and tagger v1/v2 coverage, exact match, Jaccard and micro-F1 per reviewer and per sample. Catalogue-wide coverage is in `results/metrics/mood_coverage.json`.

## Procedure

1. Have at least two people independently rate the blinded sheet. (The Week 9 report used one independent reviewer, R01; following professor feedback of 2026-12-04, at least one more independent review is required before results are combined. See the research log.) Use the profile description shown on each row and rate fit from 1 (not a fit) to 5 (excellent fit). Rate mood-label accuracy as `yes`, `no`, or `uncertain`; use `uncertain` when the available text cannot support a judgment. Leave mood accuracy blank when there is no usable description.
2. Keep all ratings independent. Do not share the method key or discuss individual rows before both raters finish. Preserve separate copies or columns for each rater; do not overwrite one person's judgment with another's.
3. Reconnect IDs with the key only after rating. Report method results by profile and description stratum. Include number of ratings and inter-rater agreement; treat small differences as exploratory. This top-three-per-stratum sample measures only the top of each ranked list and cannot establish catalog-wide relevance.
4. Review mood labels independently on a separate random sample of descriptions >=50 words. Record human reviewers and date in the research log, and keep the AI annotations distinguishable from human annotations.
5. Do not claim improvement until independent human ratings are entered and analyzed. The four methods use fixed settings in `src/recommendation/engine.py`; the guided method uses the fixed profile's genre and mood text as the guided inputs in this controlled comparison (it does not simulate a live user's custom answers).

## Pairwise-preference pilot (separate)

R01's 1-5 ratings hit the ceiling (86 of 96 were 5), so the sheet could not separate the methods. `pairwise_pilot/` holds a revised pilot task that asks which of two blinded top-5 lists a reader would rather receive (A / B / same, then slight / clear). It covers 4 profiles × 6 method pairs, drops pairs whose lists contain the same five books, and repeats two comparisons with the sides swapped to check consistency.

```bash
python3 -m src.evaluation.pairwise_pilot packet --code P01 --role "..." [--also-rated-original yes]
# send pairwise_pilot/sheets/P01.csv and pairwise_pilot/INSTRUCTIONS.md; keep pairwise_pilot/keys/ hidden
python3 -m src.evaluation.pairwise_pilot summary   # -> pairwise_summary.json, pairwise_report_section.md
```

The pilot has its own registry (`pairwise_pilot/reviewers.csv`) and outputs. It never feeds into `human_comparison_summary.json` or `report_evaluation_section.md`. With four profiles, each method pair gets at most four judgments per reviewer, so the pilot tests whether the task discriminates. It cannot show which method is best.

## Subject-label normalization

The source's 9,609 distinct subject strings are retained verbatim in the `genres` field as semicolon-separated labels. The audit trims whitespace around each label when counting distinct values, but does not merge synonyms, translate labels, resolve hierarchy, or deduplicate semantically equivalent subjects. At recommendation time, `tokens()` case-folds text and extracts lowercase ASCII alphanumeric tokens; punctuation becomes separators. Genre matching is exact token intersection against profile terms, divided by the number of requested profile tokens. Thus `Mystery and crime` matches `mystery` and `crime`, but there is no ontology or synonym mapping, phrase weighting, stemming, or language normalization. TF-IDF uses the stored genre text as-is (plus title, author, and description). This is a known source of noisy genre matching; any future canonical mapping should be versioned and evaluated as a separate method setting.

## Reproduce the rating packet

From the repository root, run:

```bash
python3 -m src.evaluation.prepare_human_comparison
```

The default sample is deterministic (seed `20261023`), uses the catalogue the app uses (`src/config.py` `CATALOG_PATH`, v2), leaves the mood sheets unchanged unless `--include-mood-review` is given, selects three top-ranked items in each profile/method/description group, and writes the three packet files above. No human ratings are supplied by this command.
