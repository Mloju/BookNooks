# BookNooks review: instructions for reviewers

Thank you for helping. You have two spreadsheet files with your reviewer code in the name
(for example `R01.csv` in `recommendations/` and `R01.csv` in `moods/`). Open them in Excel,
Numbers or Google Sheets, fill in the answer columns only, and save them as CSV with the same names.

Work on your own. Please don't discuss rows with other reviewers until everyone has finished,
and don't open any file with `key` in its name.

## 1. Recommendations (`recommendations/<CODE>.csv`, 96 rows)

Each row shows a reader profile (for example "Journeys, action, and high stakes") and one book.

- `relevance_rating_1_5` (required): how well does this book fit the profile?
  1 = not a fit, 2 = weak fit, 3 = partial fit, 4 = good fit, 5 = excellent fit.
  Judge only from the title, author, description and subjects shown. A missing description
  is missing evidence, not a reason to give a low score.
- `mood_labels_accurate`: are the `mood_tags` shown supported by the description?
  `yes`, `no` or `uncertain`. Leave it blank when the row has no usable description.
- `reviewer_notes` (optional): anything that explains a hard call.

The same book can appear more than once. Rate each row on its own.

## 2. Moods (`moods/<CODE>.csv`, 65 rows)

Each row shows either a description, or (when `evidence_shown` is `subjects only`) the title,
author and library subject headings.

- `human_mood_tags` (required): which moods would a reader expect from this book? Choose zero or
  more of `hopeful`, `dark`, `suspenseful`, `adventurous`, `romantic`, `reflective`,
  `mysterious`, `humorous`, separated by semicolons (for example `dark; mysterious`).
  Pick only the moods the text actually supports, usually one to three.
- If the text gives you no basis for any mood, write `none`. Please don't leave the cell blank,
  because a blank cell means "not reviewed yet".
- `reviewer_notes` (optional).

When you finish, send both files back to the person who sent them. Please don't edit any other columns.
