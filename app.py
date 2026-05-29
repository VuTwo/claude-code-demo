"""West Chester, OH home-price dashboard.

Tracks and trends closed sales of single-family homes (4 bed / 3 bath,
> 2000 sqft) over the trailing 12 months, and analyzes whether prices move
with 30-yr mortgage rates and the time of year (seasonality).

Run:
    pip install -r requirements.txt
    python generate_data.py        # creates ./data/*.csv (only needed once)
    streamlit run app.py
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
MONTH_ORDER = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

st.set_page_config(
    page_title="West Chester OH Home Prices",
    page_icon="🏠",
    layout="wide",
)


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
@st.cache_data
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    sales_path = os.path.join(DATA_DIR, "home_sales.csv")
    rates_path = os.path.join(DATA_DIR, "mortgage_rates.csv")
    if not (os.path.exists(sales_path) and os.path.exists(rates_path)):
        st.error(
            "Data files not found. Run `python generate_data.py` first to "
            "create ./data/home_sales.csv and ./data/mortgage_rates.csv."
        )
        st.stop()

    sales = pd.read_csv(sales_path, parse_dates=["close_date"])
    rates = pd.read_csv(rates_path)

    sales["month"] = sales["close_date"].dt.to_period("M").astype(str)
    sales["month_name"] = sales["close_date"].dt.strftime("%b")
    sales["month_num"] = sales["close_date"].dt.month
    rates = rates.rename(columns={"month": "month"})
    return sales, rates


sales, rates = load_data()

# --------------------------------------------------------------------------- #
# Sidebar filters
# --------------------------------------------------------------------------- #
st.sidebar.header("Filters")
st.sidebar.caption(
    "Base criteria (fixed): Single-family · 4 bd · 3 ba · > 2000 sqft · "
    "West Chester, OH · last 12 months."
)

min_sqft, max_sqft = int(sales["sqft"].min()), int(sales["sqft"].max())
sqft_range = st.sidebar.slider(
    "Living area (sqft)", min_sqft, max_sqft, (min_sqft, max_sqft), step=50
)

price_lo, price_hi = int(sales["sale_price"].min()), int(sales["sale_price"].max())
price_range = st.sidebar.slider(
    "Sale price ($)", price_lo, price_hi, (price_lo, price_hi), step=5000
)

subs = sorted(sales["subdivision"].unique())
sel_subs = st.sidebar.multiselect("Subdivision", subs, default=subs)

mask = (
    sales["sqft"].between(*sqft_range)
    & sales["sale_price"].between(*price_range)
    & sales["subdivision"].isin(sel_subs)
)
df = sales[mask].copy()

if df.empty:
    st.warning("No sales match the current filters.")
    st.stop()

# --------------------------------------------------------------------------- #
# Header + KPIs
# --------------------------------------------------------------------------- #
st.title("🏠 West Chester, OH — Single-Family Home Prices")
st.caption(
    f"4 bd / 3 ba · > 2000 sqft · "
    f"{df['close_date'].min():%b %Y} – {df['close_date'].max():%b %Y} · "
    f"{len(df):,} closed sales"
)

monthly = (
    df.groupby("month")
    .agg(
        median_price=("sale_price", "median"),
        avg_price=("sale_price", "mean"),
        median_ppsf=("price_per_sqft", "median"),
        sales_count=("listing_id", "count"),
        median_dom=("days_on_market", "median"),
    )
    .reset_index()
    .merge(rates, on="month", how="left")
    .sort_values("month")
)

first_med, last_med = monthly["median_price"].iloc[0], monthly["median_price"].iloc[-1]
pct_change = (last_med - first_med) / first_med * 100

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Median sale price", f"${df['sale_price'].median():,.0f}")
c2.metric("Median $/sqft", f"${df['price_per_sqft'].median():,.0f}")
c3.metric(
    "12-mo price trend",
    f"${last_med:,.0f}",
    f"{pct_change:+.1f}% vs first month",
)
c4.metric("Median days on market", f"{df['days_on_market'].median():.0f}")
c5.metric("Total sales", f"{len(df):,}")

st.divider()

# --------------------------------------------------------------------------- #
# Tabs
# --------------------------------------------------------------------------- #
tab_trend, tab_rates, tab_season, tab_data = st.tabs(
    ["📈 Price Trend", "💵 Interest Rates", "🍂 Seasonality", "📋 Data"]
)

# ---- Trend ---------------------------------------------------------------- #
with tab_trend:
    st.subheader("Monthly price trend")

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=monthly["month"], y=monthly["median_price"],
            name="Median price", mode="lines+markers",
            line=dict(color="#2563eb", width=3),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=monthly["month"], y=monthly["sales_count"],
            name="Sales volume", marker_color="rgba(148,163,184,0.45)",
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Median sale price ($)", secondary_y=False)
    fig.update_yaxes(title_text="# sales", secondary_y=True, showgrid=False)
    fig.update_layout(height=460, hovermode="x unified",
                      legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig, use_container_width=True)

    cc1, cc2 = st.columns(2)
    with cc1:
        st.markdown("**Median $/sqft over time**")
        fig2 = px.line(monthly, x="month", y="median_ppsf", markers=True)
        fig2.update_traces(line_color="#059669", line_width=3)
        fig2.update_layout(height=340, yaxis_title="$/sqft", xaxis_title="")
        st.plotly_chart(fig2, use_container_width=True)
    with cc2:
        st.markdown("**Price distribution by month**")
        fig3 = px.box(df, x="month", y="sale_price")
        fig3.update_layout(height=340, yaxis_title="Sale price ($)", xaxis_title="")
        st.plotly_chart(fig3, use_container_width=True)

# ---- Interest rates ------------------------------------------------------- #
with tab_rates:
    st.subheader("Do prices move with mortgage rates?")

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(x=monthly["month"], y=monthly["median_price"],
                   name="Median price", mode="lines+markers",
                   line=dict(color="#2563eb", width=3)),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(x=monthly["month"], y=monthly["avg_30yr_fixed_rate"],
                   name="30-yr fixed rate", mode="lines+markers",
                   line=dict(color="#dc2626", width=3, dash="dot")),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Median sale price ($)", secondary_y=False)
    fig.update_yaxes(title_text="30-yr fixed rate (%)", secondary_y=True,
                     showgrid=False)
    fig.update_layout(height=440, hovermode="x unified",
                      legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)

    # Correlation analysis on monthly aggregates.
    valid = monthly.dropna(subset=["avg_30yr_fixed_rate"])
    r_price = valid["median_price"].corr(valid["avg_30yr_fixed_rate"])
    r_ppsf = valid["median_ppsf"].corr(valid["avg_30yr_fixed_rate"])
    r_vol = valid["sales_count"].corr(valid["avg_30yr_fixed_rate"])

    k1, k2, k3 = st.columns(3)
    k1.metric("Corr: price vs rate", f"{r_price:+.2f}")
    k2.metric("Corr: $/sqft vs rate", f"{r_ppsf:+.2f}")
    k3.metric("Corr: volume vs rate", f"{r_vol:+.2f}")

    fig4 = px.scatter(
        valid, x="avg_30yr_fixed_rate", y="median_price",
        trendline="ols", text="month",
        labels={"avg_30yr_fixed_rate": "30-yr fixed rate (%)",
                "median_price": "Median sale price ($)"},
    )
    fig4.update_traces(textposition="top center", marker=dict(size=11))
    fig4.update_layout(height=420)
    st.plotly_chart(fig4, use_container_width=True)


    def _interpret(r: float) -> str:
        a = abs(r)
        strength = ("strong" if a >= 0.7 else "moderate" if a >= 0.4
                    else "weak" if a >= 0.2 else "negligible")
        direction = "negative" if r < 0 else "positive"
        return f"{strength} {direction}"

    st.info(
        f"**Reading it:** The correlation between median price and the 30-yr "
        f"fixed rate is **{r_price:+.2f}** ({_interpret(r_price)}). A negative "
        f"value means prices tend to soften when rates rise. With only ~12 "
        f"monthly points, treat this as directional, not conclusive — "
        f"seasonality (next tab) and rate moves overlap in time, so they are "
        f"hard to fully disentangle on a sample this size."
    )

# ---- Seasonality ---------------------------------------------------------- #
with tab_season:
    st.subheader("Does price depend on the time of year?")

    season = (
        df.groupby(["month_num", "month_name"])
        .agg(median_price=("sale_price", "median"),
             median_ppsf=("price_per_sqft", "median"),
             sales_count=("listing_id", "count"),
             median_dom=("days_on_market", "median"))
        .reset_index()
        .sort_values("month_num")
    )

    overall = df["price_per_sqft"].median()
    season["ppsf_vs_avg_pct"] = (season["median_ppsf"] / overall - 1) * 100

    cc1, cc2 = st.columns(2)
    with cc1:
        st.markdown("**Median $/sqft by calendar month**")
        fig = px.bar(season, x="month_name", y="median_ppsf",
                     color="ppsf_vs_avg_pct", color_continuous_scale="RdYlGn",
                     labels={"month_name": "", "median_ppsf": "$/sqft",
                             "ppsf_vs_avg_pct": "% vs avg"})
        fig.add_hline(y=overall, line_dash="dash",
                      annotation_text="12-mo median")
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)
    with cc2:
        st.markdown("**Sales volume by calendar month**")
        fig = px.bar(season, x="month_name", y="sales_count",
                     labels={"month_name": "", "sales_count": "# sales"})
        fig.update_traces(marker_color="#0ea5e9")
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)

    peak = season.loc[season["median_ppsf"].idxmax()]
    trough = season.loc[season["median_ppsf"].idxmin()]
    spread = (peak["median_ppsf"] / trough["median_ppsf"] - 1) * 100

    st.info(
        f"**Reading it:** $/sqft peaks in **{peak['month_name']}** "
        f"(${peak['median_ppsf']:,.0f}) and bottoms in "
        f"**{trough['month_name']}** (${trough['median_ppsf']:,.0f}) — a "
        f"**{spread:.1f}%** seasonal spread. Sales volume is heaviest in "
        f"spring/summer. The classic pattern: more buyers and higher prices "
        f"in the warm months, slower and softer in winter."
    )

    st.markdown("**Days on market by month** (lower = faster sales)")
    fig = px.line(season, x="month_name", y="median_dom", markers=True)
    fig.update_traces(line_color="#9333ea", line_width=3)
    fig.update_layout(height=300, yaxis_title="Median days on market",
                      xaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

# ---- Data ----------------------------------------------------------------- #
with tab_data:
    st.subheader("Closed sales")
    show = df.sort_values("close_date", ascending=False)[[
        "close_date", "address", "subdivision", "zip", "sqft", "bedrooms",
        "bathrooms", "year_built", "days_on_market", "price_per_sqft",
        "sale_price",
    ]]
    st.dataframe(
        show, use_container_width=True, hide_index=True,
        column_config={
            "close_date": st.column_config.DateColumn("Close date"),
            "sale_price": st.column_config.NumberColumn("Sale price", format="$%d"),
            "price_per_sqft": st.column_config.NumberColumn("$/sqft", format="$%.0f"),
        },
    )
    st.download_button(
        "Download filtered CSV",
        show.to_csv(index=False).encode(),
        "west_chester_sales_filtered.csv",
        "text/csv",
    )

st.caption(
    "Sample data generated for demonstration. Replace ./data/home_sales.csv "
    "with real MLS/Redfin exports (same schema) for live analysis."
)
