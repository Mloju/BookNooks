# 📚 BookNooks

A cute, cozy digital library that recommends books based on two things:
**what genre you like** and **how you want to feel**.

New here? Read **[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)**. It explains the workflow,
system design, and how every file connects.

## Screenshots

**1. Tell it what you like and how you want to feel**

![BookNooks home screen: genre and feeling choices, with the librarian's settings in the sidebar](docs/images/app-home.png)

**2. Get five books from the 5,000-book catalog**

![BookNooks results: five romance recommendations with covers, subjects, mood tags and Open Library links](docs/images/app-results.png)

*Shown: Romance Reader profile, Romance + Romantic, TF-IDF ranking.*

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt

streamlit run app.py                    # the cozy web app
python3 -m src.recommendation.terminal  # the same recommender in the terminal
python3 -m pytest                       # run the automatic tests
```

## Folder layout

```
BookNooks/
├── app.py                  # Streamlit web app
├── requirements.txt
├── src/
│   ├── data/               # Open Library collection (API + monthly dump)
│   ├── features/           # mood tagger and catalog builder
│   ├── recommendation/     # preferences, ranking engine, covers, terminal app
│   ├── evaluation/         # data quality, human/AI review summaries, report checks
│   └── inference/          # HTML catalog viewer
├── data/
│   ├── raw/                # Open Library API snapshots (multi-GB dumps are git-ignored)
│   └── processed/          # 5,000-book catalogs (v1 and v2 mood tags)
├── results/
│   ├── metrics/            # coverage, data quality, untagged-book analysis
│   ├── experiments/        # human reviews (R01, R02), AI judge, pairwise pilot, report sections
│   └── figures/            # generated HTML table
├── docs/                   # how-it-works guide, report checklist, screenshots
├── research_log/           # dated log of decisions and results
└── tests/                  # pytest suite
```

## Where things live

| Path | What it does |
|---|---|
| `app.py` | The web app: asks for genre and feeling, shows five books |
| `src/recommendation/preferences.py` | Turns clicks/words into search terms |
| `src/recommendation/engine.py` | Scores and ranks all books |
| `src/recommendation/covers.py` | Finds cover images (Open Library, then Google Books) |
| `src/features/mood_tagger.py` | Guesses feelings from subjects and descriptions |
| `src/data/` | Collects books from Open Library |
| `src/evaluation/` | Measures data quality and recommendation quality |
| `src/config.py` | All file paths in one place |
| `data/processed/books_sample_5000_with_moods_v2.csv` | The 5,000-book catalog the app searches (rebuild with `python3 -m src.features.build_mood_catalog`) |

## Building the catalog

The 100-book API collector is retained for small experiments. To create a fresh 5,000-book catalog quickly, download the monthly Open Library works dump and run the streaming importer:

```bash
mkdir -p data/raw
curl -L --fail -o data/raw/ol_dump_works_latest.txt.gz https://openlibrary.org/data/ol_dump_works_latest.txt.gz
python3 -m src.data.openlibrary_dump
```

The importer reads works in source order and stops once it has 5,000 records with a title and a unique Open Library work ID. It does no category classification, random sampling, or authors-dump scan. It retains subject genres, author IDs, source URLs, and rights notes; author names are blank because resolving them would require a separate pass over the very large authors dump. The default output is `data/processed/books_sample_5000_fast_with_moods.csv`, with a JSON report beside it. Existing files are never replaced unless `--overwrite` is passed. Set a different target or path with `--target` and `--output`.

The active recommender catalog is `data/processed/books_sample_5000_with_moods_v2.csv`: the same 5,000 books (5,000 unique work IDs) as `books_sample_5000_with_moods.csv`, re-tagged by the v2 mood tagger. `results/metrics/data_quality.json` records the latest quality counts. The raw monthly dump is ignored by Git because it is multi-gigabyte.

Open Library recommends its monthly dumps for bulk imports; its public API is intended for low-volume use. The dump and API collection guidance is documented at [Open Library bulk data](https://openlibrary.org/data) and [data dumps](https://openlibrary.org/developers/dumps). The 100-book API collector remains available for a small fresh sample. The HTML viewer reads the newest `books_sample_*.csv` in `data/processed/` and writes `results/figures/books_table.html`.

## Terminal recommender

Run `python3 -m src.recommendation.terminal` from the repository root. It asks you to choose one of four reader profiles or custom preferences, then accepts optional genre, mood, and keyword input. It recommends five books from the same v2 catalog as the web app (`data/processed/books_sample_5000_with_moods_v2.csv`, set in `src/config.py`) and prints the Open Library source for each result. The initial ranking is the genre-only baseline. `--strategy tfidf` and `--strategy mood` are experimental alternatives; no improvement is claimed until they are compared with reader judgments.

## Web app details

`streamlit run app.py` asks two questions (genre and feeling) plus optional keywords such as an author. It searches the full catalog by default. The sidebar has a reader-profile preset, the ranking method (`guided`, `genre`, `tfidf`, `mood`), and a filter for the 42 works tagged "Translations into English". Books that really match a requested genre always come before books that are only textually similar. Covers come from Open Library first; set `GOOGLE_BOOKS_API_KEY` to enable a Google Books fallback. The app does not use a generative AI chatbot.

The expanded catalog target is 5,000 records. Recompute saved-record and data-quality counts with `python3 -m src.evaluation.data_quality`. Use the 100-record API collector only for small pilot runs; do not use it to bulk harvest individual records.

## Mood label review and experiment protocol

Mood tags are heuristic labels. They are checked against blinded human annotations collected per reviewer (see "Collecting the independent human reviews" below). Reviewers assign zero or more of `hopeful`, `dark`, `suspenseful`, `adventurous`, `romantic`, `reflective`, `mysterious` and `humorous`, separated by semicolons, or `none`.

Prepare the paired human-rating packet with `python3 -m src.evaluation.prepare_human_comparison`. It covers all four fixed profiles and all four ranking methods (`genre`, `tfidf`, `mood`, and `guided`), with separate samples for usable descriptions (at least 50 words) and records without them. The generated rating sheet is blank by design; the method key should remain hidden from raters until they finish. See `results/experiments/README.md` for rating instructions, subject-label normalization details, and limitations. Do not claim relevance improvement until independent human judgments are collected and analyzed.

### Collecting the independent human reviews

Each reviewer gets their own blinded files, so responses are never merged or overwritten:

```bash
python3 -m src.evaluation.reviewer_packets --code R01 --role "classmate, not on the team"
python3 -m src.evaluation.reviewer_packets --code R02 --role "..." --independent yes
# send each reviewer results/experiments/human_reviews/{recommendations,moods}/<CODE>.csv
# and results/experiments/human_reviews/REVIEWER_INSTRUCTIONS.md, then copy their returned files back
python3 -m src.evaluation.human_review_summary
```

Results are written per reviewer first; combined figures and agreement appear only once two or more reviewers have finished. The summary compares the four ranking methods and both mood-tagger versions against every reviewer, reports inter-rater agreement, human-vs-AI-judge agreement, and mood coverage, and writes paste-ready text to `results/experiments/report_evaluation_section.md`. Because the 1-5 ratings showed a ceiling effect, a separate pairwise-preference pilot (`python3 -m src.evaluation.pairwise_pilot`) is described in `results/experiments/README.md`; its results are never merged with the 1-5 ratings. Its report also states, from the method key alone, what the pilot design can show at best (per-pair judgments and the smallest reachable sign-test p). `python3 -m src.evaluation.untagged_analysis` describes the books mood tagger v2 leaves untagged, excluding the mood-evaluation books and without changing any rule. Before submitting a report, follow `docs/REPORT_CHECKLIST.md` and run `python3 -m src.evaluation.check_report <report file>`. Record the catalog version, settings, completed ratings, and interpretation in `research_log/research_log.md` and `results/experiments/`.

## Data notes

Raw API responses are retained separately from processed records. Confirm applicable source terms and excerpt permissions before redistributing descriptions or other collected text. Do not commit credentials or local environment files.
