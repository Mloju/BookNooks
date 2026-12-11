"""One place for every file path and shared setting in BookNooks.

Why this file exists: before, each script worked out its own paths
(e.g. `Path(__file__).parents[2] / "data" / ...`). If the catalog moved,
you had to hunt through many files. Now every script imports from here.
"""

from pathlib import Path

# The project root folder (the one that contains `src/`, `data/`, `README.md`).
PROJECT_DIR = Path(__file__).resolve().parents[1]

# --- Data folders (see docs/HOW_IT_WORKS.md, "Step 1") -----------------------
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"              # untouched downloads from Open Library
PROCESSED_DIR = DATA_DIR / "processed"  # cleaned CSV files the app reads

# The book catalog the recommender searches (5,000 books, one row per book).
# v2 = moods re-tagged from descriptions AND subjects (built by src/features/build_mood_catalog.py).
# The v1 file stays unchanged because the evaluation packet was generated from it.
CATALOG_PATH = PROCESSED_DIR / "books_sample_5000_with_moods_v2.csv"
CATALOG_V1_PATH = PROCESSED_DIR / "books_sample_5000_with_moods.csv"

# --- Output folders -----------------------------------------------------------
RESULTS_DIR = PROJECT_DIR / "results"
EXPERIMENTS_DIR = RESULTS_DIR / "experiments"
METRICS_DIR = RESULTS_DIR / "metrics"
FIGURES_DIR = RESULTS_DIR / "figures"

# --- App assets ---------------------------------------------------------------
PLACEHOLDER_COVER_PATH = PROJECT_DIR / "src" / "recommendation" / "book_cover_placeholder.svg"

# A description needs at least this many words before we trust mood tags from it.
MIN_DESCRIPTION_WORDS = 50
