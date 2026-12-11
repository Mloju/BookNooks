## Pairwise-preference pilot (separate from the 1-5 rating results)

_Generated on 2026-12-11 by `python3 -m src.evaluation.pairwise_pilot summary`._

### Reviewer P01

19 comparisons (repeats excluded); preferred one list in 100%; consistency on side-swapped repeats: 1 of 2.

| Method | Judgments | Wins | Ties | Losses | Win share (ties = half) |
|---|---|---|---|---|---|
| genre | 9 | 3 | 0 | 6 | 0.333 |
| tfidf | 9 | 7 | 0 | 2 | 0.778 |
| mood | 11 | 4 | 0 | 7 | 0.364 |
| guided | 9 | 5 | 0 | 4 | 0.556 |

Not computed: needs at least 2 complete pilot reviewers.

Pilot only: at most 4 judgments per method pair per reviewer, so sign-test p-values are expected to be large. The pilot asks whether reviewers can express preferences (non-tie share, consistency), not which method is best.

### What this design can show (from the method key, not from answers)

19 comparisons per reviewer remain after dropping 5 profile-pair combinations where both methods return the same five books; in 8 of the remaining comparisons the two lists share 4 of 5 books. The methods therefore often produce identical or near-identical lists for these profiles.

| Method pair | Profiles compared | Books shared (of 5) | Smallest possible p, 1 reviewer | 2 reviewers |
|---|---|---|---|---|
| genre vs tfidf | 3 | 1, 4, 3 | 0.25 | 0.0312 |
| genre vs mood | 3 | 2, 1, 4 | 0.25 | 0.0312 |
| genre vs guided | 3 | 1, 4, 2 | 0.25 | 0.0312 |
| tfidf vs mood | 4 | 1, 4, 0, 4 | 0.125 | 0.0078 |
| tfidf vs guided | 2 | 1, 2 | 0.5 | 0.125 |
| mood vs guided | 4 | 4, 4, 3, 4 | 0.125 | 0.0078 |

The smallest possible p assumes every non-tie answer favours the same method (exact two-sided sign test). With one reviewer no pair can reach p < 0.05. With two reviewers, 5 of 6 pairs could reach p < 0.05, but only if every answer agrees; after correcting for 6 pairs (Bonferroni, p < 0.0083) tfidf vs mood, mood vs guided could. So even a fully completed pilot cannot establish an ordering of the four methods. It can show whether reviewers give consistent, non-tie preferences, which would justify a larger study with more profiles.
