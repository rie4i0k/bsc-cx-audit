"""Rule-based review tagging.

Every review is matched against the keyword lists in config/issue_keywords.yaml.
No machine learning and no paid APIs: anyone can open the YAML and see exactly
why a review got a tag.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
KEYWORDS_PATH = ROOT / "config" / "issue_keywords.yaml"

ISSUE_TYPES = [
    "delivery_delay",
    "wrong_or_missing_item",
    "product_quality",
    "warranty_or_support",
    "refund_or_return",
    "pricing_or_value",
]
POSITIVE = "positive"
ALL_TAGS = ISSUE_TYPES + [POSITIVE]


def load_rules(path: Path | str = KEYWORDS_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    rules = {tag: cfg["issue_types"][tag]["keywords"] for tag in ISSUE_TYPES}
    rules[POSITIVE] = cfg["positive"]["keywords"]
    rules["_positive_blockers"] = cfg["positive"].get("blockers", [])
    labels = {tag: cfg["issue_types"][tag]["label"] for tag in ISSUE_TYPES}
    labels[POSITIVE] = cfg["positive"]["label"]
    return {"rules": rules, "labels": labels}


@lru_cache(maxsize=None)
def _pattern(phrase: str) -> re.Pattern:
    return re.compile(r"(?<![a-z])" + re.escape(phrase.lower()) + r"(?![a-z])")


def tag_text(text: str, rules: dict[str, list[str]]) -> list[str]:
    """Return the tags whose keywords appear in `text` (order follows ALL_TAGS)."""
    if not isinstance(text, str) or not text.strip():
        return []
    t = text.lower()
    tags = []
    for tag in ALL_TAGS:
        if tag == POSITIVE and any(_pattern(b).search(t) for b in rules.get("_positive_blockers", [])):
            continue
        if any(_pattern(k).search(t) for k in rules.get(tag, [])):
            tags.append(tag)
    return tags


def classify_reviews(reviews: pd.DataFrame, rules: dict[str, list[str]] | None = None) -> pd.DataFrame:
    """Add `auto_tags` (list), one 0/1 column per tag, and `needs_manual_review`."""
    if rules is None:
        rules = load_rules()["rules"]
    out = reviews.copy()
    out["auto_tags"] = out["review_text"].apply(lambda s: tag_text(s, rules))
    out["needs_manual_review"] = out["auto_tags"].apply(lambda tags: len(tags) == 0)
    return out


def apply_overrides(tagged: pd.DataFrame, overrides: dict[str, list[str]] | None) -> pd.DataFrame:
    """Final tags = manual override if one exists for that review_id, else auto tags.

    Adds `tags`, `overridden`, and one 0/1 column per tag built from the final tags.
    A manual override always clears the needs_manual_review flag.
    """
    overrides = overrides or {}
    out = tagged.copy()
    ids = out["review_id"].astype(str)
    out["overridden"] = ids.isin(overrides.keys())
    out["tags"] = [
        list(overrides[i]) if i in overrides else list(auto)
        for i, auto in zip(ids, out["auto_tags"])
    ]
    out["needs_manual_review"] = out["needs_manual_review"] & ~out["overridden"]
    for tag in ALL_TAGS:
        out[tag] = out["tags"].apply(lambda tags, tag=tag: int(tag in tags))
    return out
