from datetime import timedelta
import logging

import altair as alt
import pandas as pd
import streamlit as st

from basket_data import (
    CUSTOMERS, ITEMS, ORDERS, END, MIN_MARGINAL, MIN_SHARED, SOURCE_FILES, START, basket_distribution,
    cross_selling_candidates, filter_pairs, load_customer_data, load_research_data, monthly_growth_summary, pilot_candidates,
    source_versions,
)
from i18n import (
    LANGUAGES, SECTIONS, RU, category_label, date_label, language, month_axis,
    month_label, number, option_labels, pair_label, remember_language, tr,
)
from research_views import (
    customer_view, evidence_view, executive_findings, make_findings, recommendations_view, sales_view,
)
from ui import ACCENT, MUTED, NEGATIVE, POSITIVE, SECONDARY, remember_widget, show_chart


LOGGER = logging.getLogger(__name__)
DEFAULT_MIN_COUNT = 2
DEFAULT_MIN_LIFT = 0.0

LAYOUT = """
<style>
    [data-testid="stMainBlockContainer"] { max-width: 92rem; padding-top: 3.75rem; }
    .st-key-dashboard-heading h1 { font-size: clamp(1.8rem, 5vw, 2.5rem); }
    [data-testid="stMetric"] {
        background: var(--secondary-background-color, #fff);
        font-variant-numeric: tabular-nums;
    }
    [data-testid="stMetricValue"] { font-size: clamp(1.55rem, 2.8vw, 2.2rem); }
    [data-testid="stMetricLabel"] .stMarkdownEllipsis,
    [data-testid="stMetricLabel"] .stMarkdownEllipsis p {
        white-space: normal; overflow: visible; text-overflow: clip;
    }
    [class*="st-key-panel-"] { background: var(--secondary-background-color, #fff); }
    [data-testid="stVegaLiteChart"] { min-width: 0; max-width: 100%; }
    [data-testid="stVegaLiteChart"] svg.marks { display: block; max-width: 100%; height: auto; }
    [data-testid="stDataFrame"] { min-width: 0; max-width: 100%; overflow-x: auto; }
    .st-key-language-preference { display: none; }
    .basket-grid {
        width: 100%; table-layout: fixed; border-collapse: collapse;
        background: #fff; border: 1px solid #d5deeb; font-variant-numeric: tabular-nums;
    }
    .basket-grid th, .basket-grid td {
        padding: .65rem clamp(.35rem, 1.5vw, .9rem); border-bottom: 1px solid #e1e7f0;
    }
    .basket-grid thead th { background: #ebf0f8; color: #354761; text-align: left; }
    .basket-grid thead th:nth-child(1) { width: 21%; }
    .basket-grid thead th:nth-child(2) { width: 23%; text-align: right; }
    .basket-grid tbody th { text-align: left; }
    .basket-grid tbody td:nth-child(2) { text-align: right; }
    .basket-share {
        display: grid; grid-template-columns: minmax(0, 1fr) minmax(3.9rem, max-content);
        gap: .6rem; align-items: center; text-align: right;
    }
    .basket-track { display: block; height: .55rem; background: #e8eef7; border-radius: .25rem; }
    .basket-bar { display: block; height: 100%; background: #2265cd; border-radius: .25rem; }
    @media (max-width: 900px) {
        .st-key-overview-grid [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
        .st-key-overview-grid [data-testid="stColumn"] { flex: 1 1 100%; min-width: 100%; }
    }
    @media (max-width: 720px) {
        .st-key-overview-kpis [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
        .st-key-overview-kpis [data-testid="stColumn"] { flex: 1 1 43%; min-width: 43%; }
        .st-key-overview-kpis [data-testid="stMetricLabel"] {
            min-height: 2.5rem; align-items: flex-start;
        }
    }
</style>
"""

st.set_page_config(page_title=tr("Smart Basket | Analytics"), layout="wide")


CUSTOMER_SOURCES = (CUSTOMERS, ORDERS, ITEMS)


@st.cache_data(show_spinner=False, max_entries=2)
def dashboard_data(versions):
    data = load_research_data()
    if source_versions(SOURCE_FILES) != versions:
        raise ValueError("A dashboard source changed while being read.")
    return data


@st.cache_data(show_spinner=False, max_entries=2)
def customer_data(versions):
    data = load_customer_data()
    if source_versions(CUSTOMER_SOURCES) != versions:
        raise ValueError("A customer source changed while being read.")
    return data


def reset_pair_filters():
    st.session_state["pair_filters_reset"] = True
    for key, value in (("min_pair_count", DEFAULT_MIN_COUNT), ("min_lift", DEFAULT_MIN_LIFT)):
        st.session_state[key] = value
        st.session_state[f"_{key}"] = value


def order_time_axis(monthly):
    return alt.X(
        "month:T", title=None,
        scale=alt.Scale(domain=[
            monthly["month"].min() - timedelta(days=12),
            monthly["month"].max() + timedelta(days=12),
        ]),
        axis=month_axis(labelOverlap="greedy", tickCount=7, labelAngle=0),
    )


def monthly_orders(monthly):
    st.subheader(tr('Monthly orders'))
    peak = monthly.loc[monthly["orders"].idxmax()]
    st.caption(tr("Peak: {orders:,} orders · {month}", orders=peak["orders"], month=month_label(peak["month"])))
    trend = alt.Chart(monthly.assign(month_text=monthly["month"].map(month_label))).encode(
        x=order_time_axis(monthly),
        y=alt.Y("orders:Q", title=tr('Orders'), axis=alt.Axis(title=None, format=",d", tickCount=5)),
        tooltip=[
            alt.Tooltip("month_text:N", title=tr("Month")),
            alt.Tooltip("orders:Q", title=tr('Orders'), format=",d"),
            alt.Tooltip("growth:Q", title=tr('MoM change'), format="+.2%"),
        ],
    )
    show_chart(
        trend.mark_area(color=ACCENT, opacity=0.09)
        + trend.mark_line(color=ACCENT, point=alt.OverlayMarkDef(filled=True, size=36, color=ACCENT)),
        height=208,
    )


def monthly_growth(monthly):
    st.subheader(tr('Monthly order growth'))
    observed = monthly.dropna(subset=["growth"])
    if observed.empty:
        st.info(tr('A growth comparison requires a prior month with at least one order.'))
        return

    last = monthly.iloc[-1]
    comparisons = []
    if last["previous"] > 0:
        comparisons.append(tr("{change:+.2%} month over month", change=last["growth"]))
    if last["year_ago"] > 0:
        comparisons.append(tr("{change:+.2%} year over year", change=last["yoy"]))
    if comparisons:
        st.caption(" · ".join([month_label(last["month"]), *comparisons]))
    growth = alt.Chart(observed.assign(month_text=observed["month"].map(month_label))).mark_bar(size=11, cornerRadiusEnd=2).encode(
        x=order_time_axis(monthly),
        y=alt.Y("growth:Q", title=tr('MoM change'), axis=alt.Axis(title=None, format=".0%", tickCount=5)),
        color=alt.condition("datum.growth >= 0", alt.value(POSITIVE), alt.value(NEGATIVE)),
        tooltip=[
            alt.Tooltip("month_text:N", title=tr("Month")),
            alt.Tooltip("orders:Q", title=tr('Orders'), format=",d"),
            alt.Tooltip("previous:Q", title=tr('Previous month'), format=",d"),
            alt.Tooltip("growth:Q", title=tr('MoM change'), format="+.2%"),
        ],
    )
    baseline = alt.Chart().mark_rule(color=MUTED).encode(y=alt.datum(0))
    show_chart(growth + baseline, height=174)
    arithmetic, geometric = monthly_growth_summary(monthly)
    st.caption(
        tr("Arithmetic mean of {n} defined MoM changes: {rate:+.2%}.", n=len(observed), rate=arithmetic)
    )
    if geometric is not None:
        st.caption(tr("Equivalent monthly growth across {n} intervals: {rate:+.2%}.",
                      n=len(monthly) - 1, rate=geometric))


def order_status(status):
    st.subheader(tr('Order status'))
    st.caption(tr('Count and share of all orders'))
    shares = [number(share, ".2%") if share >= 0.0001 else "<" + number(0.0001, ".2%") for share in status["share"]]
    status = status.assign(
        label=status["status"].str.capitalize().map(tr),
        display=[f"{number(orders, ",d")} · {share}" for orders, share in zip(status["orders"], shares)],
        share_label=shares,
    )
    rows = alt.Chart(status).encode(
        y=alt.Y("label:N", title=None, sort=status["label"].tolist(), axis=alt.Axis(labelLimit=126)),
        tooltip=[
            alt.Tooltip("label:N", title=tr('Status')),
            alt.Tooltip("orders:Q", title=tr('Orders'), format=",d"),
            alt.Tooltip("share_label:N", title=tr('Share of all orders')),
        ],
    )
    bars = rows.mark_bar(size=11, cornerRadiusEnd=2).encode(
        x=alt.X("share:Q", title=None, axis=None, scale=alt.Scale(domain=[0, 1.75])),
        color=alt.condition("datum.status === 'canceled'", alt.value(NEGATIVE), alt.value(ACCENT)),
    )
    counts = rows.mark_text(align="right", dx=-3, fontSize=11).encode(
        x=alt.value("width"), text="display:N",
    )
    show_chart(bars + counts, height=208)


def basket_summary(baskets):
    st.subheader(tr('Basket composition'))
    if baskets.empty:
        st.info(tr('No delivered orders with item lines are available.'))
        return
    total = len(baskets)
    multi = int(baskets["unique_products"].gt(1).sum())
    st.caption(tr("{total:,} delivered orders with item lines", total=total))
    breakdown = pd.DataFrame({
        "group": [tr("One distinct product"), tr("Two or more distinct products")],
        "orders": [total - multi, multi],
    })
    breakdown["share"] = breakdown["orders"] / total
    chart = alt.Chart(breakdown).mark_bar(size=16).encode(
        x=alt.X("share:Q", title=None, axis=None, stack="zero"),
        color=alt.Color(
            "group:N", legend=None,
            scale=alt.Scale(domain=breakdown["group"].tolist(), range=[ACCENT, SECONDARY]),
        ),
        order=alt.Order("share:Q", sort="descending"),
        tooltip=[
            alt.Tooltip("group:N", title=tr('Basket type')),
            alt.Tooltip("orders:Q", title=tr('Delivered baskets'), format=",d"),
            alt.Tooltip("share:Q", title=tr('Share'), format=".2%"),
        ],
    )
    show_chart(chart, height=28)
    st.markdown(
        f"**{number((total - multi) / total, '.2%')}** · {tr('One distinct product')}  \n"
        f"**{number(multi / total, '.2%')}** · {tr('Two or more distinct products')}"
    )
    st.caption(
        tr("{lines:.2f} item lines and {products:.2f} distinct products per delivered basket on average.",
           lines=baskets["units"].mean(), products=baskets["unique_products"].mean())
    )


def business_analytics(monthly, status, baskets, findings):
    counts = status.set_index("status")["orders"]
    total = counts.sum()
    canceled = counts.get("canceled", 0)
    delivered = counts.get("delivered", 0)
    with st.container(key="overview-kpis"):
        for column, (label, value, help_text) in zip(
            st.columns(4),
            (
                ("Total orders", number(total, ",d"), tr("All orders placed in the analysis period.")),
                ("Delivery rate", number(delivered / total, ".2%"), tr("{orders:,} delivered orders divided by all orders.", orders=delivered)),
                ("Cancellation rate", number(canceled / total, ".2%"), tr("{orders:,} canceled orders divided by all orders.", orders=canceled)),
                (
                    "Avg. basket size", tr("{size:.2f} items", size=baskets["units"].mean()) if len(baskets) else "—",
                    tr("Item lines per delivered order with items. Repeated product IDs count as separate lines."),
                ),
            ),
        ):
            column.metric(tr(label), value, help=help_text, border=True)
    st.caption(tr("Order KPIs cover all statuses · {canceled:,} canceled orders · Basket size uses delivered orders with item lines", canceled=canceled))
    executive_findings(findings)
    with st.container(key="overview-grid"):
        left, right = st.columns([1.6, 1], gap="medium")
        with left:
            with st.container(border=True, key="panel-orders"):
                monthly_orders(monthly)
        with right:
            with st.container(border=True, key="panel-status"):
                order_status(status)
        left, right = st.columns([1.6, 1], gap="medium")
        with left:
            with st.container(border=True, key="panel-growth"):
                monthly_growth(monthly)
        with right:
            with st.container(border=True, key="panel-basket"):
                basket_summary(baskets)


def basket_size_distribution(baskets):
    st.subheader(tr('Basket size distribution'))
    if baskets.empty:
        st.info(tr('No delivered orders with item lines are available.'))
        return
    options = {"Distinct products": "unique_products", "Item lines": "units"}
    measure = st.segmented_control(
        tr('Measure basket size by'), list(options),
        default=st.session_state.get("basket_size", "Distinct products"), required=True, format_func=option_labels(options),
        key="_basket_size", on_change=remember_widget, args=("basket_size",),
        help=tr('Item lines count recorded positions in an order. Distinct products count each product ID once.'),
    )
    sizes = basket_distribution(baskets, options[measure])
    summary = ("{count:,} delivered baskets · {average:.2f} distinct products per basket on average"
               if measure == "Distinct products" else
               "{count:,} delivered baskets · {average:.2f} item lines per basket on average")
    st.caption(tr(summary, count=len(baskets), average=baskets[options[measure]].mean()))
    rows = []
    for row in sizes.itertuples():
        rows.append(
            f'<tr><th scope="row">{row.size_label}</th><td>{number(row.orders, ",d")}</td>'
            f'<td><div class="basket-share"><span class="basket-track" aria-hidden="true">'
            f'<span class="basket-bar" style="width:{row.share:.8%}"></span></span>'
            f'<span>{number(row.share, ".2%")}</span></div></td></tr>'
        )
    st.html(
        f'<table class="basket-grid" aria-label="{tr("Basket size distribution. Bars have a 0 to 100 percent scale.")}">'
        f'<thead><tr><th scope="col">{tr("Basket size")}</th><th scope="col">{tr("Baskets")}</th>'
        f'<th scope="col">{tr("Share of delivered baskets")}</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def pair_table(pairs, height="auto", show_ids=False):
    columns = ["category_a", "category_b", "pair_count", "support", "confidence_ab", "confidence_ba", "lift"]
    if "pair" in pairs:
        columns.insert(0, "pair")
    if show_ids:
        columns.extend(["item_a", "item_b"])
    display = pairs[columns].copy()
    for column in ("category_a", "category_b"):
        display[column] = display[column].map(category_label)
    if "pair" in display:
        display["pair"] = display["pair"].map(pair_label)
    percentage_columns = ["support", "confidence_ab", "confidence_ba"]
    display[percentage_columns] = display[percentage_columns] * 100
    st.dataframe(
        display,
        width="stretch",
        height=height,
        hide_index=True,
        column_config={
            "pair": st.column_config.TextColumn(tr('Product Pair'), pinned=True),
            "category_a": tr("Category A"),
            "category_b": tr("Category B"),
            "pair_count": st.column_config.NumberColumn(tr('Pair Count'), format="%,d"),
            "support": st.column_config.NumberColumn(tr('Support'), format="%.4f%%", help=tr('Share of delivered orders containing both.')),
            "confidence_ab": st.column_config.NumberColumn(tr('Conditional share A → B'), format="%.2f%%", help=tr('Share of orders with A that also contain B.')),
            "confidence_ba": st.column_config.NumberColumn(tr('Conditional share B → A'), format="%.2f%%", help=tr('Share of orders with B that also contain A.')),
            "lift": st.column_config.NumberColumn(tr('Lift'), format="%.3f×", help=tr('Observed co-purchase rate divided by the rate expected under independence.')),
            "item_a": tr("Product ID A"),
            "item_b": tr("Product ID B"),
        },
    )


def market_basket(product_pairs, category_pairs, delivered_count):
    st.header(tr('Associations'))
    st.caption(
        tr("{count:,} delivered orders. Each product pair represents two distinct Olist IDs. "
           "Pair numbers stay fixed when filters change.", count=delivered_count)
    )
    if not delivered_count:
        st.info(tr('No delivered orders are available for association analysis.'))
        return
    level_options = ["Products", "Categories"]
    level = st.radio(
        tr('Association level'), level_options, horizontal=True, format_func=option_labels(level_options), key="_pair_level",
        index=level_options.index(st.session_state.get("pair_level", "Products")),
        on_change=remember_widget, args=("pair_level",),
    )
    view_options = ["All observed pairs", "Cross-sell candidates"]
    view = st.radio(
        tr('Pair scope'), view_options, horizontal=True,
        format_func=option_labels(view_options, lambda value: tr("Full-period descriptive screen")
                                 if value == view_options[1] else tr(value)), key="_pair_scope",
        index=view_options.index(st.session_state.get("pair_scope", "All observed pairs")),
        on_change=remember_widget, args=("pair_scope",),
    )
    all_pairs = product_pairs if level == "Products" else category_pairs
    scoped = cross_selling_candidates(all_pairs) if view == "Cross-sell candidates" else all_pairs
    if view == "Cross-sell candidates":
        st.caption(
            tr("Screen: at least {shared} shared orders, {marginal} orders with each side, and Lift > 1. "
               "See Evidence for the separate holdout study.", shared=MIN_SHARED, marginal=MIN_MARGINAL)
        )
    filters = st.columns([1, 1, 0.7], vertical_alignment="bottom")
    resetting = st.session_state.pop("pair_filters_reset", False)
    count_default = "min" if resetting else st.session_state.get("min_pair_count", DEFAULT_MIN_COUNT)
    lift_default = "min" if resetting else st.session_state.get("min_lift", DEFAULT_MIN_LIFT)
    min_count = filters[0].number_input(
        tr('Minimum Pair Count'), min_value=1, value=count_default,
        key="_min_pair_count", on_change=remember_widget, args=("min_pair_count",),
        help=tr('Minimum distinct delivered orders containing both sides. Set to 1 to include single observations.'),
    )
    min_lift = filters[1].number_input(
        tr('Minimum Lift'), min_value=0.0, value=lift_default, step=0.1,
        key="_min_lift", on_change=remember_widget, args=("min_lift",),
        help=tr('Ratio to expected co-purchase rate. 1 is independence. The threshold is inclusive.'),
    )
    filtered = filter_pairs(scoped, min_count, min_lift)
    count_matches = scoped["pair_count"].ge(min_count).sum()
    excluded_by_lift = count_matches - len(filtered)
    lift_note = (
        tr("Lift removed {count:,} after the count filter.", count=excluded_by_lift) if excluded_by_lift else
        tr("Every pair meeting the count threshold also passes the Lift threshold.") if count_matches else ""
    )
    st.caption(tr("{matching:,} of {total:,} pairs match · {level}.",
                  matching=len(filtered), total=len(scoped), level=tr(level)) + (f" {lift_note}" if lift_note else ""))
    filters[2].button(
        tr('Reset thresholds'), on_click=reset_pair_filters,
        disabled=min_count == DEFAULT_MIN_COUNT and min_lift == DEFAULT_MIN_LIFT,
    )

    if filtered.empty:
        st.info(tr('No pairs meet these criteria. Lower a threshold or switch to all observed pairs.'))
    else:
        association_ranking(filtered, level)
        st.subheader(tr('Association details'))
        show_ids = level == "Products" and st.checkbox(
            tr('Show full product IDs'), value=st.session_state.get("show_ids", False),
            key="_show_ids", on_change=remember_widget, args=("show_ids",),
        )
        pair_table(filtered, height=min(365, 36 * (len(filtered) + 1) + 5), show_ids=show_ids)
        if view == "Cross-sell candidates":
            eligible = len(pilot_candidates(filtered))
            st.caption(tr("{eligible:,} of the matching candidates also have at least two shared orders in each year segment.",
                          eligible=eligible))

    with st.expander(tr('How to read association metrics'), key='association_definitions'):
        st.markdown(
            tr('Pair Count counts delivered orders with both sides. Support divides this count by all delivered orders. Confidence divides by orders containing the first side in the indicated direction. Lift divides directional confidence by the target’s base rate. Above 1 means more often than expected under independence, around 1 means near independence, and below 1 means less often. Low counts make these estimates unstable.')
        )

    frequency_panel = st.expander(
        tr('Pair frequency distribution · before thresholds'), key="frequency_panel", on_change="rerun"
    )
    if frequency_panel.open:
        render_pair_frequency(frequency_panel, all_pairs, level)


def association_ranking(filtered, level):
    st.subheader(tr('Top 10 by joint orders'))
    top = filtered.head(10).copy()
    for column in ("category_a", "category_b"):
        top[column] = top[column].map(category_label)
    categories = top["category_a"] + " / " + top["category_b"]
    if level == "Products":
        top["pair"] = top["pair"].map(pair_label)
        categories = top["category_a"].where(top["category_a"].eq(top["category_b"]), categories)
        top["label"] = top["pair"] + " · " + categories
    else:
        top["label"] = categories
    tooltip = [
        alt.Tooltip("category_a:N", title=tr('Category A')),
        alt.Tooltip("category_b:N", title=tr('Category B')),
        alt.Tooltip("pair_count:Q", title=tr('Shared delivered orders'), format=",d"),
        alt.Tooltip("support:Q", title=tr('Support'), format=".4%"),
        alt.Tooltip("confidence_ab:Q", title=tr('Conditional share A → B'), format=".2%"),
        alt.Tooltip("confidence_ba:Q", title=tr('Conditional share B → A'), format=".2%"),
        alt.Tooltip("lift:Q", title=tr('Lift'), format=".3f"),
    ]
    if level == "Products":
        for side in ("a", "b"):
            top[f"id_prefix_{side}"] = top[f"item_{side}"].str[:8]
        tooltip.extend([
            alt.Tooltip("pair:N", title=tr('Product pair')),
            alt.Tooltip("id_prefix_a:N", title=tr('Product A ID prefix')),
            alt.Tooltip("id_prefix_b:N", title=tr('Product B ID prefix')),
        ])
    chart = alt.Chart(top).encode(
        y=alt.Y("label:N", title=None, sort=top["label"].tolist(), axis=alt.Axis(labelLimit=128)),
        x=alt.X("pair_count:Q", title=tr('Joint orders'), axis=alt.Axis(tickMinStep=1, tickCount=5),
                scale=alt.Scale(domainMax=top["pair_count"].max() * 1.35)),
        tooltip=tooltip,
    )
    counts = chart.mark_text(align="left", dx=4).encode(text=alt.Text("pair_count:Q", format=",d"))
    show_chart(chart.mark_bar(color=ACCENT, cornerRadiusEnd=3) + counts, height=max(75, 29 * len(top)))


def render_pair_frequency(panel, product_pairs, level):
    with panel:
        if product_pairs.empty:
            st.info(tr('No pair frequencies are available for this period.'))
            return
        singleton_share = product_pairs["pair_count"].eq(1).mean()
        st.caption(
            tr("{share:.2%} of product pairs appeared in a single delivered order. The chart includes all pairs before filters."
               if level == "Products" else
               "{share:.2%} of category pairs appeared in a single delivered order. The chart includes all pairs before filters.",
               share=singleton_share)
        )
        frequency = (
            product_pairs["pair_count"].value_counts()
            .rename_axis("pair_count").reset_index(name="number_of_pairs")
        )
        show_chart(
            alt.Chart(frequency).mark_circle(color=SECONDARY, size=105)
            .encode(
                x=alt.X("pair_count:O", title=tr('Orders containing a pair'), sort="ascending"),
                y=alt.Y("number_of_pairs:Q", title=tr('Number of pairs (log scale)'), scale=alt.Scale(type="log")),
                tooltip=[
                    alt.Tooltip("pair_count:O", title=tr('Orders per pair')),
                    alt.Tooltip("number_of_pairs:Q", title=tr('Number of pairs'), format=",d"),
                ],
            ),
            height=205,
        )

st.html(LAYOUT)
restore_language = "rendered_language" not in st.session_state and "lang" not in st.query_params
# A restored value is already set by the component callback.
language_default = None if st.session_state.pop("restored_language", False) else "en"
with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center",
                  key="dashboard-heading"):
    st.title("Smart Basket")
    st.segmented_control(tr("Dashboard language"), LANGUAGES, default=language_default, required=True,
                         format_func=str.upper, key="lang", label_visibility="collapsed", bind="query-params")
with st.container(key="language-preference"):
    remember_language(restore_language)
st.caption(tr("Olist e-commerce research · {start} to {end}",
              start=date_label(START), end=date_label(END - timedelta(days=1))))
try:
    with st.spinner(tr("Calculating order and basket metrics…")):
        data = dashboard_data(source_versions(SOURCE_FILES))
except (OSError, ValueError):
    LOGGER.exception("Dashboard data could not be loaded")
    st.error(tr("Dashboard data could not be loaded. Check the Olist source files."))
    st.stop()

# Native tabs use their labels as values. Reapply the active tab using the new labels.
previous_language = st.session_state.get("rendered_language", language())
if previous_language != language():
    current = st.session_state.get("active_section")
    for section in SECTIONS:
        if current in (section, RU[section]):
            st.session_state["active_section"] = tr(section)
            break
    if "frequency_panel" in st.session_state:
        frequency_open = st.session_state["frequency_panel"]
        st.session_state["frequency_panel"] = frequency_open
st.session_state["rendered_language"] = language()
overview, sales, customers, associations, insights, evidence = st.tabs(
    list(map(tr, SECTIONS)), key="active_section", on_change="rerun",
)
if overview.open:
    with overview:
        st.markdown(tr('**Research question** · How did Olist perform, and where should the business test improvements first?'))
        business_analytics(data.monthly, data.status, data.baskets, make_findings(data))
if sales.open:
    with sales:
        sales_view(data)
if customers.open:
    with customers:
        try:
            cohort_data = customer_data(source_versions(CUSTOMER_SOURCES))
        except (OSError, ValueError):
            LOGGER.exception("Customer cohort data could not be loaded")
            st.error(tr("Customer cohort data could not be loaded. Check the Olist source files."))
        else:
            customer_view(cohort_data)
if associations.open:
    with associations:
        market_basket(data.product_pairs, data.category_pairs, data.delivered_count)
        st.divider()
        basket_size_distribution(data.baskets)
if insights.open:
    with insights:
        recommendations_view(data, make_findings(data))
if evidence.open:
    with evidence:
        evidence_view(data)
