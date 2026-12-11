"""Guess how a book will make a reader feel, using simple, readable rules.

Version 2 uses two kinds of evidence:
  1. SUBJECTS (Open Library genres like "Horror" or "Love stories") – almost every book has
     these, so this is what gives most books a feeling at all.
  2. DESCRIPTION words ("hilarious", "on the run") – only ~27% of books have a description.

Each mood gets points:  2 points per matching subject rule  +  1 point per matching description word.
The book keeps its top 3 moods (at most), so a book doesn't end up "feeling everything".

Results:
  "dark; suspenseful"  moods found
  "undetermined"       we had text to read but found no mood
  "unknown"            no description and no subjects – nothing to go on

These are heuristics (rules of thumb). They must be checked against human judgments.
"""

from __future__ import annotations

import re

MAX_MOODS = 3
SUBJECT_POINTS = 2
DESCRIPTION_POINTS = 1

# Subject words/phrases -> mood. Matched as whole words inside each subject.
SUBJECT_RULES = {
    "humorous": ("humor", "humorous", "humour", "comedy", "comedies", "satire", "parodies", "jokes", "wit and humor"),
    "romantic": ("romance", "love stories", "love", "man-woman relationships", "courtship", "erotica"),
    "dark": ("horror", "ghost stories", "vampires", "zombies", "occult", "dystopias", "gothic", "holocaust", "revenge"),
    "suspenseful": ("thriller", "thrillers", "suspense", "espionage", "spies", "kidnapping", "missing persons", "assassins"),
    "mysterious": ("mystery", "mysteries", "detective", "detectives", "private investigators", "sleuths",
                   "police procedural", "investigation", "murder"),
    "adventurous": ("adventure", "adventures", "adventurers", "survival", "voyages", "quests", "explorers",
                    "pirates", "sea stories", "westerns", "western stories", "treasure"),
    "hopeful": ("friendship", "inspirational", "christmas stories", "kindness", "self-esteem", "courage", "hope"),
    "reflective": ("poetry", "philosophy", "memoir", "memoirs", "autobiography", "grief", "death", "loss",
                   "meditations", "spiritual life", "essays"),
}
# Subjects containing these phrases are about something else (e.g. Romance *languages*).
# "poetry and drama" is a broad catalog bucket (mostly plays), not a sign of a reflective mood.
SUBJECT_EXCEPTIONS = ("romance languages", "romance literature", "romance philology", "romance-language",
                      "poetry and drama")

# Description words -> mood. Whole words only, so "hope" does NOT match "hopeless".
DESCRIPTION_RULES = {
    "humorous": ("funny", "humor", "humour", "humorous", "comedy", "hilarious", "witty", "wit",
                 "playful", "whimsical", "laugh", "laughs", "quirky", "hapless", "mortified", "zany", "silly"),
    "romantic": ("romance", "romantic", "in love", "falls in love", "fall in love", "fell in love", "love story",
                 "passion", "passionate", "desire", "seducer", "seduction", "kiss", "sensual", "lovers"),
    "dark": ("grim", "brutal", "bleak", "cruel", "despair", "horror", "evil", "killing", "haunted", "nightmare",
             "nightmares", "demons", "darkest", "bloodthirsty", "torture", "monstrous", "sinister"),
    "suspenseful": ("suspense", "thriller", "danger", "dangerous", "deadly", "chase", "on the run", "assassinated",
                    "threat", "threatened", "kidnapped", "race against time", "lethal", "sniper"),
    "mysterious": ("mystery", "mysterious", "investigate", "investigates", "investigation", "investigator",
                   "detective", "clue", "clues", "puzzle", "enigma", "uncover", "secret", "secrets", "suspects", "murder"),
    "adventurous": ("adventure", "adventures", "adventurous", "journey", "quest", "explore", "exploring",
                    "expedition", "voyage", "battle", "warrior", "rescue", "pirates", "sets sail", "outlaws"),
    "hopeful": ("hope", "hopeful", "joy", "joyful", "heartwarming", "uplifting", "inspiring", "triumph",
                "kindhearted", "celebrates", "warmly", "gentle", "dreams come true", "new life"),
    "reflective": ("reflect", "reflection", "memory", "memories", "regret", "grief", "loss", "identity",
                   "meaningful", "contemplation", "meditative", "loneliness", "life stories", "ethics", "moral"),
}


def _contains(text: str, phrase: str) -> bool:
    """True if phrase appears in text as whole word(s)."""
    return re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", text) is not None


def mood_scores(description: str = "", genres: str = "") -> dict[str, int]:
    """Points per mood. Useful for debugging *why* a book got its tags."""
    scores = {mood: 0 for mood in SUBJECT_RULES}
    subjects = [s.strip().casefold() for s in (genres or "").split(";") if s.strip()]
    subjects = [s for s in subjects if not any(e in s for e in SUBJECT_EXCEPTIONS)]
    for mood, phrases in SUBJECT_RULES.items():
        hits = sum(any(_contains(subject, p) for p in phrases) for subject in subjects)
        scores[mood] += SUBJECT_POINTS * min(hits, 2)  # cap so 10 near-duplicate subjects don't dominate
    text = (description or "").casefold()
    for mood, phrases in DESCRIPTION_RULES.items():
        scores[mood] += DESCRIPTION_POINTS * sum(_contains(text, p) for p in phrases)
    return scores


def tag_mood(description: str = "", genres: str = "") -> str:
    """Return up to 3 mood tags, e.g. "dark; suspenseful", or "undetermined"/"unknown"."""
    if not (description or "").strip() and not (genres or "").strip():
        return "unknown"
    scores = mood_scores(description, genres)
    order = list(SUBJECT_RULES)  # fixed tie-break order keeps results repeatable
    ranked = sorted((m for m, s in scores.items() if s > 0), key=lambda m: (-scores[m], order.index(m)))
    return "; ".join(ranked[:MAX_MOODS]) if ranked else "undetermined"
