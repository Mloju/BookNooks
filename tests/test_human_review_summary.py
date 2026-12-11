import csv

import pytest

from src.evaluation import reviewer_packets
from src.evaluation.agreement import krippendorff_alpha, spearman
from src.evaluation.check_report import check
from src.evaluation.human_review_summary import (report_section, summarize_moods, summarize_recommendations,
                                                 tagger_scores)


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def test_krippendorff_alpha_perfect_and_undefined():
    assert krippendorff_alpha([[1, 1], [3, 3], [5, 5]]) == 1.0
    assert krippendorff_alpha([[2, 2], [2, 2]]) is None  # no variation -> undefined
    assert krippendorff_alpha([[1], [2]]) is None  # nobody overlaps


def test_spearman_direction():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == -1.0


def test_tagger_scores_reports_coverage_separately_from_accuracy():
    scores = tagger_scores([({"dark"}, {"dark"}), ({"humorous"}, set()), (set(), set())])
    assert scores["coverage_tagger_gave_a_mood"] == pytest.approx(1 / 3, abs=1e-4)
    assert scores["mean_jaccard_on_tagged_items"] == 1.0
    assert scores["missed_human_had_mood_tagger_none"] == 1


@pytest.fixture
def review_dir(tmp_path):
    reviews = tmp_path / "human_reviews"
    _write(reviews / "reviewers.csv", [{"reviewer_code": c, "role": "classmate", "independent_of_development": "yes"}
                                       for c in ("R01", "R02", "R03")])
    key = [{"rating_id": f"id{i}", "profile": "p", "method": m, "availability": "usable_description",
            "book_id": f"b{i}"} for i, m in enumerate(("genre", "tfidf", "mood", "guided", "genre", "guided"))]
    _write(tmp_path / "key.csv", key)
    for code, ratings in (("R01", [5, 3, 2, 4, 4, 5]), ("R02", [4, 3, 1, 4, 5, 5])):
        _write(reviews / "recommendations" / f"{code}.csv",
               [{"reviewer_code": code, "rating_id": f"id{i}", "relevance_rating_1_5": r,
                 "mood_labels_accurate": "yes", "reviewer_notes": ""} for i, r in enumerate(ratings)])
    # R03 is unfinished and must not count toward results.
    _write(reviews / "recommendations" / "R03.csv",
           [{"reviewer_code": "R03", "rating_id": f"id{i}", "relevance_rating_1_5": "5" if i == 0 else "",
             "mood_labels_accurate": "", "reviewer_notes": ""} for i in range(6)])
    mood_key = [{"review_id": "m1", "book_id": "b1", "sample": "original", "evidence_shown": "description",
                 "model_mood_tags_v1": "dark", "model_mood_tags_v2": "dark; suspenseful"},
                {"review_id": "m2", "book_id": "b2", "sample": "holdout_subj", "evidence_shown": "subjects only",
                 "model_mood_tags_v1": "unknown", "model_mood_tags_v2": "humorous"}]
    _write(tmp_path / "mood_key.csv", mood_key)
    for code, labels in (("R01", ["dark", "humorous"]), ("R02", ["dark; suspenseful", "none"])):
        _write(reviews / "moods" / f"{code}.csv",
               [{"reviewer_code": code, "review_id": f"m{i + 1}", "human_mood_tags": t, "reviewer_notes": ""}
                for i, t in enumerate(labels)])
    return tmp_path


def test_recommendation_summary_keeps_reviewers_separate(review_dir):
    summary, responses = summarize_recommendations(review_dir / "human_reviews", review_dir / "key.csv",
                                                   review_dir / "missing_ai.csv")
    assert summary["reviewer_codes"] == ["R01", "R02"]
    assert len(responses) == 12  # 6 rows x 2 reviewers, not averaged away
    assert summary["method_results"]["genre"]["all"]["mean_relevance_1_5"] == 4.5
    assert summary["method_results"]["genre"]["per_reviewer_mean"] == {"R01": 4.5, "R02": 4.5}
    assert summary["inter_rater_agreement"]["krippendorff_alpha_interval_relevance"] is not None
    r03 = next(r for r in summary["reviewers"] if r["reviewer_code"] == "R03")
    assert r03["complete"] is False


def test_mood_summary_compares_both_versions(review_dir):
    summary, responses = summarize_moods(review_dir / "human_reviews", review_dir / "mood_key.csv")
    assert summary["reviewer_count"] == 2 and len(responses) == 4
    v1 = summary["tagger_vs_humans"]["v1"]["holdout_subj"]["mean_over_reviewers"]
    v2 = summary["tagger_vs_humans"]["v2"]["holdout_subj"]["mean_over_reviewers"]
    assert v1["coverage_tagger_gave_a_mood"] == 0 and v2["coverage_tagger_gave_a_mood"] == 1
    assert summary["catalog_coverage"]["v2"]["untagged"] == 1518


def test_invalid_entries_block_completion(review_dir):
    path = review_dir / "human_reviews" / "moods" / "R01.csv"
    _write(path, [{"reviewer_code": "R01", "review_id": "m1", "human_mood_tags": "spooky", "reviewer_notes": ""},
                  {"reviewer_code": "R01", "review_id": "m2", "human_mood_tags": "none", "reviewer_notes": ""}])
    summary, _ = summarize_moods(review_dir / "human_reviews", review_dir / "mood_key.csv")
    assert summary["reviewer_codes"] == ["R02"]


def test_add_reviewer_never_overwrites(tmp_path, monkeypatch):
    reviews = tmp_path / "human_reviews"
    monkeypatch.setattr(reviewer_packets, "HUMAN_REVIEWS_DIR", reviews)
    monkeypatch.setattr(reviewer_packets, "REGISTRY_PATH", reviews / "reviewers.csv")
    monkeypatch.setattr(reviewer_packets, "MOOD_KEY_PATH", reviews / "mood_key.csv")
    paths = reviewer_packets.add_reviewer("R01", role="test")
    rows = reviewer_packets.read_csv(paths["recommendations"])
    assert len(rows) == 96 and "rank_in_group" not in rows[0] and "method" not in rows[0]
    mood_rows = reviewer_packets.read_csv(paths["moods"])
    assert len(mood_rows) == 65 and "model_mood_tags_v2" not in mood_rows[0]
    with pytest.raises(FileExistsError):
        reviewer_packets.add_reviewer("R01")


def test_check_report_flags_placeholders(tmp_path):
    report = tmp_path / "report.md"
    report.write_text("Judge: [model name/version]\nResults hold [confirm].\nAdd reviewer counts here.\n"
                      "Contributions to be confirmed by the team.\nThe app uses the v2 catalogue.\n")
    flagged = {line for line, _, _ in check(report)}
    assert flagged == {1, 2, 3, 4}


def test_check_report_flags_bracketed_estimates_but_not_citations(tmp_path):
    report = tmp_path / "report.md"
    report.write_text("Estimated project completion: approximately [85]%.\n"
                      "Target for next week: about [95%].\n"
                      "Range [80-90]% for now.\n"
                      "As shown in prior work [3], ratings cluster.\n"
                      "Estimated project completion: approximately 85%.\n")
    flagged = {line for line, _, _ in check(report)}
    assert flagged == {1, 2, 3}


def test_report_lists_each_reviewer_before_combined(review_dir):
    rec, _ = summarize_recommendations(review_dir / "human_reviews", review_dir / "key.csv",
                                       review_dir / "missing_ai.csv")
    mood, _ = summarize_moods(review_dir / "human_reviews", review_dir / "mood_key.csv")
    text = report_section(rec, mood)
    mood_part, rec_part = text.split("### Recommendation methods against human ratings")
    assert mood_part.index("#### Reviewer R02") < mood_part.index("#### Combined across reviewers")
    assert rec_part.index("| R02 |") < rec_part.index("#### Combined across reviewers")
    assert "v1 sheets" in text and "v2 sheets" in text


def test_report_omits_combined_with_one_reviewer(review_dir):
    (review_dir / "human_reviews" / "recommendations" / "R02.csv").unlink()
    (review_dir / "human_reviews" / "moods" / "R02.csv").unlink()
    rec, _ = summarize_recommendations(review_dir / "human_reviews", review_dir / "key.csv",
                                       review_dir / "missing_ai.csv")
    mood, _ = summarize_moods(review_dir / "human_reviews", review_dir / "mood_key.csv")
    text = report_section(rec, mood)
    assert "Combined across reviewers" not in text
    assert "only one reviewer has finished" in text
