from src.catalog import load_catalog
from src.config import CATALOG_PATH
from src.evaluation import workflow_evidence as we


def test_failure_case_returns_unmatched_books_and_paths_align():
    books = load_catalog(CATALOG_PATH)
    fail = we.app_run(books, we.FAILURE)
    assert fail["results"] and fail["results_with_no_genre_match"] == len(fail["results"])
    ok = we.app_run(books, we.EXAMPLE)
    assert ok["results_with_no_genre_match"] == 0
    alignment = we.path_alignment(books)
    assert alignment["identical"] == alignment["combinations"] == 16
