"""Tests for the mood tagger. Run with: python3 -m pytest"""

from src.features.mood_tagger import tag_mood


def test_subjects_alone_give_a_mood_when_there_is_no_description():
    assert tag_mood("", "Horror; Ghost stories") == "dark"


def test_nothing_to_read_is_unknown():
    assert tag_mood("", "") == "unknown"


def test_whole_words_only_hopeless_is_not_hopeful():
    assert "hopeful" not in tag_mood("A hopeless, grim tale.", "")


def test_romance_languages_subject_is_not_romantic():
    assert tag_mood("", "Romance languages; Grammar") == "undetermined"


def test_at_most_three_moods():
    tags = tag_mood("A funny, dangerous quest to investigate a haunted castle where two lovers fall in love.",
                    "Romance; Horror; Mystery; Adventure; Humor")
    assert len(tags.split("; ")) <= 3


def test_subject_evidence_outweighs_a_single_description_word():
    assert tag_mood("They escape a mystery.", "Love stories; Romance").startswith("romantic")
