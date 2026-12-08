"""Generate the SYNTHETIC sample data bundled with this repo.

Everything here is invented so the app runs out of the box. Product names are
generic placeholders on purpose, so no synthetic review can be mistaken for a
real customer's opinion of a real product.

    python scripts/make_sample_data.py
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "sample"
SEED = 7

# (category, channel, n_reviews, {issue: probability})
CELLS = [
    ("Razor", "Marketplace", 20, {"delivery_delay": .15, "wrong_or_missing_item": .05, "product_quality": .20,
                                  "warranty_or_support": .05, "refund_or_return": .10, "pricing_or_value": .10}),
    ("Trimmer", "Marketplace", 20, {"delivery_delay": .10, "wrong_or_missing_item": .05, "product_quality": .35,
                                    "warranty_or_support": .30, "refund_or_return": .15, "pricing_or_value": .05}),
    ("Razor", "Quick commerce", 5, {"wrong_or_missing_item": .2, "pricing_or_value": .2}),
    ("Shaving consumables", "Quick commerce", 5, {"wrong_or_missing_item": .4, "product_quality": .2}),
    ("Trimmer", "Own website", 4, {"delivery_delay": .5, "warranty_or_support": .25}),
    ("Skincare", "Own website", 3, {"delivery_delay": .34, "pricing_or_value": .34}),
    ("Fragrance", "Marketplace", 3, {"product_quality": .34, "pricing_or_value": .34}),
]

PLATFORMS = {
    "Marketplace": ["Amazon", "Flipkart", "Nykaa"],
    "Quick commerce": ["BigBasket", "Other"],
    "Own website": ["BSC website"],
}

PRODUCT = {
    "Razor": "Sample razor (generic)",
    "Trimmer": "Sample beard trimmer (generic)",
    "Shaving consumables": "Sample shaving foam (generic)",
    "Skincare": "Sample face wash (generic)",
    "Fragrance": "Sample perfume (generic)",
}

SNIPPETS = {
    "delivery_delay": ["Delivery was delayed by four days.", "Order arrived late, after the promised date.",
                       "Took a week to reach me."],
    "wrong_or_missing_item": ["Got the wrong variant in the box.", "One item was missing from the combo pack.",
                              "Received a different product instead of what I ordered."],
    "product_quality": ["Stopped working after two weeks.", "Blade went blunt quickly and gave me nicks.",
                        "The bottle leaked in transit."],
    "warranty_or_support": ["Customer care gave no response for days.",
                            "Raised a ticket under warranty and heard nothing back.",
                            "Chat support kept transferring me."],
    "refund_or_return": ["Asked for a replacement but the pickup was cancelled twice.",
                         "Refund took far too long to process."],
    "pricing_or_value": ["Feels overpriced for the quantity.", "Too expensive for what you get."],
    "positive": ["Smooth shave, will buy again.", "Great product, works well.", "Fast delivery and good quality.",
                 "Excellent finish, would recommend."],
    "neutral": ["Okay product.", "Average, nothing special.", "Bought it as a gift for my brother."],
}


def make_reviews(rng: random.Random) -> pd.DataFrame:
    rows, i = [], 1
    start = date(2026, 6, 1)
    for cat, chan, n, probs in CELLS:
        for _ in range(n):
            issues = [k for k, p in probs.items() if rng.random() < p]
            parts = [rng.choice(SNIPPETS[k]) for k in issues]
            if issues:
                rating = rng.choice([1, 2, 2, 3]) if len(issues) > 1 else rng.choice([2, 3, 3])
            elif rng.random() < 0.82:
                parts.append(rng.choice(SNIPPETS["positive"]))
                rating = rng.choice([4, 5, 5])
            else:
                parts.append(rng.choice(SNIPPETS["neutral"]))
                rating = 3
            rid = f"R{i:03d}"
            rows.append({
                "review_id": rid,
                "platform": rng.choice(PLATFORMS[chan]),
                "product_name": PRODUCT[cat],
                "product_category": cat,
                "channel_type": chan,
                "rating": rating,
                "review_date": (start + timedelta(days=rng.randint(0, 182))).isoformat(),
                "review_text": " ".join(parts),
                "source_url": f"https://example.com/synthetic/{rid}",
            })
            i += 1
    return pd.DataFrame(rows)


def make_orders(rng: random.Random) -> pd.DataFrame:
    plan = ([("Quick commerce", c) for c in ["Razor", "Shaving consumables"] * 5]
            + [("Marketplace", c) for c in ["Razor", "Trimmer", "Fragrance"] * 4]
            + [("Own website", c) for c in ["Trimmer", "Skincare"] * 4])
    promised = {"Quick commerce": 1, "Marketplace": 4, "Own website": 5}
    late_p = {"Quick commerce": .1, "Marketplace": .25, "Own website": .4}
    rows = []
    start = date(2026, 10, 1)
    for i, (chan, cat) in enumerate(plan, start=1):
        p = promised[chan]
        actual = p + (rng.choice([1, 2, 3]) if rng.random() < late_p[chan] else rng.choice([0, 0, -1 if p > 1 else 0]))
        correct = rng.random() > (.15 if chan == "Quick commerce" else .05)
        complete = rng.random() > .08
        packaging = rng.random() > .1
        problem = (not correct) or (not complete) or (not packaging) or actual > p
        contacted = problem and rng.random() < .7
        rows.append({
            "order_id": f"T{i:03d}",
            "order_date": (start + timedelta(days=rng.randint(0, 55))).isoformat(),
            "channel_type": chan,
            "platform": rng.choice(PLATFORMS[chan]),
            "product_name": PRODUCT[cat],
            "product_category": cat,
            "promised_delivery_days": p,
            "actual_delivery_days": actual,
            "correct_item": "Y" if correct else "N",
            "complete_order": "Y" if complete else "N",
            "packaging_ok": "Y" if packaging else "N",
            "support_contacted": "Y" if contacted else "N",
            "support_response_hours": rng.choice([2, 6, 18, 30, 52]) if contacted else "",
            "issue_resolved": ("Y" if rng.random() < .6 else "N") if contacted else "",
            "notes": "SYNTHETIC test order",
        })
    return pd.DataFrame(rows)


def main() -> None:
    rng = random.Random(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    reviews = make_reviews(rng)
    orders = make_orders(rng)
    reviews.to_csv(OUT / "reviews_SYNTHETIC_SAMPLE.csv", index=False)
    orders.to_csv(OUT / "test_orders_SYNTHETIC_SAMPLE.csv", index=False)
    print(f"{len(reviews)} reviews, {len(orders)} test orders written to {OUT}")


if __name__ == "__main__":
    main()
