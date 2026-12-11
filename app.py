"""BookNooks — a cozy little library that recommends books by genre and feeling.

Run it from the project folder with:
    streamlit run app.py

This file is ONLY the screen (what the reader sees and clicks). The thinking happens elsewhere:
    src/catalog.py                     loads the 5,000 books
    src/recommendation/preferences.py  turns clicks/words into search terms
    src/recommendation/engine.py       scores and ranks the books
    src/recommendation/covers.py       fetches cover images

How Streamlit works: every time the reader clicks anything, Streamlit re-runs this whole
file from top to bottom. So we just read the current choices and redraw the page.
"""

import os

import streamlit as st

from src.catalog import load_catalog
from src.config import CATALOG_PATH, PLACEHOLDER_COVER_PATH
from src.recommendation.covers import cover_url
from src.recommendation.engine import READER_PROFILES
from src.recommendation.preferences import (
    FEELINGS, GENRE_CHOICES, find_books, understand_feelings, understand_genres,
)

RANKING_METHODS = {
    "Guided blend (recommended)": "guided",
    "Genre only": "genre",
    "Genre + text similarity (TF-IDF)": "tfidf",
    "Genre + mood": "mood",
}
TRANSLATION_SUBJECT = "translations into english"


# ---------------------------------------------------------------------------
# Cached helpers: Streamlit remembers their results so re-runs stay fast.
# ---------------------------------------------------------------------------
@st.cache_resource
def get_books(translations_only: bool) -> list[dict]:
    books = load_catalog(CATALOG_PATH)
    if translations_only:
        books = [b for b in books if TRANSLATION_SUBJECT in (b.get("genres") or "").casefold()]
    return books


@st.cache_data(show_spinner="Browsing the shelves…")
def get_recommendations(genres: str, moods: str, extra: str, strategy: str,
                        profile: str, translations_only: bool) -> list[dict]:
    return find_books(get_books(translations_only), genres, moods, extra, strategy, profile)


@st.cache_data(ttl=7 * 24 * 60 * 60, max_entries=2000, show_spinner=False)
def get_cover(book_id: str, title: str, author: str) -> str:
    return cover_url(book_id, title, author, os.getenv("GOOGLE_BOOKS_API_KEY", ""))


# ---------------------------------------------------------------------------
# Drawing pieces of the page
# ---------------------------------------------------------------------------
def show_sidebar() -> tuple[str, str, bool]:
    """Advanced settings, tucked away for curious readers (and for experiments)."""
    with st.sidebar:
        st.header("🕯️ Librarian's settings")
        profile_label = st.selectbox(
            "Reader profile (optional)",
            ["None", *[name.title() for name in READER_PROFILES]],
            help="Adds a preset bundle of genres and moods to your choices.",
        )
        method_label = st.selectbox("Ranking method", list(RANKING_METHODS))
        translations_only = st.checkbox(
            "Only books tagged as English translations",
            help="Few books carry this tag, so results may be thin.",
        )
        st.caption("Feelings come from keyword rules on book descriptions, "
                   "so they are a gentle hint, not a guarantee.")
    profile = "" if profile_label == "None" else profile_label.casefold()
    return profile, RANKING_METHODS[method_label], translations_only


def show_book(book: dict) -> None:
    with st.container(border=True):
        left, right = st.columns([1, 3])
        image = get_cover(book.get("book_id", ""), book.get("title", ""), book.get("author", ""))
        left.image(image or str(PLACEHOLDER_COVER_PATH), width=120)

        year = f" · {book['publication_year']}" if book.get("publication_year") else ""
        right.markdown(f"### {book.get('title') or 'Untitled'}")
        right.caption(f"{book.get('author') or 'Author not listed'}{year}")

        genres = book.get("matched_genres") or []
        if genres:
            right.markdown("**Shelved under:** " + ", ".join(genres[:4]))
        moods = [m.strip() for m in (book.get("mood_tags") or "").split(";")
                 if m.strip() and m.strip() not in {"unknown", "undetermined"}]
        if moods:
            right.markdown("**Feels:** " + ", ".join(moods))

        words = (book.get("description") or "").split()
        if words:
            right.write(" ".join(words[:45]) + (" …" if len(words) > 45 else ""))
        if book.get("source_url"):
            right.markdown(f"[Read more on Open Library ↗]({book['source_url']})")


def main() -> None:
    st.set_page_config(page_title="BookNooks", page_icon="📚", layout="centered")
    profile, strategy, translations_only = show_sidebar()

    st.title("📚 BookNooks")
    st.markdown("*Pull up a chair. Tell me what you like to read and how you want to feel, "
                "and I'll find something on the shelves for you.*")

    # --- Question 1: genre ---------------------------------------------------
    st.subheader("1 · What do you like to read?")
    picked_genres = st.pills("Genres", GENRE_CHOICES, selection_mode="multi",
                             label_visibility="collapsed")
    typed_genres = st.text_input("Something else?", placeholder="e.g. fairy tales, westerns, memoir")

    # --- Question 2: feeling -------------------------------------------------
    st.subheader("2 · How do you want to feel?")
    picked_feelings = st.pills("Feelings", list(FEELINGS), selection_mode="multi",
                               label_visibility="collapsed")
    typed_feeling = st.text_input("Or describe it", placeholder="e.g. a little sad, cozy, spooky")

    with st.expander("Anything else? (an author, a place, a theme)"):
        extra = st.text_input("Keywords", placeholder="e.g. Tolkien, dragons, Japan",
                              label_visibility="collapsed")

    genres = understand_genres(picked_genres, typed_genres)
    moods = understand_feelings(picked_feelings, typed_feeling)

    # Remember that the reader asked, so results stay visible while they tweak choices.
    if st.button("✨ Find my next read", type="primary", use_container_width=True):
        st.session_state.searched = True
    if not st.session_state.get("searched"):
        return
    if not (genres or moods or extra.strip() or profile):
        st.info("Pick at least one genre or feeling and I'll start looking. 🕯️")
        return

    picks = get_recommendations(genres, moods, extra.strip(), strategy, profile, translations_only)
    st.divider()
    if not picks:
        st.warning("I couldn't find anything for that. Try a broader genre or turn off the translation filter.")
        return
    looked_for = " · ".join(part for part in (genres, moods) if part) or extra
    st.subheader("Picked from the shelves for you")
    st.caption(f"Looking for: {looked_for}  —  searched {len(get_books(translations_only)):,} books")
    for book in picks:
        show_book(book)


if __name__ == "__main__":
    main()
