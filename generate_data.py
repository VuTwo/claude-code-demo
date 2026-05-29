"""Generate a realistic sample dataset of single-family home sales in
West Chester, OH (Butler County) over the trailing 12 months.

Filter criteria modeled: single-family, 4 bedrooms, 3 bathrooms, > 2000 sqft.

Two CSVs are produced under ./data:
  - home_sales.csv      one row per closed sale
  - mortgage_rates.csv  monthly avg 30-yr fixed rate (Freddie Mac PMMS style)

The generator is deterministic (fixed seed) so the dashboard is reproducible.
Swap in real MLS/Redfin data later by matching the home_sales.csv schema.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEED = 42
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

# Trailing 12 months relative to the dashboard's "today" (2026-05-29).
# We cover June 2025 .. May 2026.
MONTHS = pd.period_range("2025-06", "2026-05", freq="M")

# Realistic 30-yr fixed mortgage rate path (%), Freddie Mac PMMS style.
# Rates ease through late 2025, tick back up early 2026, soften into spring.
MORTGAGE_RATES = {
    "2025-06": 6.85,
    "2025-07": 6.78,
    "2025-08": 6.64,
    "2025-09": 6.49,
    "2025-10": 6.41,
    "2025-11": 6.55,
    "2025-12": 6.71,
    "2026-01": 6.86,
    "2026-02": 6.95,
    "2026-03": 6.81,
    "2026-04": 6.66,
    "2026-05": 6.58,
}

# Seasonal price multiplier on $/sqft. Peaks late spring/early summer, troughs
# in winter -- a well-documented pattern in residential real estate.
SEASONAL_PPSF = {
    1: 0.962,   # Jan
    2: 0.968,
    3: 0.985,
    4: 1.010,
    5: 1.032,
    6: 1.038,   # Jun peak
    7: 1.028,
    8: 1.012,
    9: 0.998,
    10: 0.988,
    11: 0.975,
    12: 0.965,  # Dec trough
}

# Seasonal sales-volume weight (more closings in spring/summer).
SEASONAL_VOLUME = {
    1: 0.55, 2: 0.60, 3: 0.85, 4: 1.15, 5: 1.45, 6: 1.55,
    7: 1.40, 8: 1.25, 9: 1.05, 10: 0.95, 11: 0.75, 12: 0.65,
}

BASE_PPSF = 198.0          # baseline price per sqft ($)
BASE_MONTHLY_SALES = 14    # baseline closings per month before seasonal weight

STREETS = [
    "Cox Rd", "Tylersville Rd", "Smith Rd", "Beckett Ridge Blvd",
    "Wetherington Dr", "Union Centre Blvd", "Muhlhauser Rd", "West Chester Rd",
    "Cincinnati Dayton Rd", "Yankee Rd", "Aster Park Dr", "Liberty Way",
    "Charwood Dr", "Stablewatch Dr", "Reflections Dr", "Heritage Green Dr",
]
SUBDIVISIONS = [
    "Beckett Ridge", "Wetherington", "The Cloisters", "Stonebridge",
    "Four Bridges", "Reflections", "Heritage Green", "Aston Woods",
]


def _rate_factor(rate: float) -> float:
    """Higher mortgage rates apply mild downward pressure on $/sqft.

    Centered at 6.7%; ~3% price sensitivity per 1 point of rate change.
    """
    return 1.0 - (rate - 6.70) * 0.030


def generate_sales() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    rows = []
    listing_id = 100000

    for period in MONTHS:
        key = str(period)
        month = period.month
        rate = MORTGAGE_RATES[key]

        n = max(4, int(round(rng.normal(
            BASE_MONTHLY_SALES * SEASONAL_VOLUME[month], 2.0))))

        for _ in range(n):
            listing_id += 1

            # Living area: 4bd/3ba homes here run ~2000-3800 sqft.
            sqft = int(rng.normal(2750, 480))
            sqft = int(np.clip(sqft, 2010, 4200))

            year_built = int(np.clip(rng.normal(2002, 12), 1978, 2024))
            lot_acres = round(float(np.clip(rng.normal(0.28, 0.10), 0.12, 0.95)), 2)
            garage = int(rng.choice([2, 3], p=[0.7, 0.3]))

            # Price per sqft = base * seasonal * rate * size-premium * noise.
            # Larger homes carry a slight $/sqft premium; newer homes too.
            size_premium = 1.0 + (sqft - 2750) / 2750 * 0.06
            age_premium = 1.0 + (year_built - 2002) / 100.0 * 0.8
            noise = rng.normal(1.0, 0.055)

            ppsf = (BASE_PPSF
                    * SEASONAL_PPSF[month]
                    * _rate_factor(rate)
                    * size_premium
                    * age_premium
                    * noise)

            price = ppsf * sqft
            # Round to nearest $500 like real listing prices.
            price = int(round(price / 500.0) * 500)

            # Days on market: lower in hot months, higher in winter.
            dom_base = 38 - (SEASONAL_VOLUME[month] - 1.0) * 22
            dom = int(np.clip(rng.normal(dom_base, 12), 3, 120))

            # Random close date within the month.
            start = date(period.year, period.month, 1)
            end = (period + 1).to_timestamp().date() - timedelta(days=1)
            span = (end - start).days
            close_date = start + timedelta(days=int(rng.integers(0, span + 1)))

            street_no = int(rng.integers(100, 9999))
            rows.append({
                "listing_id": listing_id,
                "close_date": close_date.isoformat(),
                "address": f"{street_no} {rng.choice(STREETS)}",
                "subdivision": str(rng.choice(SUBDIVISIONS)),
                "city": "West Chester",
                "state": "OH",
                "zip": str(rng.choice(["45069", "45011", "45241"], p=[0.7, 0.2, 0.1])),
                "property_type": "Single Family",
                "bedrooms": 4,
                "bathrooms": 3,
                "sqft": sqft,
                "year_built": year_built,
                "lot_acres": lot_acres,
                "garage_spaces": garage,
                "days_on_market": dom,
                "price_per_sqft": round(price / sqft, 2),
                "sale_price": price,
            })

    df = pd.DataFrame(rows).sort_values("close_date").reset_index(drop=True)
    return df


def generate_rates() -> pd.DataFrame:
    rows = [{"month": k, "avg_30yr_fixed_rate": v} for k, v in MORTGAGE_RATES.items()]
    return pd.DataFrame(rows)


def main() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    sales = generate_sales()
    rates = generate_rates()
    sales.to_csv(os.path.join(DATA_DIR, "home_sales.csv"), index=False)
    rates.to_csv(os.path.join(DATA_DIR, "mortgage_rates.csv"), index=False)
    print(f"Wrote {len(sales)} sales rows -> data/home_sales.csv")
    print(f"Wrote {len(rates)} rate rows  -> data/mortgage_rates.csv")
    print(f"Median sale price: ${sales['sale_price'].median():,.0f}")
    print(f"Median $/sqft:     ${sales['price_per_sqft'].median():,.2f}")


if __name__ == "__main__":
    main()
