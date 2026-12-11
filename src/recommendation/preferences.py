"""Turn what a reader says ("I want something cozy and romantic") into search terms.

This is the "translator" between people and the ranking engine:

    reader's words  ──►  understand_genres() / understand_feelings()  ──►  engine.recommend()

It has no Streamlit code, so the web app, the terminal app, and the tests all reuse it.
"""

from __future__ import annotations

import re

from src.recommendation.engine import READER_PROFILES, recommend

# Genres the app offers as buttons. They are matched against Open Library "subjects".
GENRE_CHOICES = (
    "Fantasy", "Mystery", "Romance", "Science fiction", "Adventure", "Horror",
    "Historical fiction", "Thriller", "Poetry", "Biography", "Children", "Young adult",
)

# Extra genre words we recognise when a reader types freely ("I like crime and myths").
GENRE_TERMS = (
    "fantasy", "adventure", "magic", "mystery", "romance", "horror",
    "science fiction", "mythology", "fairy tales", "epic", "dark fantasy",
    "historical fiction", "biography", "memoir", "nonfiction", "science",
    "philosophy", "poetry", "drama", "children", "young adult", "western",
    "crime", "detective", "thriller", "survival", "history",
)

# The feeling buttons. Left: what the reader sees. Right: the mood tag stored on each book
# (those tags are created by src/features/mood_tagger.py).
FEELINGS = {
    "🌱 Hopeful & uplifting": "hopeful",
    "💕 Romantic": "romantic",
    "🧭 Adventurous": "adventurous",
    "🔍 Curious & mysterious": "mysterious",
    "😰 On the edge of my seat": "suspenseful",
    "🌧️ Quiet & reflective": "reflective",
    "🌙 Dark & moody": "dark",
    "😄 Make me laugh": "humorous",
}
MOOD_TAGS = tuple(FEELINGS.values())

# Everyday words a reader might type, mapped to the closest mood tag.
MOOD_ALIASES = {
    "sad": "reflective", "sadness": "reflective", "grief": "reflective",
    "quiet": "reflective", "calm": "reflective", "peaceful": "reflective", "cozy": "hopeful",
    "love": "romantic", "romance": "romantic",
    "happy": "hopeful", "hope": "hopeful", "uplifting": "hopeful",
    "scared": "suspenseful", "anxious": "suspenseful", "tense": "suspenseful", "thrilling": "suspenseful",
    "curious": "mysterious", "funny": "humorous", "laugh": "humorous",
    "spooky": "dark", "gloomy": "dark",
}


def phrases_in(text: str, phrases: tuple[str, ...]) -> list[str]:
    """Return the phrases that appear as whole words in text. ("romance" yes, "necromancer" no.)"""
    lowered = (text or "").casefold()
    return [phrase for phrase in phrases
            if re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", lowered)]


def understand_genres(picked: list[str], typed: str = "") -> str:
    """Combine genre buttons + typed text into one search string, e.g. "fantasy mystery"."""
    words = [genre.casefold() for genre in picked]
    recognised = phrases_in(typed, GENRE_TERMS)
    # If we recognise genre words, use only those ("I really like crime" -> "crime"),
    # because filler words like "really" would otherwise count as genres.
    words.extend(recognised or ([typed.strip()] if typed.strip() else []))
    return " ".join(dict.fromkeys(words))  # dict.fromkeys removes duplicates, keeps order


def understand_feelings(picked: list[str], typed: str = "") -> str:
    """Combine feeling buttons + typed text into mood tags, e.g. "romantic hopeful"."""
    moods = [FEELINGS[label] for label in picked if label in FEELINGS]
    lowered = (typed or "").casefold()
    moods.extend(phrases_in(lowered, MOOD_TAGS))
    moods.extend(MOOD_ALIASES[word] for word in re.findall(r"[a-z]+", lowered) if word in MOOD_ALIASES)
    return " ".join(dict.fromkeys(moods))


def find_books(
    books: list[dict],
    genres: str,
    moods: str,
    extra: str = "",
    strategy: str = "guided",
    profile: str = "",
    limit: int = 5,
) -> list[dict]:
    """Ask the engine for the best books, applying the "real genre match first" rule.

    profile: optional key from READER_PROFILES (e.g. "mystery solver") whose genres
    and moods are added to the reader's own answers.
    """
    preset = READER_PROFILES.get(profile, {})
    genres = " ".join(part for part in (preset.get("genres", ""), genres) if part)
    moods = " ".join(part for part in (preset.get("moods", ""), moods) if part)

    ranked = recommend(books, genres=genres, moods=moods, query=extra,
                       strategy=strategy, limit=len(books))
    # Rule: a book whose subjects really match a requested genre always beats a book
    # that only *sounds* similar. So if any genre matches exist, keep only those.
    if genres:
        matched = [book for book in ranked if book.get("genre_match", 0) > 0]
        ranked = matched or ranked
    return ranked[:limit]
