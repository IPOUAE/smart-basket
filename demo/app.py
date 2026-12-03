"""Interactive portfolio view backed exclusively by the bundled aggregate snapshot."""

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


SNAPSHOT = Path(__file__).with_name("data.json")
BLUE = "#175BCC"


def percent(numerator, denominator):
    return f"{numerator / denominator:.2%}"


def brl(cents):
    units, fraction = divmod(cents, 100)
    return f"R${units:,}.{fraction:02d}"


def table(title, rows):
    with st.expander(title):
        st.table(pd.DataFrame(rows), hide_index=True)


def demand_view(snapshot):
    st.header("Demand and merchandise value")
    frame = pd.DataFrame(snapshot["monthly"])
    frame["merchandise_brl"] = frame["merchandise_cents"].div(100)
    options = {"Orders": ("orders", ",d"), "Merchandise value (BRL)": ("merchandise_brl", ",.2f")}
    choice = st.radio("Metric", tuple(options), horizontal=True)
    field, format_spec = options[choice]
    peak = frame.loc[frame[field].idxmax()]
    value = f"{peak[field]:,}" if field == "orders" else brl(int(peak["merchandise_cents"]))
    st.write(f"The highest month for {choice.lower()} was **{peak['month']}** ({value}).")
    chart = alt.Chart(frame).mark_line(color=BLUE, point=True).encode(
        x=alt.X("month:T", title="Purchase month",
                axis=alt.Axis(format="%b %y", tickCount=5, labelBound=True, labelOverlap="greedy"),
                scale=alt.Scale(type="utc")),
        y=alt.Y(f"{field}:Q", title=choice),
        tooltip=[alt.Tooltip("month:T", title="Month", format="%Y-%m", timeUnit="utcyearmonth"), alt.Tooltip(f"{field}:Q", title=choice, format=format_spec)],
    ).properties(height=250, description=f"Monthly {choice.lower()}. Exact values are in the table below.")
    st.altair_chart(chart, width="stretch")
    st.caption("Orders include all statuses. Merchandise value sums delivered item prices and excludes freight and payments.")
    table("Monthly data table", [
        {"Month": row["month"], choice: f"{row['orders']:,}" if field == "orders" else brl(row["merchandise_cents"])}
        for row in snapshot["monthly"]
    ])


def cohort_view(snapshot):
    st.header("Buyer cohorts")
    totals = snapshot["customers"]
    repeat, buyers = totals["repeat_buyers"], totals["unique_buyers"]
    st.write(f"**{repeat:,} of {buyers:,}** eligible buyers made two or more purchases ({percent(repeat, buyers)}).")
    cohort = st.selectbox("First observed purchase month", sorted({row["month"] for row in snapshot["cohorts"]}))
    rows = [row for row in snapshot["cohorts"] if row["month"] == cohort]
    st.write(f"**{rows[0]['size']:,} buyers** in the {cohort} cohort. M0 is the first purchase month.")
    frame = pd.DataFrame({
        "offset": row["offset"],
        "retention": row["buyers"] / row["size"] if row["buyers"] is not None else None,
    } for row in rows)
    chart = alt.Chart(frame).mark_point(color=BLUE, filled=True, size=48).encode(
        x=alt.X("offset:Q", title="Months since first purchase", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("retention:Q", title="Retention", axis=alt.Axis(format=".0%"), scale=alt.Scale(domain=[0, 1])),
        tooltip=[alt.Tooltip("offset:Q", title="Month offset"), alt.Tooltip("retention:Q", format=".2%")],
    ).properties(height=225, description="Cohort retention. Follow-up and withheld values are described in the table.")
    st.altair_chart(chart, width="stretch")
    st.caption("Eligibility requires a delivered order with item lines. Retention uses distinct buyers. "
               "The last cohorts have fewer observed months. Counts below 10 are withheld.")
    table("Cohort retention table", [
        {
            "Offset": f"M{row['offset']}",
            "Buyers": f"{row['buyers']:,}" if row["buyers"] is not None else "—",
            "Retention": percent(row["buyers"], row["size"]) if row["buyers"] is not None
            else "Withheld" if row["observed"] else "Unobserved",
        }
        for row in rows
    ])


def basket_view(snapshot):
    st.header("Basket composition")
    rows = snapshot["baskets"]
    total = sum(row["orders"] for row in rows)
    multi = total - rows[0]["orders"]
    st.write(f"**{multi:,} of {total:,}** delivered baskets with item lines contained more than one distinct "
             f"product ({percent(multi, total)}).")
    st.table(pd.DataFrame([
        {"Distinct products": row["size"], "Orders": f"{row['orders']:,}", "Share": percent(row["orders"], total)}
        for row in rows
    ]), hide_index=True)
    st.caption("The size counts distinct products per order. Use this distribution to estimate eligible traffic "
               "before evaluating a cross-sell experiment.")
    st.markdown("[Basket rule validation and limitations](https://github.com/IPOUAE/smart-basket/blob/main/docs/methodology.md)")


def reviews_view(snapshot):
    st.header("Delivery and review timing")
    phase = st.radio("Review phase", ("Before receipt", "At or after receipt"), index=1)
    rows = [row for row in snapshot["reviews"] if row["phase"] == phase]
    for row in rows:
        st.subheader(row["timing"])
        low, reviews, orders = row["low_scores"], row["reviews"], row["orders"]
        st.write(f"**{percent(low, reviews)} low scores** · {low:,} of {reviews:,} reviews")
        st.write(f"**{percent(reviews, orders)} coverage** · {reviews:,} reviews for {orders:,} eligible deliveries")
    st.caption("Low scores are 1–2 out of 5. Review timing uses the latest valid response per order. "
               "Coverage differs across groups. The observed comparison cannot establish a causal effect.")


def main():
    st.set_page_config(page_title="Smart Basket | Portfolio demo", page_icon="📊", layout="centered")
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    st.title("Smart Basket")
    period = snapshot["period"]
    total = sum(row["orders"] for row in snapshot["monthly"])
    merchandise = sum(row["merchandise_cents"] for row in snapshot["monthly"])
    st.markdown(f"Marketplace analytics · {period['from']} to {period['through']}")
    st.write(f"**{total:,} orders** across all statuses · **{brl(merchandise)}** in delivered merchandise value")
    views = {
        "Demand and value": demand_view,
        "Buyer cohorts": cohort_view,
        "Basket composition": basket_view,
        "Delivery reviews": reviews_view,
    }
    selection = st.radio("Analysis view", tuple(views), horizontal=True)
    views[selection](snapshot)
    st.divider()
    st.caption("Source · Brazilian E-Commerce Public Dataset by Olist on Kaggle. "
               "Transformed into selected aggregates for this noncommercial portfolio demo.")
    st.markdown("[Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · "
                "[Aggregate data terms (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/) · "
                "[Full project and methodology](https://github.com/IPOUAE/smart-basket)")


if __name__ == "__main__":
    main()
