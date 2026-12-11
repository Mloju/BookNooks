# How BookNooks Works — a beginner's guide

BookNooks is a cozy digital library. A reader answers two questions:

1. **What do you like to read?** (genre)
2. **How do you want to feel?** (feeling / mood)

…and BookNooks recommends five books from a catalog of 5,000.

This guide explains the **workflow** (the steps data goes through), the **system design**
(which file is responsible for what), and **how the files connect**.

---

## 1. The big picture

Think of BookNooks like a real library with four jobs:

| Library job | What it means in code | File(s) |
|---|---|---|
| 📦 **Acquire books** | Download book info from Open Library | `src/data/` |
| 🏷️ **Label the books** | Give each book feeling tags ("dark", "romantic") | `src/features/mood_tagger.py` |
| 🧠 **The librarian** | Understand the reader and pick the best books | `src/recommendation/` |
| 🛋️ **The reading room** | The web page the reader uses | `app.py` |

Jobs 1–2 run **once, ahead of time** (they produce a CSV file).
Jobs 3–4 run **every time a reader asks** for a recommendation.

```
   AHEAD OF TIME (offline)                          EVERY REQUEST (online)
 ┌──────────────────────────┐                 ┌──────────────────────────────────────┐
 │ Open Library (internet)  │                 │  app.py  (what the reader sees)       │
 │        │                 │                 │     │ genre + feeling clicks          │
 │        ▼                 │                 │     ▼                                 │
 │ src/data/  download      │                 │  preferences.py  "translate" words    │
 │        │                 │                 │     │ "fantasy", "romantic"           │
 │        ▼                 │                 │     ▼                                 │
 │ mood_tagger.py  label    │   writes CSV    │  engine.py  score & rank 5,000 books  │
 │        │                 │ ──────────────► │     │ top 5                           │
 │        ▼                 │  data/processed │     ▼                                 │
 │ books_sample_5000_       │                 │  covers.py  fetch cover images        │
 │   with_moods.csv         │                 │     │                                 │
 └──────────────────────────┘                 │     ▼  book cards on screen           │
                                              └──────────────────────────────────────┘
```

The **CSV file is the handoff point** between the two halves. The app never talks to
Open Library to *find* books — it only reads the CSV. (It does go online for cover images.)

---

## 2. The workflow, step by step

### Step 1 — Collect books (`src/data/`)

There are two ways to get books from [Open Library](https://openlibrary.org):

- **The API** (`openlibrary.py`, `collect_books.py`): asks the website for books one request
  at a time. Good for ~100 books. Open Library asks people not to use it for bulk downloads.
- **The data dump** (`openlibrary_dump.py`): a giant monthly file of *every* book. The script
  streams through it and keeps the first 5,000 valid books. This is how the current catalog was made.

Raw downloads go to `data/raw/` (never edited). Cleaned results go to `data/processed/`.

> **Why keep raw and processed separate?** If you find a bug in your cleaning code, you can
> re-run it on the raw data without downloading everything again.

### Step 2 — Add feelings (`src/features/mood_tagger.py`)

Books don't come with feelings, so we guess them with readable rules from two clues:

1. **Subjects** (almost every book has them): a "Horror" or "Ghost stories" subject → `dark`.
2. **Description words** (only ~27% of books have a description): "hilarious" → `humorous`.

```python
SUBJECT_RULES     = {"dark": ("horror", "ghost stories", "vampires", ...), ...}
DESCRIPTION_RULES = {"humorous": ("funny", "hilarious", "witty", ...), ...}
```

Each mood earns points (2 per matching subject, 1 per matching description word), and the
book keeps its top 3 moods. Try `mood_scores(description, genres)` to see *why* a book got its tags.

This is a **heuristic**: a rule of thumb, not a proven fact. A book about a war that mentions
"death" can get `reflective` even if it's mostly an action story.

`python3 -m src.features.build_mood_catalog` re-tags all 5,000 books and writes
`books_sample_5000_with_moods_v2.csv`, which is the file the app reads.

### Step 3 — Understand the reader (`src/recommendation/preferences.py`)

The reader clicks buttons and maybe types something like *"something spooky"*.
`preferences.py` turns that into words the engine understands:

| Reader input | Becomes |
|---|---|
| 🌙 Dark & moody button | `dark` |
| typed "spooky" | `dark` (via `MOOD_ALIASES`) |
| Fantasy button + typed "I really like crime" | `fantasy crime` (filler words dropped) |

### Step 4 — Score and rank (`src/recommendation/engine.py`)

The engine gives **every one of the 5,000 books** a score from 0 to 1, then sorts.
It uses three signals:

- **genre** — what fraction of your genre words appear in the book's subjects?
  You asked for `fantasy romance`; the book's subjects say "Fantasy; Dragons" → 1 of 2 → **0.5**
- **mood** — same idea, using the book's mood tags.
- **tfidf** — how similar is the book's text to everything you typed? (see glossary)

The default "guided" strategy mixes them:

```
score = 0.5 × genre  +  0.3 × tfidf  +  0.2 × mood
```

Genre has the biggest weight on purpose: a book that is *actually shelved* as fantasy should
beat a book that just *mentions* a dragon. `find_books()` in `preferences.py` enforces this:
if any book really matches your genre, books without a genre match are removed.

### Step 5 — Show the results (`app.py` + `covers.py`)

`app.py` uses **Streamlit**, a library that turns a Python script into a web page.
`covers.py` looks up each book's cover on Open Library (then Google Books, if you set an API key).

---

## 3. Follow one request through the code

A reader clicks **Fantasy** and **💕 Romantic**, then **✨ Find my next read**.

1. `app.py → main()` reads the clicks: `picked_genres = ["Fantasy"]`, `picked_feelings = ["💕 Romantic"]`
2. `preferences.understand_genres(["Fantasy"])` → `"fantasy"`
3. `preferences.understand_feelings(["💕 Romantic"])` → `"romantic"`
4. `app.get_recommendations(...)` → `preferences.find_books(books, "fantasy", "romantic")`
5. `find_books` → `engine.recommend(books, genres="fantasy", moods="romantic", strategy="guided")`
6. `recommend` scores all 5,000 books, sorts them, and returns them with `genre_match`, `mood_match` added
7. `find_books` keeps only real fantasy matches and returns the top 5
8. `app.show_book(book)` draws each card, calling `covers.cover_url(...)` for the picture

Try it yourself without the web page:

```bash
python3 -c "
from src.catalog import load_catalog
from src.recommendation.preferences import find_books
for b in find_books(load_catalog(), 'fantasy', 'romantic'):
    print(b['title'], '|', b['mood_tags'], '|', b['recommendation_score'])
"
```

---

## 4. Folder map

```
BookNooks/
├── app.py                      ← START HERE: the web app (streamlit run app.py)
├── .streamlit/config.toml      ← cozy colours and fonts
├── requirements.txt            ← libraries to install
├── src/
│   ├── config.py               ← every file path, in one place
│   ├── catalog.py              ← load_catalog(): CSV → list of book dictionaries
│   ├── data/                   ← Step 1: collect books from Open Library
│   ├── features/
│   │   ├── mood_tagger.py      ← Step 2: guess feelings from subjects + descriptions
│   │   └── build_mood_catalog.py ← re-tag all books → the v2 catalog CSV
│   ├── recommendation/
│   │   ├── preferences.py      ← Step 3: reader's words → search terms
│   │   ├── engine.py           ← Step 4: score & rank books
│   │   ├── covers.py           ← Step 5: find cover images (external APIs)
│   │   └── terminal.py         ← a no-browser version of the app
│   ├── evaluation/             ← scripts that measure data quality and recommendation quality
│   └── inference/view_books.py ← builds an HTML table to browse a CSV
├── tests/                      ← automatic checks: python3 -m pytest
├── data/raw/                   ← untouched downloads
├── data/processed/             ← cleaned CSVs (the app reads books_sample_5000_with_moods_v2.csv)
├── results/                    ← outputs: metrics, figures, experiment sheets
└── research_log/               ← diary of decisions
```

**How files connect (who imports whom):**

```
app.py ──► src/catalog.py ──► src/config.py
   │
   ├──► src/recommendation/preferences.py ──► src/recommendation/engine.py
   └──► src/recommendation/covers.py ──► (internet: Open Library, Google Books)
```

An arrow means "uses". Notice `engine.py` uses nothing from the project — it only does math.
That's good design: the most important logic is the easiest to test on its own.

---

## 5. System design ideas used here

- **Separation of concerns** — each file has one job. `app.py` draws the screen but doesn't
  know how scoring works; `engine.py` scores but doesn't know there's a web page.
- **Offline vs online work** — slow things (downloading 5,000 books, tagging moods) happen once
  ahead of time. Fast things (ranking) happen per request.
- **Single source of truth** — paths live only in `config.py`; feelings live only in `FEELINGS`.
- **Caching** — `@st.cache_data` / `@st.cache_resource` make Streamlit remember results, so the
  catalog is loaded once and cover lookups aren't repeated.
- **Tests** — `tests/` checks behaviour automatically. Change something, run `python3 -m pytest`.

---

## 6. Glossary

- **API** — a website's "door for programs": you send a URL, it sends back data (usually JSON).
- **CSV** — a spreadsheet saved as plain text, one row per line, commas between columns.
- **Dictionary** — Python's `{"key": value}`. Each book is one dictionary.
- **Heuristic** — a rule of thumb that's usually right but not guaranteed.
- **TF-IDF** — a way to compare texts. Words that are rare across all books ("dragon") count
  more than common ones ("the", "book"). Two texts sharing rare words are "similar".
- **Streamlit rerun** — whenever the reader clicks anything, Streamlit runs `app.py` again from
  top to bottom and redraws the page.

---

## 7. Practice exercises

1. **Add a feeling.** In `preferences.py`, add `"☕ Cozy": "hopeful"` to `FEELINGS`. Restart the app.
2. **Add a genre button.** Add `"Mythology"` to `GENRE_CHOICES`.
3. **Change the recipe.** In `engine.py`, change the guided weights to `0.4 / 0.3 / 0.3`.
   Do the results for *Fantasy + Romantic* change? (Use the command in section 3.)
4. **Write a test.** In `tests/test_preferences.py`, add a test that typing "funny" gives `humorous`.
5. **Read a book's raw data.** Open any file in `data/raw/work_details_*/` and find its `subjects`.

---

## 8. Known limitations (good next steps)

- **Some books still have no feeling tags.** The v2 tagger gives a mood to 3,482 of 5,000
  books (up from 806 in v1); the remaining 1,518 are `undetermined`. `hopeful` (164) and
  `humorous` (129) are still rare, and `mysterious` is used a little too often.
- **Genres are messy.** Open Library subjects are free text (9,600+ different strings), so
  "Fiction, romance, general" and "Romance" are matched only by shared words.
- **Mood tags are unvalidated** until real people check a sample of them
  (see `src/evaluation/reviewer_packets.py` and `src/evaluation/human_review_summary.py`).
  2,380 of the v2-tagged books have no description, so their tags come from subjects alone.
