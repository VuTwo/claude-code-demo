# West Chester, OH — Home Price Dashboard

An interactive Streamlit dashboard that tracks and trends the prices of
**single-family homes** sold in **West Chester, OH** over the trailing
**12 months**, filtered to **4 bedrooms / 3 bathrooms / > 2000 sqft**.

It also analyzes whether sale prices **correlate with 30-yr mortgage rates**
and with the **time of year (seasonality)**.

> **Data note:** This repo ships with *realistic sample data* (deterministically
> generated) so the dashboard is fully functional out of the box. Replace
> `data/home_sales.csv` with a real MLS/Redfin export using the same schema to
> run the analysis on live data.

## Quick start

```bash
pip install -r requirements.txt
python generate_data.py     # writes data/home_sales.csv + data/mortgage_rates.csv
streamlit run app.py
```

Then open the URL Streamlit prints (default http://localhost:8501).

## What's inside

| File | Purpose |
|------|---------|
| `generate_data.py` | Builds the sample dataset: one row per closed sale + a monthly 30-yr fixed mortgage-rate series (Freddie Mac PMMS style). Deterministic via a fixed seed. |
| `app.py` | The Streamlit dashboard. |
| `data/home_sales.csv` | Closed sales (generated). |
| `data/mortgage_rates.csv` | Monthly avg 30-yr fixed rate (generated). |

## Dashboard tabs

- **📈 Price Trend** — median price & sales volume over time, median $/sqft,
  monthly price distribution (box plots).
- **💵 Interest Rates** — price vs. 30-yr fixed rate (dual axis), correlation
  coefficients (price/$ per sqft/volume vs. rate) and an OLS scatter.
- **🍂 Seasonality** — $/sqft and volume by calendar month, seasonal price
  spread, and days-on-market by month.
- **📋 Data** — filterable, downloadable table of the underlying sales.

Sidebar filters: living area, sale price, and subdivision.

## Home-sales CSV schema

To plug in real data, match these columns in `data/home_sales.csv`:

```
listing_id, close_date (YYYY-MM-DD), address, subdivision, city, state, zip,
property_type, bedrooms, bathrooms, sqft, year_built, lot_acres,
garage_spaces, days_on_market, price_per_sqft, sale_price
```

And `data/mortgage_rates.csv`:

```
month (YYYY-MM), avg_30yr_fixed_rate
```

## Analysis caveats

With ~12 monthly aggregate points, correlations are **directional, not
conclusive**. Rate moves and seasonality overlap in time, so their effects are
hard to fully separate on a sample this small — read the in-app callouts for
interpretation guidance.
