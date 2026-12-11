## Why 1,518 books have no mood tag (diagnostic, no rules changed)

_Generated on 2026-12-11 by `python3 -m src.evaluation.untagged_analysis`._

Mood tagger v2 leaves 1,518 of 5,000 books untagged. The 65 books in the human mood-review sample were removed first (15 of them were untagged), leaving 1,503 untagged and 3,432 tagged books. The tagging rules were not changed; this section only describes the evidence available for these books.

| Evidence | Untagged | Tagged |
|---|---|---|
| No description | 1,262 (84%) | 2,370 (69%) |
| Description under 50 words | 182 (12%) | 435 (13%) |
| Description of 50+ words | 59 (4%) | 627 (18%) |
| No specific subject (broad catalogue labels only) | 214 (14%) | 13 (0%) |
| 1-2 specific subjects | 537 (36%) | 853 (25%) |
| 3+ specific subjects | 752 (50%) | 2,566 (75%) |

"Specific" subjects are those other than broad catalogue labels such as "Fiction", "Fantasy", "Science fiction", "Children and young adult" or "Nonfiction, arts and sciences" (full list in `results/metrics/untagged_analysis.json`). These labels name a genre or shelf, not a feeling, and the tagger deliberately has no rules for them. 205 untagged books have only broad labels and no description, so there is no mood evidence to read; tagging them would mean guessing a mood from the genre alone.

Most common specific subjects among untagged books: fairy tales (37), comics & graphic novels, science fiction (36), comic books, strips (36), folklore (34), picture books (30), exhibitions (29), mythology (26), magic (25), congresses (25), art (22), animals (22), religion (21).

Only 59 untagged books have a description of 50+ words; these are where missing description keywords could be the cause.

Interpretation: the remaining gap is mainly missing evidence in the source metadata, not a few missing keywords. Raising coverage would require either a genre-to-mood default (a design choice that should be evaluated as a separate tagger version on a fresh held-out sample) or more metadata such as descriptions. The app shows no mood for these books rather than a guessed one.
