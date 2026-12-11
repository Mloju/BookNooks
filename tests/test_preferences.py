"""Tests for turning reader choices into search terms. Run all tests with: python3 -m pytest"""

from src.recommendation.preferences import find_books, understand_feelings, understand_genres

BOOKS = [
    {"title": "Love in Paris", "genres": "Romance; Love stories", "mood_tags": "romantic; hopeful",
     "description": "Two strangers fall in love."},
    {"title": "The Haunting", "genres": "Horror; Ghost stories", "mood_tags": "dark; suspenseful",
     "description": "A family moves into a haunted house."},
    {"title": "Dragon Road", "genres": "Fantasy; Adventure", "mood_tags": "adventurous",
     "description": "A young mage rides a dragon across the kingdom."},
]


def test_genre_buttons_and_typed_genres_are_combined():
    assert understand_genres(["Fantasy"], "I really like crime") == "fantasy crime"


def test_unrecognised_typed_genre_is_kept_as_is():
    assert understand_genres([], "westerns") == "westerns"


def test_feeling_buttons_and_everyday_words_become_mood_tags():
    assert understand_feelings(["💕 Romantic"], "something spooky") == "romantic dark"


def test_find_books_puts_matching_genre_first():
    picks = find_books(BOOKS, genres="horror", moods="dark")
    assert picks[0]["title"] == "The Haunting"


def test_find_books_drops_books_without_genre_match_when_matches_exist():
    picks = find_books(BOOKS, genres="fantasy", moods="romantic")
    assert [book["title"] for book in picks] == ["Dragon Road"]


def test_feeling_only_search_uses_mood_tags():
    picks = find_books(BOOKS, genres="", moods="romantic")
    assert picks[0]["title"] == "Love in Paris"
