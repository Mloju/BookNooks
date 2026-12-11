"""Load the book catalog (the CSV of books) into Python.

Each book becomes a dictionary, for example:
    {"title": "Dracula", "author": "Bram Stoker",
     "genres": "Horror; Vampires; Fiction", "mood_tags": "dark; suspenseful", ...}

The whole catalog is a list of those dictionaries.
"""

from __future__ import annotations

import csv
from pathlib import Path

from src.config import CATALOG_PATH


def load_catalog(path: Path = CATALOG_PATH) -> list[dict]:
    """Read every row of the catalog CSV and return a list of book dictionaries."""
    # "utf-8-sig" quietly removes the invisible marker Excel adds to the start of CSV files.
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))
