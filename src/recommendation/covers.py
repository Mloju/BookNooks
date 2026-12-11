"""Find a cover image for a book (this is where the app talks to outside book APIs).

Order of attempts (all Open Library steps are free, no key needed):
  1. The book's own Open Library record   – lists cover image IDs, e.g. "covers": [14627509]
  2. Open Library search by title + author – another record of the same book may have a cover
                                             (only accepted if title AND author match)
  3. Google Books API                      – only if GOOGLE_BOOKS_API_KEY is set
  4. give up and return ""                 – the app then shows a placeholder cover
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

import requests

OPEN_LIBRARY_WORK = "https://openlibrary.org/works/{work_id}.json"
OPEN_LIBRARY_COVER = "https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"
OPEN_LIBRARY_SEARCH = "https://openlibrary.org/search.json"
USER_AGENT = "BookNooks/1.0"  # Open Library asks apps to identify themselves
GOOGLE_BOOKS_SEARCH = "https://www.googleapis.com/books/v1/volumes"


def _normalized(value: str) -> str:
    """'The Hobbit!' -> 'the hobbit' so small punctuation differences don't matter."""
    return " ".join(re.findall(r"[a-z0-9]+", (value or "").casefold()))


def _open_library_cover(book_id: str) -> str:
    """Look up the work's record, then build an image URL from its first cover ID.

    (The covers service doesn't accept work IDs like OL27482W directly, so we need
    the numeric cover ID that the work record lists, e.g. "covers": [14627509].)
    """
    work_id = (book_id or "").rsplit("/", 1)[-1]  # "/works/OL45883W" -> "OL45883W"
    if not work_id:
        return ""
    try:
        response = requests.get(OPEN_LIBRARY_WORK.format(work_id=work_id),
                                headers={"User-Agent": USER_AGENT}, timeout=8)
        response.raise_for_status()
        cover_ids = response.json().get("covers") or []
    except (requests.RequestException, ValueError):
        return ""
    # Open Library sometimes stores -1 to mean "no cover"; keep only real IDs.
    real_ids = [c for c in cover_ids if isinstance(c, int) and c > 0]
    return OPEN_LIBRARY_COVER.format(cover_id=real_ids[0]) if real_ids else ""


def _same_book(title: str, author: str, found_title: str, found_authors: list[str]) -> bool:
    """Only accept a match we're confident is the same book: wrong covers are worse than none."""
    similarity = SequenceMatcher(None, _normalized(title), _normalized(found_title)).ratio()
    wanted_authors = {_normalized(name) for name in author.split(";") if name.strip()}
    same_author = bool(wanted_authors & {_normalized(name) for name in found_authors})
    return same_author and similarity >= 0.84


def _open_library_search_cover(title: str, author: str) -> str:
    """Search Open Library by title + author; other records of the same book may have a cover."""
    first_author = author.split(";")[0].strip()
    if not (title.strip() and first_author):  # without an author, a title match is too risky
        return ""
    params = {"title": title, "author": first_author, "fields": "cover_i,title,author_name", "limit": 5}
    try:
        response = requests.get(OPEN_LIBRARY_SEARCH, params=params, headers={"User-Agent": USER_AGENT}, timeout=8)
        response.raise_for_status()
        docs = response.json().get("docs", [])
    except (requests.RequestException, ValueError):
        return ""
    for doc in docs:
        if doc.get("cover_i") and _same_book(title, author, doc.get("title", ""), doc.get("author_name", [])):
            return OPEN_LIBRARY_COVER.format(cover_id=doc["cover_i"])
    return ""


def _google_books_cover(title: str, author: str, api_key: str) -> str:
    if not (api_key and title.strip()):
        return ""
    query = f'intitle:"{title}"'
    first_author = author.split(";")[0].strip()
    if first_author:
        query += f' inauthor:"{first_author}"'
    params = {"q": query, "langRestrict": "en", "printType": "books", "maxResults": 5, "key": api_key}
    try:
        response = requests.get(GOOGLE_BOOKS_SEARCH, params=params, timeout=8)
        response.raise_for_status()
        items = response.json().get("items", [])
    except (requests.RequestException, ValueError):
        return ""

    wanted_title = _normalized(title)
    wanted_authors = {_normalized(name) for name in author.split(";") if name.strip()}
    for item in items:
        volume = item.get("volumeInfo", {})
        if volume.get("language", "").casefold() != "en":
            continue
        similarity = SequenceMatcher(None, wanted_title, _normalized(volume.get("title", ""))).ratio()
        same_author = bool(wanted_authors & {_normalized(a) for a in volume.get("authors", [])})
        # Accept a near-identical title, or a fairly close title by the same author.
        if similarity >= 0.84 or (same_author and similarity >= 0.62):
            links = volume.get("imageLinks", {})
            image = links.get("thumbnail") or links.get("smallThumbnail")
            if image:
                return image.replace("http://", "https://", 1)
    return ""


def cover_url(book_id: str, title: str, author: str, google_api_key: str = "") -> str:
    """Return an image URL for the book's cover, or "" if none was found."""
    return (_open_library_cover(book_id)
            or _open_library_search_cover(title, author)
            or _google_books_cover(title, author, google_api_key))
