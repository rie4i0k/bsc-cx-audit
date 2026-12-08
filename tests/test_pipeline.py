import json
import math

import pandas as pd
import pytest

from src.analyse import (
    ISSUE_RATE_COLUMNS, SAMPLE_ORDERS, SAMPLE_REVIEWS, DataError, build_issue_rates,
    issue_rates, load_orders, load_reviews, order_kpis, write_outputs,
)
from src.classify import ISSUE_TYPES, apply_overrides, classify_reviews, load_rules, tag_text

RULES = load_rules()["rules"]


# ---------------------------------------------------------------- classify

@pytest.mark.parametrize("text,expected", [
    ("Order arrived late, after the promised date.", "delivery_delay"),
    ("One item was missing from the combo pack.", "wrong_or_missing_item"),
    ("Stopped working after two weeks.", "product_quality"),
    ("Customer care gave no response for days.", "warranty_or_support"),
    ("Refund took far too long to process.", "refund_or_return"),
    ("Feels overpriced for the quantity.", "pricing_or_value"),
    ("Smooth shave, will buy again.", "positive"),
])
def test_each_tag_fires(text, expected):
    assert expected in tag_text(text, RULES)


def test_multiple_tags_and_word_boundaries():
    tags = tag_text("Delivered late and the blade was broken.", RULES)
    assert {"delivery_delay", "product_quality"} <= set(tags)
    assert tag_text("Nice plate design", RULES) == []  # "late" inside "plate" must not match


def test_positive_blocker():
    assert "positive" not in tag_text("Not value for money at all", RULES)


def test_unmatched_flagged_for_manual_review():
    df = pd.DataFrame({"review_id": ["a", "b"], "review_text": ["Okay product.", "Great razor"]})
    out = classify_reviews(df, RULES)
    assert out["needs_manual_review"].tolist() == [True, False]


def test_override_replaces_auto_tags_and_clears_flag():
    df = pd.DataFrame({"review_id": ["a", "b"], "review_text": ["Okay product.", "Arrived late"]})
    out = apply_overrides(classify_reviews(df, RULES), {"a": ["product_quality"], "b": []})
    assert out.loc[0, "product_quality"] == 1 and not out.loc[0, "needs_manual_review"]
    assert out.loc[1, "delivery_delay"] == 0  # override to "no issue"


# ---------------------------------------------------------------- analyse

def _tagged(rows):
    df = pd.DataFrame(rows, columns=["review_id", "product_category", "channel_type", "review_text"])
    return apply_overrides(classify_reviews(df, RULES), {})


def test_issue_rate_math_and_low_sample():
    rows = [(str(i), "Razor", "Marketplace", "arrived late" if i < 5 else "great") for i in range(20)]
    rows += [("x1", "Trimmer", "Own website", "refund please"), ("x2", "Trimmer", "Own website", "great")]
    r = issue_rates(_tagged(rows), min_sample=20)
    assert list(r.columns) == ISSUE_RATE_COLUMNS
    razor = r[(r.product_category == "Razor") & (r.issue_type == "delivery_delay")].iloc[0]
    assert razor.issue_rate == pytest.approx(0.25) and razor.sample_size == 20 and not razor.low_sample_flag
    trim = r[(r.product_category == "Trimmer") & (r.issue_type == "refund_or_return")].iloc[0]
    assert trim.issue_rate == pytest.approx(0.5) and bool(trim.low_sample_flag)
    # every cell has one row per issue type
    assert len(r) == 2 * len(ISSUE_TYPES)


def test_order_kpis():
    df = pd.DataFrame({
        "promised_delivery_days": [2, 2, 2, 2], "actual_delivery_days": [1, 2, 3, 5],
        "correct_item": [True, True, False, True], "complete_order": [True, False, True, True],
        "packaging_ok": [True] * 4, "support_contacted": [False, True, True, False],
        "support_response_hours": [None, 10, 20, None], "issue_resolved": [None, True, False, None],
    })
    k = order_kpis(df)
    assert k["on_time_pct"] == pytest.approx(0.5)
    assert k["accuracy_pct"] == pytest.approx(0.5)
    assert k["avg_support_hours"] == pytest.approx(15)
    assert k["resolution_pct"] == pytest.approx(0.5)


def test_empty_orders_do_not_crash():
    k = order_kpis(pd.DataFrame(columns=["promised_delivery_days"]))
    assert k["orders"] == 0 and math.isnan(k["on_time_pct"])


def test_missing_columns_raise_friendly_error(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("review_id,rating\n1,5\n")
    with pytest.raises(DataError, match="missing"):
        load_reviews(p)


def test_sample_data_end_to_end(tmp_path):
    reviews = load_reviews(SAMPLE_REVIEWS)
    orders = load_orders(SAMPLE_ORDERS)
    assert len(reviews) == 60 and len(orders) == 30
    rates = build_issue_rates(reviews)
    assert rates["issue_rate"].between(0, 1).all()
    write_outputs(rates, "synthetic_sample", tmp_path)
    assert pd.read_csv(tmp_path / "issue_rates.csv").shape == rates.shape
    assert json.loads((tmp_path / "issue_rates_meta.json").read_text())["data_source"] == "synthetic_sample"


def test_committed_handoff_file_matches_schema():
    from src.analyse import OUTPUT_DIR
    df = pd.read_csv(OUTPUT_DIR / "issue_rates.csv")
    assert list(df.columns) == ISSUE_RATE_COLUMNS
    assert set(df["issue_type"]) == set(ISSUE_TYPES)
