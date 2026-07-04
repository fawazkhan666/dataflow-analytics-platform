"""Unit tests for the quality score (pure function — no Spark needed)."""
from dataflow_etl.quality import compute_score


def _stats(null_ratios: list[float]) -> list[dict]:
    return [
        {"name": f"c{i}", "dtype": "string", "null_count": 0, "null_ratio": r}
        for i, r in enumerate(null_ratios)
    ]


def test_perfect_data_scores_100():
    assert compute_score(1000, 0, 0, _stats([0.0, 0.0, 0.0])) == 100


def test_zero_rows_scores_0():
    assert compute_score(0, 0, 0, []) == 0


def test_nulls_reduce_score_via_completeness_weight():
    # avg null ratio 0.5 -> completeness 0.5 -> 100 * (0.5*0.5 + 0.25 + 0.25) = 75
    assert compute_score(1000, 0, 0, _stats([0.5, 0.5])) == 75


def test_duplicates_reduce_score():
    # 20% duplicates -> uniqueness 0.8 -> 100 * (0.5 + 0.25*0.8 + 0.25) = 95
    assert compute_score(1000, 200, 0, _stats([0.0])) == 95


def test_rejects_reduce_score():
    # 40% rejected -> validity 0.6 -> 100 * (0.5 + 0.25 + 0.25*0.6) = 90
    assert compute_score(1000, 0, 400, _stats([0.0])) == 90


def test_score_clamped_to_bounds():
    # Everything terrible still stays within [0, 100]
    assert 0 <= compute_score(10, 10, 10, _stats([1.0])) <= 100


def test_no_columns_treated_as_complete():
    assert compute_score(100, 0, 0, []) == 100
