from src.recommendation.engine import recommend


def test_tfidf_prefers_recognized_genre_matches_over_text_similarity():
    books = [
        {
            "title": "The Quiet Harbor",
            "author": "A. Writer",
            "genres": "Fiction; Science fiction; Adventure",
            "mood_tags": "reflective",
            "description": "A coastal mystery about a lost map and a hidden island.",
        },
        {
            "title": "Mystery in the Fog",
            "author": "B. Writer",
            "genres": "Mystery and crime; Detective; Thriller",
            "mood_tags": "mysterious; suspenseful",
            "description": "A detective investigates a cold case with a richly detailed history.",
        },
    ]

    ranked = recommend(books, genres="mystery crime", moods="mysterious", query="adventure map island", strategy="tfidf", limit=5)
    assert ranked[0]["title"] == "Mystery in the Fog"
    assert ranked[0]["genre_match"] > 0


def test_profile_changes_rerank_results_when_genre_evidence_changes():
    books = [
        {
            "title": "Romantic Letter",
            "author": "A. Writer",
            "genres": "Romance; Love stories; Drama",
            "mood_tags": "romantic",
            "description": "A warm story about two wounded people finding love.",
        },
        {
            "title": "The Ghost File",
            "author": "B. Writer",
            "genres": "Mystery and crime; Detective; Thriller",
            "mood_tags": "mysterious",
            "description": "A detective works through clues to uncover a conspiracy.",
        },
        {
            "title": "A Brave Journey",
            "author": "C. Writer",
            "genres": "Adventure; Survival; Western",
            "mood_tags": "adventurous",
            "description": "A young explorer travels across treacherous land.",
        },
    ]

    romance_ranking = recommend(books, genres="romance love", moods="romantic", query="", strategy="guided", limit=5)
    assert romance_ranking[0]["title"] == "Romantic Letter"

    mystery_ranking = recommend(books, genres="mystery crime", moods="mysterious", query="", strategy="guided", limit=5)
    assert mystery_ranking[0]["title"] == "The Ghost File"
    assert mystery_ranking[0]["genre_match"] == 1.0
    assert romance_ranking[0]["title"] == "Romantic Letter"
    assert romance_ranking[0]["genre_match"] == 1.0
