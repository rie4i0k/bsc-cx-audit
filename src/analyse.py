"""Turn tagged reviews and test orders into drop-off metrics.

Main output: outputs/issue_rates.csv, the hand-off file read by the
BSC Repeat Customer Value Model (bsc-repeat-model).

Run from the repo root to rebuild it from the bundled sample data:
    python -m src.analyse
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from src.classify import ISSUE_TYPES, apply_overrides, classify_reviews

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.yaml"
SAMPLE_REVIEWS = ROOT / "data" / "sample" / "reviews_SYNTHETIC_SAMPLE.csv"
SAMPLE_ORDERS = ROOT / "data" / "sample" / "test_orders_SYNTHETIC_SAMPLE.csv"
OUTPUT_DIR = ROOT / "outputs"

REVIEW_COLUMNS = [
    "review_id", "platform", "product_name", "product_category", "channel_type",
    "rating", "review_date", "review_text", "source_url",
]
ORDER_COLUMNS = [
    "order_id", "order_date", "channel_type", "platform", "product_name", "product_category",
    "promised_delivery_days", "actual_delivery_days", "correct_item", "complete_order",
    "packaging_ok", "support_contacted", "support_response_hours", "issue_resolved", "notes",
]
ISSUE_RATE_COLUMNS = [
    "product_category", "channel_type", "issue_type", "issue_rate", "sample_size", "low_sample_flag",
]
YN_COLUMNS = ["correct_item", "complete_order", "packaging_ok", "support_contacted", "issue_resolved"]


def load_settings(path: Path | str = SETTINGS_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


class DataError(ValueError):
    """Raised when an uploaded file does not match the template."""


def _check_columns(df: pd.DataFrame, required: list[str], name: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise DataError(f"{name} is missing these columns: {', '.join(missing)}. "
                        f"Start from the template in data/templates/.")


def load_reviews(source) -> pd.DataFrame:
    df = pd.read_csv(source, dtype={"review_id": str})
    df.columns = [c.strip() for c in df.columns]
    _check_columns(df, REVIEW_COLUMNS, "Reviews file")
    df["review_date"] = pd.to_datetime(df["review_date"], errors="coerce")
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    for col in ["platform", "product_category", "channel_type"]:
        df[col] = df[col].fillna("Other").astype(str).str.strip()
    df["review_text"] = df["review_text"].fillna("").astype(str)
    return df


def load_orders(source) -> pd.DataFrame:
    df = pd.read_csv(source, dtype={"order_id": str})
    df.columns = [c.strip() for c in df.columns]
    _check_columns(df, ORDER_COLUMNS, "Test orders file")
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    for col in ["promised_delivery_days", "actual_delivery_days", "support_response_hours"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in YN_COLUMNS:
        df[col] = df[col].astype(str).str.strip().str.upper().map({"Y": True, "N": False})
    for col in ["platform", "product_category", "channel_type"]:
        df[col] = df[col].fillna("Other").astype(str).str.strip()
    return df


# ---------------------------------------------------------------- reviews

def issue_rates(tagged: pd.DataFrame, min_sample: int = 20) -> pd.DataFrame:
    """Share of reviews in each category x channel cell that mention each issue.

    issue_rate = reviews in the cell tagged with the issue / all reviews in the cell.
    A review can carry several issues, so rates in a cell can add up to more than 1.
    """
    if tagged.empty:
        return pd.DataFrame(columns=ISSUE_RATE_COLUMNS)
    grouped = tagged.groupby(["product_category", "channel_type"], observed=True)
    sizes = grouped.size().rename("sample_size")
    rates = grouped[ISSUE_TYPES].mean()
    long = (
        rates.join(sizes)
        .reset_index()
        .melt(id_vars=["product_category", "channel_type", "sample_size"],
              value_vars=ISSUE_TYPES, var_name="issue_type", value_name="issue_rate")
    )
    long["issue_rate"] = long["issue_rate"].astype(float).round(4)
    long["sample_size"] = long["sample_size"].astype(int)
    long["low_sample_flag"] = long["sample_size"] < min_sample
    long["issue_type"] = pd.Categorical(long["issue_type"], categories=ISSUE_TYPES, ordered=True)
    long = long.sort_values(["product_category", "channel_type", "issue_type"]).reset_index(drop=True)
    long["issue_type"] = long["issue_type"].astype(str)
    return long[ISSUE_RATE_COLUMNS]


def any_issue_matrix(tagged: pd.DataFrame, min_sample: int = 20) -> pd.DataFrame:
    """Share of reviews in each cell with at least one issue (for the heatmap)."""
    if tagged.empty:
        return pd.DataFrame(columns=["product_category", "channel_type", "any_issue_rate", "sample_size", "low_sample_flag"])
    t = tagged.assign(any_issue=tagged[ISSUE_TYPES].max(axis=1))
    g = t.groupby(["product_category", "channel_type"], observed=True)
    out = pd.DataFrame({"any_issue_rate": g["any_issue"].mean(), "sample_size": g.size()}).reset_index()
    out["low_sample_flag"] = out["sample_size"] < min_sample
    return out


def issue_share_overall(tagged: pd.DataFrame) -> pd.DataFrame:
    """Share of all reviews mentioning each issue type."""
    n = len(tagged)
    rows = [{"issue_type": t, "reviews": int(tagged[t].sum()) if n else 0,
             "share": float(tagged[t].mean()) if n else 0.0} for t in ISSUE_TYPES]
    return pd.DataFrame(rows).sort_values("share", ascending=False).reset_index(drop=True)


def review_kpis(tagged: pd.DataFrame) -> dict:
    n = len(tagged)
    return {
        "reviews": n,
        "avg_rating": float(tagged["rating"].mean()) if n else float("nan"),
        "any_issue_share": float(tagged[ISSUE_TYPES].max(axis=1).mean()) if n else float("nan"),
        "needs_manual_review": int(tagged["needs_manual_review"].sum()) if n else 0,
    }


def rating_by(tagged: pd.DataFrame, by: str) -> pd.DataFrame:
    return (tagged.groupby(by, observed=True)["rating"].agg(["mean", "size"])
            .rename(columns={"mean": "avg_rating", "size": "reviews"}).reset_index())


# ---------------------------------------------------------------- test orders

def order_kpis(orders: pd.DataFrame) -> dict:
    """On-time %, accuracy %, average support response, resolution %."""
    n = len(orders)
    if n == 0:
        return {"orders": 0, "on_time_pct": float("nan"), "accuracy_pct": float("nan"),
                "packaging_ok_pct": float("nan"), "avg_support_hours": float("nan"),
                "resolution_pct": float("nan"), "support_cases": 0}
    on_time = (orders["actual_delivery_days"] <= orders["promised_delivery_days"]).mean()
    accurate = (orders["correct_item"].fillna(False) & orders["complete_order"].fillna(False)).mean()
    support = orders[orders["support_contacted"].fillna(False)]
    return {
        "orders": n,
        "on_time_pct": float(on_time),
        "accuracy_pct": float(accurate),
        "packaging_ok_pct": float(orders["packaging_ok"].fillna(False).mean()),
        "avg_support_hours": float(support["support_response_hours"].mean()) if len(support) else float("nan"),
        "resolution_pct": float(support["issue_resolved"].fillna(False).mean()) if len(support) else float("nan"),
        "support_cases": int(len(support)),
    }


def order_kpis_by(orders: pd.DataFrame, by: str, min_sample: int = 20) -> pd.DataFrame:
    rows = []
    for key, grp in orders.groupby(by, observed=True):
        k = order_kpis(grp)
        k[by] = key
        k["low_sample_flag"] = k["orders"] < min_sample
        rows.append(k)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- pipeline

def build_issue_rates(reviews: pd.DataFrame, overrides: dict | None = None, min_sample: int = 20) -> pd.DataFrame:
    tagged = apply_overrides(classify_reviews(reviews), overrides)
    return issue_rates(tagged, min_sample=min_sample)


def write_outputs(rates: pd.DataFrame, data_source: str, out_dir: Path = OUTPUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rates.to_csv(out_dir / "issue_rates.csv", index=False)
    meta = {
        "data_source": data_source,  # "synthetic_sample" or "real"
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rows": int(len(rates)),
        "note": "issue_rates.csv built from SYNTHETIC SAMPLE DATA. Not real findings."
        if data_source == "synthetic_sample" else "issue_rates.csv built from hand-collected public data.",
    }
    (out_dir / "issue_rates_meta.json").write_text(json.dumps(meta, indent=2) + "\n")


def main() -> None:
    settings = load_settings()
    reviews = load_reviews(SAMPLE_REVIEWS)
    rates = build_issue_rates(reviews, min_sample=settings["min_sample_size"])
    write_outputs(rates, data_source="synthetic_sample")
    print(f"Wrote {len(rates)} rows to {OUTPUT_DIR / 'issue_rates.csv'} (synthetic sample)")


if __name__ == "__main__":
    main()
