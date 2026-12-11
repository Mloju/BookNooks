"""The heart of BookNooks: give every book a score, then return the highest-scoring ones.

Three signals, each a number from 0 (no match) to 1 (perfect match):
  genre  – how many requested genre words appear in the book's Open Library subjects
  mood   – how many requested feelings appear in the book's mood_tags
  tfidf  – how similar the book's text (title, author, genres, description) is to
           everything the reader typed. TF-IDF = "Term Frequency-Inverse Document
           Frequency": rare, specific words like "dragons" count more than common ones.

A "strategy" decides how the signals are mixed into one final score:
  genre   score = genre
  tfidf   score = 0.5*genre + 0.5*tfidf
  mood    score = 0.7*genre + 0.3*mood
  guided  score = 0.5*genre + 0.3*tfidf + 0.2*mood   (the app's default)
"""

from __future__ import annotations

import re
from collections.abc import Iterable


READER_PROFILES = {
    "adventure seeker": {
        "genres": "adventure action western survival",
        "moods": "adventurous hopeful suspenseful",
        "description": "Journeys, action, and high stakes",
    },
    "mystery solver": {
        "genres": "mystery crime detective thriller",
        "moods": "mysterious suspenseful",
        "description": "Puzzles, investigations, and hidden secrets",
    },
    "romance reader": {
        "genres": "romance love stories romantic fiction",
        "moods": "romantic hopeful",
        "description": "Relationships and love stories",
    },
    "curious explorer": {
        "genres": "biography memoir history science philosophy",
        "moods": "reflective hopeful",
        "description": "Real lives, ideas, and the world around us",
    },
}


def tokens(value: str) -> set[str]:
    """Split text into a set of lowercase words: "Science Fiction!" -> {"science", "fiction"}."""
    return set(re.findall(r"[a-z0-9]+", (value or "").casefold()))


def _field(book: dict, name: str) -> str:
    return str(book.get(name, "") or "")


def _genre_score(book: dict, wanted_genres: set[str]) -> float:
    """Fraction of wanted genre words found in the book's genres (0.0 to 1.0)."""
    if not wanted_genres:
        return 0.0
    book_genres = tokens(_field(book, "genres"))
    if not book_genres:
        return 0.0
    return len(wanted_genres & book_genres) / len(wanted_genres)


def _mood_score(book: dict, wanted_moods: set[str]) -> float:
    """Fraction of wanted feelings found in the book's mood tags (0.0 to 1.0)."""
    if not wanted_moods:
        return 0.0
    book_moods = tokens(_field(book, "mood_tags"))
    return len(wanted_moods & book_moods) / len(wanted_moods)


def _eligible_books(catalog: list[dict], wanted_genres: set[str], strategy: str) -> list[dict]:
    """For text-based strategies, only consider books with a real genre match (if any exist)."""
    if strategy not in {"tfidf", "guided"} or not wanted_genres:
        return catalog
    matches = [book for book in catalog if _genre_score(book, wanted_genres) > 0]
    return matches if matches else catalog


def recommend(
    books: Iterable[dict],
    genres: str = "",
    moods: str = "",
    query: str = "",
    strategy: str = "genre",
    limit: int = 5,
) -> list[dict]:
    """Rank books with the genre baseline or an explicitly experimental scorer."""
    catalog = list(books)
    if strategy not in {"genre", "tfidf", "mood", "guided"}:
        raise ValueError("strategy must be 'genre', 'tfidf', 'mood', or 'guided'")
    if not catalog or limit <= 0:
        return []

    wanted_genres, wanted_moods = tokens(genres), tokens(moods)
    catalog = _eligible_books(catalog, wanted_genres, strategy)
    query_terms = " ".join(part for part in (genres, moods, query) if part).strip()
    tfidf_scores = [0.0] * len(catalog)
    if strategy in {"tfidf", "guided"} and query_terms:
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity
        except ImportError as error:
            raise RuntimeError("Install scikit-learn to use the TF-IDF strategy") from error

        documents = [
            " ".join(
                _field(book, key)
                for key in ("title", "author", "genres", "description")
            )
            for book in catalog
        ]
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        matrix = vectorizer.fit_transform([query_terms, *documents])
        tfidf_scores = cosine_similarity(matrix[0:1], matrix[1:]).ravel().tolist()

    ranked = []
    for index, book in enumerate(catalog):
        genre = _genre_score(book, wanted_genres)
        mood = _mood_score(book, wanted_moods)
        if strategy == "genre":
            score = genre
        elif strategy == "tfidf":
            # Experimental hybrid; compare against genre-only before making claims.
            score = 0.5 * genre + 0.5 * tfidf_scores[index]
        elif strategy == "mood":
            # Experimental mood reranking; mood tags have not been human-validated.
            score = 0.7 * genre + 0.3 * mood
        else:
            # Experimental guided blend uses questionnaire text as well as genre and mood cues.
            score = 0.5 * genre + 0.3 * tfidf_scores[index] + 0.2 * mood
        ranked.append((score, genre, mood, index, book))

    ranked.sort(
        key=lambda item: (
            item[0], item[1], _field(item[4], "title").casefold()
        ),
        reverse=True,
    )
    results = []
    for score, genre, mood, _, book in ranked[:limit]:
        result = dict(book)
        result["recommendation_score"] = round(float(score), 4)
        result["genre_match"] = round(float(genre), 4)
        result["mood_match"] = round(float(mood), 4)
        result["matched_genres"] = [
            phrase.strip()
            for phrase in _field(book, "genres").split(";")
            if tokens(phrase) & wanted_genres
        ]
        result["strategy"] = strategy
        results.append(result)
    return results
