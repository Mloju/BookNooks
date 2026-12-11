## Evaluation

_Generated on 2026-12-11 by `python3 -m src.evaluation.human_review_summary`._

### Which mood catalogue the application uses

The web app (`app.py`) and the terminal recommender both load `data/processed/books_sample_5000_with_moods_v2.csv` (set in `src/config.py` as `CATALOG_PATH`). Its `mood_tags` column comes from mood tagger v2, which scores Open Library subjects and description keywords. The column `mood_tags_v1` keeps the earlier description-only tags for comparison. The 96-row blinded recommendation packet rated by reviewers was ranked from this same v2 catalogue, so the method results describe the system as it is deployed. Mood-tagger v1 and v2 are compared separately on the mood-annotation sample.

### Mood-tag coverage

| Tagger | Books with at least one mood | Untagged | Coverage | Coverage, no-description books |
|---|---|---|---|---|
| v1 (description only) | 806 | 4,194 | 16% | 0% |
| v2 (subjects + description, used by the app) | 3,482 | 1,518 | 70% | 65% |

1,518 of 5,000 books (30%) are still untagged under v2. The app does not show a mood for them. Of the v2-tagged books, 2,380 have no description and were tagged from subjects alone.

### Mood-tag accuracy against human annotations

Completed mood sheets: 2 (R01, R02). Each reviewer annotated the same 65 books independently (20 `holdout_desc`, 20 `holdout_subj`, 25 `original`). Results are shown for each reviewer first; combined figures are given only when at least two reviewers have finished.

#### Reviewer R01

| Sample | n | Tagger | Coverage | Exact match | Mean Jaccard | Micro F1 |
|---|---|---|---|---|---|---|
| holdout_desc | 20 | v1 | 80% | 0% | 0.25 | 0.42 |
| holdout_desc | 20 | v2 | 80% | 10% | 0.39 | 0.55 |
| holdout_subj | 20 | v1 | 0% | 20% | 0.20 | n/a |
| holdout_subj | 20 | v2 | 50% | 40% | 0.51 | 0.58 |
| original | 25 | v1 | 92% | 4% | 0.33 | 0.49 |
| original | 25 | v2 | 96% | 4% | 0.41 | 0.58 |
| all | 65 | v1 | 60% | 8% | 0.27 | 0.41 |
| all | 65 | v2 | 77% | 17% | 0.43 | 0.57 |

Paired difference, v2 minus v1 mean Jaccard (same books, same reviewer):

- `holdout_desc` (n = 20): 0.14, 95% CI 0.01 to 0.27; v2 closer on 10, v1 closer on 3, tied on 7.
- `holdout_subj` (n = 20): 0.31, 95% CI 0.07 to 0.53; v2 closer on 9, v1 closer on 1, tied on 10.
- `original` (n = 25): 0.08, 95% CI -0.02 to 0.18; v2 closer on 12, v1 closer on 5, tied on 8.
- `all` (n = 65): 0.17, 95% CI 0.08 to 0.26; v2 closer on 31, v1 closer on 9, tied on 25.

#### Reviewer R02

| Sample | n | Tagger | Coverage | Exact match | Mean Jaccard | Micro F1 |
|---|---|---|---|---|---|---|
| holdout_desc | 20 | v1 | 80% | 0% | 0.30 | 0.49 |
| holdout_desc | 20 | v2 | 80% | 15% | 0.40 | 0.56 |
| holdout_subj | 20 | v1 | 0% | 0% | 0.00 | n/a |
| holdout_subj | 20 | v2 | 50% | 25% | 0.38 | 0.55 |
| original | 25 | v1 | 92% | 0% | 0.34 | 0.50 |
| original | 25 | v2 | 96% | 8% | 0.46 | 0.64 |
| all | 65 | v1 | 60% | 0% | 0.22 | 0.42 |
| all | 65 | v2 | 77% | 15% | 0.42 | 0.59 |

Paired difference, v2 minus v1 mean Jaccard (same books, same reviewer):

- `holdout_desc` (n = 20): 0.09, 95% CI -0.05 to 0.24; v2 closer on 8, v1 closer on 5, tied on 7.
- `holdout_subj` (n = 20): 0.38, 95% CI 0.21 to 0.57; v2 closer on 10, v1 closer on 0, tied on 10.
- `original` (n = 25): 0.12, 95% CI 0.03 to 0.21; v2 closer on 14, v1 closer on 3, tied on 8.
- `all` (n = 65): 0.19, 95% CI 0.11 to 0.28; v2 closer on 32, v1 closer on 8, tied on 25.

#### Combined across reviewers

Each reviewer is scored separately, then the scores are averaged.

| Sample | Tagger | Coverage | Exact match | Mean Jaccard | Jaccard on tagged | Micro F1 |
|---|---|---|---|---|---|---|
| holdout_desc | v1 | 80% | 0% | 0.28 | 0.35 | 0.46 |
| holdout_desc | v2 | 80% | 12% | 0.39 | 0.49 | 0.55 |
| holdout_subj | v1 | 0% | 10% | 0.10 | n/a | n/a |
| holdout_subj | v2 | 50% | 32% | 0.45 | 0.74 | 0.57 |
| original | v1 | 92% | 2% | 0.34 | 0.37 | 0.50 |
| original | v2 | 96% | 6% | 0.44 | 0.45 | 0.61 |
| all | v1 | 60% | 4% | 0.25 | 0.36 | 0.41 |
| all | v2 | 77% | 16% | 0.43 | 0.52 | 0.58 |

Human-human mean pairwise Jaccard: 0.71 (an approximate ceiling for any tagger on this sample).
Agreement between reviewers per mood (Krippendorff's alpha, nominal, label present or absent): hopeful 0.72, dark 0.88, suspenseful 0.75, adventurous 0.72, romantic 0.83, reflective 0.65, mysterious 0.70, humorous 0.72 (range 0.65 to 0.88).

Scope: the held-out samples total 40 books (20 `holdout_desc`, 20 `holdout_subj`). Intervals on samples this small are wide, so these figures describe agreement on these books only. They do not establish the tagger's accuracy across the 5,000-book catalogue or for other readers. The `original` sample informed v2 development, so its v2 figures are optimistic.

### Recommendation methods against human ratings

Completed recommendation sheets: 2 (R01, R02). Each reviewer rated all 96 blinded rows (24 per method) independently; method keys were joined only after rating. Results are shown for each reviewer first.

Sheet versions: human reviewers rated the v2 sheets, ranked from `books_sample_5000_with_moods_v2.csv` (mood tagger v2, the catalogue the app uses). The earlier AI-judge ratings (claude-opus-5-5, one machine rater) were made on the v1 sheets, ranked from `books_sample_5000_with_moods.csv` (mood tagger v1) and archived in `results/experiments/archive_v1_packet/`. The two sheets share 38 of 51 distinct profile-book pairs; most differences are in the `mood` and `guided` rows. AI-judge method means therefore describe a different set of books from the human method means and must not be compared with them directly. Human-vs-AI comparisons below use only the 76 of 96 v2 rows whose profile and book also appear in the v1 sheets.

#### By reviewer

| Reviewer | genre mean (95% CI) | tfidf mean (95% CI) | mood mean (95% CI) | guided mean (95% CI) | Rating distribution | Spearman vs AI judge (n) |
|---|---|---|---|---|---|---|
| R01 | 4.88 (4.71-5.00) | 4.88 (4.71-5.00) | 4.92 (4.79-5.00) | 4.92 (4.79-5.00) | 10 x 4, 86 x 5 | -0.01 (76) |
| R02 | 4.38 (4.08-4.62) | 4.33 (4.08-4.58) | 4.42 (4.17-4.67) | 4.50 (4.25-4.71) | 8 x 3, 41 x 4, 47 x 5 | 0.46 (76) |

Reviewer R01 gave the top score to 86 of 96 rows. This ceiling effect means the 1-5 sheet cannot separate the methods for this reviewer; a pairwise-preference pilot is kept separately in `results/experiments/pairwise_pilot/`.

#### Combined across reviewers

Item means are averaged over reviewers first, so each row weighs the same.

| Method | Mean relevance (1-5) | 95% CI | Usable description | No usable description |
|---|---|---|---|---|
| genre | 4.62 | 4.46-4.77 | 4.71 | 4.54 |
| tfidf | 4.60 | 4.44-4.75 | 4.62 | 4.58 |
| mood | 4.67 | 4.52-4.79 | 4.71 | 4.62 |
| guided | 4.71 | 4.56-4.81 | 4.71 | 4.71 |

Inter-rater agreement: Krippendorff's alpha (interval) = -0.08; exact agreement 51%; within one point 94%. Alpha near or below zero means the reviewers agreed on which rows fit better no more than chance would predict; the high within-one-point figure mainly reflects that both used only the top of the scale.
Agreement on the mood-accuracy column (yes / no / uncertain, rows with a usable description): Krippendorff's alpha (nominal) = -0.46.
Combined human vs AI judge: Spearman rho = 0.36 over 76 matched rows; mean human minus AI = 0.86.

Where the 95% intervals overlap, this sample does not show that one method is better. The sample is the top 3 per profile and description group, so it does not measure the whole catalogue.

