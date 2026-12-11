import pytest

from src.evaluation import pairwise_pilot as pp
from src.evaluation.reviewer_packets import read_csv, write_csv


def test_sign_test_p():
    assert pp.sign_test_p(4, 0) == 0.125
    assert pp.sign_test_p(2, 2) == 1.0
    assert pp.sign_test_p(0, 0) is None


def test_packet_is_blinded_and_never_overwritten(tmp_path):
    paths = pp.create_packet("P01", role="test", pilot_dir=tmp_path)
    sheet, key = read_csv(paths["sheet"]), read_csv(paths["key"])
    assert len(sheet) == len(key) > pp.REPEATS
    assert not {"method_a", "method_b", "mood_tags"} & set(sheet[0])
    repeats = [k for k in key if k["repeat_of"]]
    assert len(repeats) == pp.REPEATS
    by_id = {k["comparison_id"]: k for k in key}
    for r in repeats:  # same pair, sides swapped
        original = by_id[r["repeat_of"]]
        assert (r["method_a"], r["method_b"]) == (original["method_b"], original["method_a"])
    assert all(set(k["books_a"].split("; ")) != set(k["books_b"].split("; ")) for k in key)
    with pytest.raises(FileExistsError):
        pp.create_packet("P01", pilot_dir=tmp_path)


def test_summary_is_per_reviewer_until_two_complete(tmp_path):
    paths = pp.create_packet("P01", pilot_dir=tmp_path)
    key = {k["comparison_id"]: k for k in read_csv(paths["key"])}
    rows = read_csv(paths["sheet"])
    for row in rows:  # always prefer the genre list when shown, otherwise A
        k = key[row["comparison_id"]]
        row["preference_a_b_same"] = "B" if k["method_b"] == "genre" else "A"
        row["strength_slight_clear"] = "clear"
    write_csv(paths["sheet"], pp.SHEET_FIELDS, rows)
    summary = pp.summarize(tmp_path)
    r = summary["per_reviewer"]["P01"]
    assert summary["combined"] is None
    assert r["non_tie_share"] == 1.0
    assert r["methods"]["genre"]["losses"] == 0
    assert r["judgments"] == len(rows) - pp.REPEATS
    assert "Reviewer P01" in pp.report_text(summary)


def test_design_limits_from_key_without_answers(tmp_path):
    assert pp.design_limits(tmp_path) is None
    pp.create_packet("P01", pilot_dir=tmp_path)
    limits = pp.design_limits(tmp_path)
    pairs = limits["pairs"]
    assert len(pairs) == 6
    assert sum(v["profiles_compared"] for v in pairs.values()) == limits["unique_comparisons"]
    for v in pairs.values():
        assert v["profiles_compared"] + v["profiles_dropped_identical_lists"] == len(pp.READER_PROFILES)
        assert all(0 <= s < 5 for s in v["shared_books_of_5"])
        if v["profiles_compared"]:  # one reviewer with at most 4 profiles can never reach p < 0.05
            assert v["min_p_one_reviewer"] >= 0.125
    text = pp.report_text(pp.summarize(tmp_path))
    assert "pending" in text and "What this design can show" in text
