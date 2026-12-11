## Workflow evidence (end-to-end run, failure case, user-facing errors)

_Generated on 2026-12-11 by `python3 -m src.evaluation.workflow_evidence`, using the app's own functions on `books_sample_5000_with_moods_v2.csv`._

### 1. A normal request through the app path

Input: genre button "Mystery", feeling typed "suspenseful", method `guided`. The app understood genres = "mystery" and moods = "suspenseful".

| # | Title | Matched genres | Moods shown | Description words |
|---|---|---|---|---|
| 1 | In the dark | Mystery & Thrillers -- Mystery, Mystery & Thrillers -- Thrillers, Fiction, mystery & detective, general, Mystery and crime | suspenseful; mysterious | 0 |
| 2 | The Janes | Fiction, mystery & detective, women sleuths, Fiction, mystery & detective, police procedural, Mystery and crime | mysterious; suspenseful | 0 |
| 3 | Retribution | Fiction, mystery & detective, general, Mystery and crime | mysterious; suspenseful | 0 |
| 4 | Bad Blood | Fiction, mystery & detective, general, Mystery and crime | mysterious; suspenseful | 0 |
| 5 | Do You Know Me Now? | Fiction, mystery & detective, general, Mystery and crime | mysterious; suspenseful | 0 |

### 2. Failure case: a request the catalogue cannot serve

Input: genre typed "cookbook", feeling typed "cozy", method `guided`. The app understood genres = "cookbook" and moods = "hopeful".

| # | Title | Matched genres | Moods shown | Description words |
|---|---|---|---|---|
| 1 | Yuletide Treasure | none | romantic; hopeful | 113 |
| 2 | Xiao e yu, zui pa shui | none | hopeful | 16 |
| 3 | Worst enemies, best friends | none | hopeful; mysterious | 76 |
| 4 | Works (Lazy Tour of Apprentices / Tale of Two Cities) | none | dark; hopeful | 11 |
| 5 | Works (Dombey and Son [1/?] / Tale of Two Cities) | none | dark; hopeful | 11 |

5 of 5 results have no genre match. The app's only warning fires when it returns no books at all, so here it shows these under "Picked from the shelves for you" with no sign that nothing matched; with all genre scores at zero, the order comes from the mood score and then reverse alphabetical title. A reader cannot tell a weak fallback from a real match.

### 3. Errors a reader would experience

- Poor recommendations: 8 of 96 rated rows got 3 or lower from at least one reviewer (genre 3, guided 1, mood 2, tfidf 2); 0 got 2 or lower. Both reviewers rated near the top of the scale, so this undercounts weak fits.
- Books shown with no mood: 1,518 of 5,000.
- Mood tags no reviewer agreed with (`holdout_desc`, 20 books): 10 of 34 tags shown, on 8 books; the tagger missed 19 of 41 moods both reviewers chose.
- Mood tags no reviewer agreed with (`holdout_subj`, 20 books): 0 of 13 tags shown, on 0 books; the tagger missed 13 of 24 moods both reviewers chose.

### 4. Do the app and terminal give the same answers?

For the 4 reader profiles x 4 methods, the app path (`find_books`) and the terminal path (`recommend`) returned identical top-5 lists in 16 of 16 cases. Their default methods differ: app guided, labelled "Guided blend (recommended)" in the sidebar, terminal genre (--strategy default). A reader using the defaults therefore gets different lists from the two interfaces. The "recommended" label is not supported by the human ratings, which do not separate the four methods.
