from src.evaluation import untagged_analysis as ua
from src.evaluation.reviewer_packets import write_csv

FIELDS = ["book_id", "title", "description", "description_word_count", "genres", "mood_tags", "catalog_category"]


def test_evaluation_books_are_excluded_and_rules_untouched(tmp_path):
    catalog, key = tmp_path / "catalog.csv", tmp_path / "mood_key.csv"
    write_csv(catalog, FIELDS, [
        {"book_id": "a", "genres": "Fiction; Fantasy", "mood_tags": "undetermined", "description_word_count": "0"},
        {"book_id": "b", "genres": "Fantasy; Dragons; Magic", "mood_tags": "undetermined", "description_word_count": "60"},
        {"book_id": "c", "genres": "Horror", "mood_tags": "dark", "description_word_count": "0"},
        {"book_id": "eval", "genres": "Fiction", "mood_tags": "undetermined", "description_word_count": "0"},
    ])
    write_csv(key, ["book_id"], [{"book_id": "eval"}])
    r = ua.analyse(catalog, key)
    assert r["rules_changed"] is False
    assert r["untagged_in_catalog"] == 3
    assert r["untagged"]["books"] == 2 and r["tagged_for_comparison"]["books"] == 1
    assert r["untagged_with_only_broad_labels_and_no_description"] == 1
    assert r["untagged_with_description_50_plus_words"] == 1
    assert dict(r["top_specific_subjects_among_untagged"]) == {"dragons": 1, "magic": 1}
    assert "no rules changed" in ua.report_text(r)
