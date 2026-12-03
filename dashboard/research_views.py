from dataclasses import dataclass

import altair as alt
import pandas as pd
import streamlit as st

from basket_data import (
    MIN_MARGINAL, MIN_SHARED, REVIEW_PHASES, basket_distribution, cross_selling_candidates,
    delivery_review_phases, delivery_summary,
    pilot_candidates, recommendation_directions,
)
from i18n import (
    category_label, direction_label, month_axis, month_label, number, option_labels, pair_label,
    selectbox_key, tr,
)
from ui import ACCENT, NEGATIVE, remember_widget, show_chart


TOPICS = ["Order demand", "Sales concentration", "Basket composition", "Cross-selling", "Delivery & reviews"]
EVIDENCE_TAB = "Evidence & Methodology"


@dataclass
class Finding:
    topic: str
    title: str
    evidence: str
    implication: str
    action: str
    validation: str


def make_findings(data):
    peak = data.monthly.loc[data.monthly["orders"].idxmax()]
    findings = [
        Finding(TOPICS[0], tr("{month} was the busiest month", month=month_label(peak["month"])),
                tr("{peak:,} orders at the peak across {total:,} orders and 20 months.",
                   peak=peak["orders"], total=data.monthly["orders"].sum()),
                tr('A high-volume month gives operations a stress-test scenario. The series contains one full calendar year.'),
                tr('Plan capacity for high-volume weeks using a daily order forecast and seller-level backlog.'),
                tr('Back-test against a trailing-average forecast. Compare weighted absolute forecast error, backlog days and cancellation rate on held-out peak weeks.')),
    ]
    if not data.categories.empty:
        leader = data.categories.iloc[0]
        top_share = data.categories.head(5)["share"].sum()
        findings.append(
            Finding(TOPICS[1], tr("The top five categories account for {share:.1%} of merchandise value", share=top_share),
                    tr("{category} leads at R$ {value:,.2f} ({share:.2%} of delivered merchandise value).",
                       category=category_label(leader["category"]), value=leader["value"], share=leader["share"]),
                    tr('Merchandise value is spread across categories. Concentration can guide stock and assortment reviews.'),
                    tr('Review availability for high-value products in the five leading categories before committing budget.'),
                    tr('Compare availability, stockout rate and delivered merchandise value against matched categories. Use margin and stock data before making commercial decisions.')),
        )
    if not data.baskets.empty:
        multi = int(data.baskets["unique_products"].gt(1).sum())
        findings.append(
            Finding(TOPICS[2], tr("{share:.2%} of delivered baskets contain multiple products", share=multi / len(data.baskets)),
                    tr("{multi:,} of {total:,} delivered orders with item lines contain at least two distinct IDs.",
                       multi=multi, total=len(data.baskets)),
                    tr('The historical rate gives a baseline for basket-building experiments. Purchase records leave cart intent unobserved.'),
                    tr('Test a relevant add-on after an eligible item is added to cart.'),
                    tr('Randomize eligible users to current cart or one recommendation. Measure multi-product order rate and merchandise value per eligible session. Guardrails: checkout conversion and cancellation rate.')),
        )
    rules = data.temporal_rules
    if not rules.empty:
        findings.append(
            Finding(TOPICS[3], tr("Cross-sell rules were checked on later orders"),
                    tr("{passed} of {total} rules selected in 2017 met the adjusted statistical threshold in Jan–Aug 2018.",
                       passed=int(rules["replicated"].sum()), total=len(rules)),
                    tr("The holdout measures co-purchase association. Paired products can have sparse reach, and the result does not measure incremental sales."),
                    tr("Check product compatibility, available stock and current eligible traffic before choosing a cart test."),
                    tr('Randomize by eligible customer. Primary KPI: target attach rate. Secondary: merchandise value per eligible session. Guardrails: checkout conversion and cancellations. Pre-size the test using eligible traffic.')),
        )
    phases = delivery_review_phases(data.experience)
    post = phases.loc[phases["review_phase"].eq(REVIEW_PHASES[1])].set_index("timing")
    if {"Late", "On time or early"}.issubset(post.index) and post.loc[["Late", "On time or early"], "reviews"].gt(0).all():
        late, on_time = post.loc["Late"], post.loc["On time or early"]
        # Compare exact fractions, even when the displayed percentages round to the same value.
        late_cross = int(late["low_reviews"]) * int(on_time["reviews"])
        on_time_cross = int(on_time["low_reviews"]) * int(late["reviews"])
        if late_cross > on_time_cross:
            title = tr("Low scores were more common at or after receipt for late orders")
        elif late_cross < on_time_cross:
            title = tr("Low scores were more common at or after receipt for orders on time or early")
        else:
            title = tr("Low-score shares were equal at or after receipt")
        findings.append(
            Finding(TOPICS[4], title,
                    tr("At or after receipt: {late_low:,}/{late_total:,} ({late_share:.2%}) for late orders and "
                       "{on_low:,}/{on_total:,} ({on_share:.2%}) for orders on time or early.",
                       late_low=int(late["low_reviews"]), late_total=int(late["reviews"]), late_share=late["low_share"],
                       on_low=int(on_time["low_reviews"]), on_total=int(on_time["reviews"]), on_share=on_time["low_share"]),
                    tr("Post-receipt review coverage was {late:.2%} for late orders and {on_time:.2%} for orders on time or early. "
                       "The comparison describes these respondents. Seller, region, product mix and review timing can influence the association.",
                       late=late["review_coverage"], on_time=on_time["review_coverage"]),
                    tr('Pilot proactive delay alerts and escalation for orders forecast to miss their promised date.'),
                    tr('Randomize all eligible orders before delivery. Compare support contacts and cancellations over a fixed horizon. Report review response and score by receipt phase as secondary outcomes.')),
        )
    return findings


def open_evidence(topic):
    st.session_state["active_section"] = tr(EVIDENCE_TAB)
    st.session_state["evidence_topic"] = topic


def executive_findings(findings):
    st.subheader(tr('What the evidence supports'))
    topics = {finding.topic for finding in findings}
    if {TOPICS[3], TOPICS[4]}.issubset(topics):
        st.caption(tr('Start with an evaluation of delay alerts. Explore cross-sell once current traffic and stock are confirmed.'))
    order = [TOPICS[4], TOPICS[0], TOPICS[1], TOPICS[2], TOPICS[3]]
    findings = sorted(findings, key=lambda finding: order.index(finding.topic))
    for index in range(0, len(findings), 2):
        row = findings[index:index + 2]
        columns = st.columns(2, border=True) if len(row) == 2 else [st.container(border=True)]
        for column, finding in zip(columns, row):
            with column:
                st.markdown(f"**{finding.title}**")
                st.caption(finding.evidence)
                st.button(
                    tr('View evidence'), key=f"overview-{finding.topic}", help=tr("Open {topic} evidence", topic=tr(finding.topic)),
                    on_click=open_evidence, args=(finding.topic,),
                )


def recommendations_view(data, findings):
    st.header(tr('Recommendations'))
    st.caption(tr('Priorities combine evidence strength and implementation feasibility. Proposed tests · Impact not yet measured.'))
    priority = [TOPICS[4], TOPICS[0], TOPICS[2], TOPICS[3], TOPICS[1]]
    lookup = {finding.topic: finding for finding in findings}
    feasibility = {
        TOPICS[4]: "Medium · needs delivery-risk triggers",
        TOPICS[3]: "Medium · depends on category traffic and stock",
        TOPICS[2]: "Medium · can share instrumentation with the cross-sell pilot",
        TOPICS[0]: "High · back-test before operational changes",
        TOPICS[1]: "High for diagnosis · commercial decisions need stock and margin",
    }
    for rank, topic in enumerate((topic for topic in priority if topic in lookup), 1):
        finding = lookup[topic]
        with st.container(border=True):
            st.subheader(f"{rank}. {finding.title}")
            st.caption(tr(feasibility[topic]))
            sections = [
                (tr("Evidence"), finding.evidence), (tr("Implication"), finding.implication),
                (tr("Action"), finding.action), (tr("Proposed test and KPIs"), finding.validation),
            ]
            st.markdown("\n\n".join(f"**{label}** · {body}" for label, body in sections))
            st.button(tr('View evidence'), key=f"action-{topic}", on_click=open_evidence, args=(topic,))
    st.subheader(tr("Rules for commercial evaluation"))
    rules = data.temporal_rules
    pilots = rules.loc[rules["replicated"]] if not rules.empty else rules
    st.caption(tr("Statistical replication is an input to commercial assessment. Check current reach, compatibility and stock before randomizing eligible customers."))
    if pilots.empty:
        st.info(tr("No rule met the adjusted threshold in the holdout."))
    for row in pilots.itertuples():
        with st.expander(f"{direction_label(row.source)} → {direction_label(row.target)}",
                         key=f"pilot-{row.source_id}-{row.target_id}"):
            st.write(tr("Holdout: {shared} shared orders among {source} source orders. Adjusted p = {p:.5f}.",
                        shared=row.holdout_shared, source=row.holdout_source, p=row.p_adjusted))
            st.write(tr("Test one recommendation for carts containing the source and lacking the target. The control keeps the current cart experience."))
            st.write(tr("Measure target attach rate and merchandise value per eligible session. Check checkout conversion, cancellations "
                        "and returns where available. Low exposure can make a standalone pilot impractical."))
            st.code(f"{tr('Source')} {row.source_id}\n{tr('Target')} {row.target_id}", language=None)
    st.button(tr('View the full candidate evidence'), key="pilot-evidence", on_click=open_evidence, args=(TOPICS[3],))


def table(frame, formats=None, height="auto", *, pinned=None, lazy=None):
    config = {key: tr(key) for key in frame.columns}
    config.update({
        key: st.column_config.NumberColumn(tr(key), format=value)
        for key, value in (formats or {}).items()
    })
    if pinned:
        config[pinned] = st.column_config.TextColumn(tr(pinned), pinned=True)
    st.dataframe(frame, hide_index=True, width="stretch", height=height, column_config=config, lazy=lazy)


def sales_view(data):
    st.header(tr('Sales & category performance'))
    st.caption(tr('Merchandise value is the sum of item prices on delivered orders, in BRL. It excludes freight and uses purchase month.'))
    if data.products.empty:
        st.info(tr('No delivered item lines are available for sales analysis.'))
        return
    total = data.sales["value_cents"].sum()
    order_count = data.sales["orders"].sum()
    for column, label, value in zip(
        st.columns(3), ["Delivered merchandise value", "Merchandise value per basket", "Top 10 product share"],
        [f"R$ {number(total / 100, ',.2f')}", f"R$ {number(total / order_count / 100, ',.2f')}",
         number(data.products.head(10)["share"].sum(), ".2%")],
    ):
        column.metric(tr(label), value, border=True)
    choices = ["Merchandise value", "Delivered orders with items"]
    measure = st.radio(tr('Monthly metric'), choices, horizontal=True, format_func=option_labels(choices), key="_sales_measure",
                       index=choices.index(st.session_state.get("sales_measure", choices[0])),
                       on_change=remember_widget, args=("sales_measure",))
    value_metric = measure == choices[0]
    metric = "value" if value_metric else "orders"
    measure_label = tr("Merchandise value (BRL)") if value_metric else tr(measure)
    st.caption(measure_label)
    sales_plot = data.sales.assign(month_text=data.sales["month"].map(month_label))
    show_chart(alt.Chart(sales_plot).mark_line(color=ACCENT, point=True).encode(
        x=alt.X("month:T", title=None, axis=month_axis(tickCount=8, labelOverlap="greedy")),
        y=alt.Y(f"{metric}:Q", title=measure_label,
                axis=alt.Axis(title=None, format="~s" if value_metric else ",d")),
        tooltip=[alt.Tooltip("month_text:N", title=tr("Month")),
                 alt.Tooltip(f"{metric}:Q", title=measure_label, format=",.2f" if value_metric else ",d")],
    ), height=220)
    st.caption(tr('The window supports descriptive month comparisons. A longer history is needed to validate recurring seasonality.'))

    st.subheader(tr('Category contributions'))
    top = data.categories.head(10).copy()
    top["category"] = top["category"].map(category_label)
    show_chart(alt.Chart(top).mark_bar(color=ACCENT, cornerRadiusEnd=2).encode(
        y=alt.Y("category:N", title=None, sort=top["category"].tolist(), axis=alt.Axis(labelLimit=128)),
        x=alt.X("share:Q", title=tr('Share of value'),
                axis=alt.Axis(format=".0%", tickCount=6, tickMinStep=0.01)),
        tooltip=[alt.Tooltip("category:N", title=tr('Category')), alt.Tooltip("value:Q", title=tr('Value (BRL)'), format=",.2f"),
                 alt.Tooltip("share:Q", title=tr('Share of total'), format=".2%"),
                 alt.Tooltip("orders:Q", title=tr('Distinct delivered orders'), format=",d")],
    ), height=225)
    contribution_table(data.categories)

    st.subheader(tr('Product contributions'))
    categories = ["All categories", *sorted(data.categories["category"])]
    active = st.session_state.get("sales_category", categories[0])
    category_key = selectbox_key("_sales_category")
    selected = st.selectbox(tr('Product category'), categories, index=categories.index(active) if active in categories else 0,
                            format_func=option_labels(categories, lambda value: tr(value) if value == categories[0] else category_label(value)),
                            placeholder=tr("Choose an option"), key=category_key,
                            on_change=remember_widget, args=("sales_category", category_key))
    products = data.products if selected == "All categories" else data.products.loc[data.products["category"].eq(selected)]
    st.caption(tr("{count:,} product IDs in view. Shares use total delivered merchandise value. Orders can contain "
                  "several products or categories, so the order counts across rows should not be added.", count=len(products)))
    contribution_table(products, products=True)


def contribution_table(frame, *, products=False):
    cols = {"category": "Category", "value": "Merchandise value (BRL)", "share": "Share of total",
            "item_lines": "Item lines", "orders": "Distinct orders"}
    if products:
        cols["product_id"] = "Olist product ID"
    display = frame[list(cols)].rename(columns=cols)
    display["Category"] = display["Category"].map(category_label)
    table(display, {"Merchandise value (BRL)": "%,.2f", "Share of total": "percent",
          "Item lines": "localized", "Distinct orders": "localized"}, height=285, pinned="Category",
          lazy=True if products and len(frame) > 10_000 else None)


def customer_view(data):
    st.header(tr("Customer cohorts"))
    st.caption(tr("Delivered purchases with item lines in complete calendar months. Customers are linked using customer_unique_id."))
    if not data.buyers:
        st.info(tr("There are no eligible purchases in complete months."))
        return
    metrics = (
        ("Unique buyers", number(data.buyers, ",d")),
        ("Repeat buyers", number(data.repeat_buyers, ",d")),
        ("Repeat purchase rate", number(data.repeat_buyers / data.buyers, ".2%")),
    )
    for column, (label, value) in zip(st.columns(3), metrics):
        column.metric(tr(label), value, border=True)
    st.caption(tr("Repeat purchase rate uses buyers with at least two eligible purchases in the displayed window. Follow-up varies by first purchase month."))
    st.subheader(tr("Monthly retention"))
    max_offset = int(data.retention["offset"].max())
    horizon = st.slider(tr("Show months after first purchase"), 0, max_offset, min(6, max_offset),
                        key="retention_horizon") if max_offset else 0
    cells = data.retention.loc[data.retention["offset"].le(horizon)].copy()
    cells["cohort"] = cells["cohort_month"].dt.strftime("%Y-%m")
    cells["period"] = "M" + cells["offset"].astype(str)
    cells["state"] = cells["observed"].map({True: tr("Observed"), False: tr("Outside observation window")})
    grid = alt.Chart(cells).encode(
        x=alt.X("period:O", title=None, sort=cells["period"].drop_duplicates().tolist(),
                axis=alt.Axis(labelAngle=0, labelOverlap="greedy")),
        y=alt.Y("cohort:O", title=None, sort="ascending", axis=alt.Axis(labelOverlap=False)),
        tooltip=[alt.Tooltip("cohort:O", title=tr("First purchase month")),
                 alt.Tooltip("period:O", title=tr("Cohort month index")),
                 alt.Tooltip("cohort_size:Q", title=tr("Cohort buyers"), format=",d"),
                 alt.Tooltip("buyers:Q", title=tr("Active buyers"), format=",d"),
                 alt.Tooltip("retention:Q", title=tr("Retention"), format=".2%"),
                 alt.Tooltip("state:N", title=tr("Observation"))],
    )
    missing = grid.mark_rect(color="#E1E7F0", stroke="#FFFFFF", strokeWidth=0.8)
    observed = grid.transform_filter("isValid(datum.retention)").mark_rect(stroke="#FFFFFF", strokeWidth=0.8).encode(
        color=alt.Color("retention:Q", title=tr("Retention"),
                        scale=alt.Scale(domain=[0, 1], type="pow", exponent=0.35, scheme="blues"),
                        legend=alt.Legend(orient="top", format=".0%", values=[0, 0.01, 0.1, 1], gradientLength=158))
    )
    show_chart(missing + observed, height=420)
    st.caption(tr("M0 is the first observed purchase month. Each cell divides active buyers by the original cohort size. Grey cells have no follow-up or no cohort."))
    st.caption(tr("The color scale expands small percentages. Hover for exact values."))
    with st.expander(tr("Retention data")):
        matrix = cells.pivot(index="cohort", columns="period", values="retention").reindex(
            columns=cells["period"].drop_duplicates().tolist()
        ).reset_index().rename(columns={"cohort": "First purchase month"})
        table(matrix, {c: "percent" for c in matrix.columns[1:]}, pinned="First purchase month", height=350)
    st.subheader(tr("First and repeat purchases"))
    monthly = data.monthly.copy()
    monthly["month"] = monthly["month"].dt.strftime("%Y-%m")
    monthly.columns = ["Purchase month", "Active buyers", "New buyers", "Returning buyers"]
    table(monthly, {c: "localized" for c in monthly.columns[1:]}, height=280, pinned="Purchase month")
    display = data.order_value.assign(
        purchase_type=data.order_value["purchase_type"].map(tr),
        merchandise_cents=data.order_value["merchandise_cents"] / 100,
    )
    display.columns = ["Purchase type", "Orders", "Merchandise value (BRL)", "Average order value (BRL)"]
    table(display, {"Orders": "localized", "Merchandise value (BRL)": "%,.2f", "Average order value (BRL)": "%,.2f"})
    st.caption(tr("Returning buyers purchased before the month. Repeat orders also include a second purchase in the same month. Earlier purchases in the extract inform the first observed purchase date."))


def temporal_evidence(rules):
    st.subheader(tr("Out-of-time rule validation"))
    st.caption(tr("Rule selection and direction use 2017 orders. The retrospective holdout uses Jan–Aug 2018. Fisher tests for positive association use Holm correction across both rule levels."))
    if rules.empty:
        st.info(tr("No rules qualified in the discovery period."))
        return
    identity = {"level": "Association level", "source": "Source", "target": "Target"}
    mappings = (
        ("Discovery · 2017", {
            "discovery_orders": "Delivered orders", "discovery_source": "Source orders",
            "discovery_target": "Target orders", "discovery_shared": "Shared orders",
            "discovery_confidence": "Conditional share", "discovery_low": "95% CI lower",
            "discovery_high": "95% CI upper", "discovery_lift": "Lift",
        }),
        ("Holdout · Jan–Aug 2018", {
            "holdout_orders": "Delivered orders", "holdout_source": "Source orders",
            "holdout_target": "Target orders", "holdout_shared": "Shared orders",
            "holdout_confidence": "Conditional share", "holdout_low": "95% CI lower",
            "holdout_high": "95% CI upper", "holdout_base": "Target base rate",
            "holdout_lift": "Lift", "confidence_delta": "Change from discovery",
            "p_value": "Fisher p", "p_adjusted": "Holm p", "replicated": "Replicated",
        }),
    )
    for heading, columns in mappings:
        st.markdown(f"**{tr(heading)}**")
        fields = identity | columns
        display = rules[list(fields)].rename(columns=fields).copy()
        display["Association level"] = display["Association level"].map(tr)
        for name in ("Source", "Target"):
            display[name] = display[name].map(direction_label)
        formats = {key: "percent" for key in
                   ("Conditional share", "95% CI lower", "95% CI upper", "Target base rate", "Change from discovery")
                   if key in display}
        formats.update({key: "%.5f" for key in ("Fisher p", "Holm p") if key in display})
        formats["Lift"] = "%.3f×"
        table(display, formats, pinned="Source")
    st.caption(tr("Wilson intervals are descriptive and unadjusted. The historical extract was previously explored. Confirm the association on fresh data and assess live traffic and stock."))


def pair_evidence(pairs, *, products=False):
    candidates = recommendation_directions(cross_selling_candidates(pairs), products=products)
    if candidates.empty:
        st.info(tr('No pairs meet the screening criteria.'))
        return
    candidates["pilot"] = candidates.index.isin(pilot_candidates(pairs).index)
    cols = {"source": "Source", "target": "Target", "pair_count": "Shared orders", "support": "Support",
            "confidence": "Confidence →", "reverse_confidence": "Confidence ←", "lift": "Lift",
            "pilot": "Pilot screen"}
    if products:
        cols = {"pair": "Pair", **cols}
    mapped = candidates[list(cols)].rename(columns=cols)
    mapped["Support"] *= 100
    for column in ("Source", "Target"):
        mapped[column] = mapped[column].map(direction_label)
    if products:
        mapped["Pair"] = mapped["Pair"].map(pair_label)
    table(mapped, {"Support": "%.4f%%", "Confidence →": "percent", "Confidence ←": "percent", "Lift": "%.3f×"},
          pinned="Pair" if products else "Source")
    with st.expander(tr('Product denominators, year split and full IDs') if products else tr('Category denominators and year split'),
                     key="product-denominators" if products else "category-denominators"):
        detail = {"source_orders": "Source orders", "target_orders": "Target orders",
                  "shared_2017": "2017 shared", "shared_2018": "Jan–Aug 2018 shared"}
        if products:
            detail = {"pair": "Pair", **detail, "source_id": "Full source ID", "target_id": "Full target ID"}
        display = candidates[list(detail)].rename(columns=detail)
        if products:
            display["Pair"] = display["Pair"].map(pair_label)
        table(display, pinned="Pair" if products else None)


def evidence_view(data):
    st.header(tr('Evidence & methodology'))
    topic_key = selectbox_key("_evidence_topic")
    topic = st.selectbox(tr('Evidence topic'), TOPICS, index=TOPICS.index(st.session_state.get("evidence_topic", TOPICS[0])),
                         format_func=option_labels(TOPICS), placeholder=tr("Choose an option"),
                         key=topic_key, on_change=remember_widget, args=("evidence_topic", topic_key))
    finding = next((f for f in make_findings(data) if f.topic == topic), None)
    if finding:
        st.markdown(f"**{finding.title}**")
        st.write(finding.evidence)
    st.caption(tr('Purchase cohort · 2017-01-01 inclusive to 2018-09-01 exclusive. The same purchase-date filter applies to all views.'))
    if topic == TOPICS[0]:
        demand = data.monthly[["month", "orders", "previous", "growth", "year_ago", "yoy"]].copy()
        demand["month"] = demand["month"].dt.strftime("%Y-%m")
        demand.columns = ["Purchase month", "Orders", "Prior month orders", "MoM", "Prior year orders", "YoY"]
        table(demand, {"Orders": "localized", "Prior month orders": "localized", "MoM": "percent",
                       "Prior year orders": "localized", "YoY": "percent"}, height=380)
        st.caption(tr('Orders of all statuses. Sources · olist_orders_dataset.csv · SQL exports 11, 12, 20 and 21.'))
        status = data.status.assign(status=data.status["status"].str.capitalize().map(tr))
        table(status.rename(columns={"status": "Status", "orders": "Orders", "share": "Share"}),
              {"Orders": "localized", "Share": "percent"})
    elif topic == TOPICS[1]:
        contribution_table(data.categories)
        st.caption(tr('Each item line contributes its price once. Unclassified items stay in total merchandise value. Sources · Olist orders, order_items, products and category translation CSVs · export 49 and dashboard_validation.sql.'))
    elif topic == TOPICS[2]:
        st.caption(tr("{baskets:,} of {delivered:,} delivered orders contain item lines.",
                      baskets=len(data.baskets), delivered=data.delivered_count))
        for heading, measure in [("Distinct products", "unique_products"), ("Item lines", "units")]:
            st.subheader(tr(heading))
            table(basket_distribution(data.baskets, measure)[["size_label", "orders", "share"]]
                  .rename(columns={"size_label": "Bin", "orders": "Delivered orders", "share": "Share"}),
                  {"Share": "percent", "Delivered orders": "localized"})
        st.caption(tr('One basket per delivered order with item lines. Repeated product IDs count once for distinct products. Sources · Olist orders and order_items CSVs · exports 39, 47 and 49.'))
    elif topic == TOPICS[3]:
        st.caption(
            tr("Eligibility starts at {shared} co-purchases and {marginal} orders on each side, with Lift > 1. "
               "Pilot screen adds two joint orders in each segment. The segments have unequal lengths, so counts reflect "
               "visibility across time rather than a seasonal comparison. Direction is chosen by the higher conditional purchase rate.",
               shared=MIN_SHARED, marginal=MIN_MARGINAL)
        )
        temporal_evidence(data.temporal_rules)
        with st.expander(tr("Full-period descriptive screen")):
            st.subheader(tr('Category candidates'))
            pair_evidence(data.category_pairs)
            st.subheader(tr('Product candidates'))
            pair_evidence(data.product_pairs, products=True)
            st.caption(tr('Support uses all delivered orders. Both confidence directions use the first side as denominator. Sources · Olist orders, items, products and translation CSVs · exports 33–35, 41, 44 and dashboard_validation.sql.'))
    else:
        st.subheader(tr("All reviewed orders by delivery timing"))
        exp = delivery_summary(data.experience)
        cols = {"timing": "Timing", "orders": "Delivered orders", "reviews": "Reviewed orders", "low_reviews": "Scores 1–2",
                "low_share": "Low-score share", "review_coverage": "Review coverage",
                "average_score": "Mean score", "median_days": "Median delivery days"}
        display = exp[list(cols)].rename(columns=cols)
        display["Timing"] = display["Timing"].map(tr)
        table(display,
              {"Low-score share": "percent", "Review coverage": "percent", "Mean score": "%.2f",
               "Median delivery days": "%.2f"}, pinned="Timing")
        reviewed = exp.loc[exp["reviews"].gt(0) & exp["timing"].ne("Timing unavailable")]
        if not reviewed.empty:
            reviewed = reviewed.assign(timing_label=reviewed["timing"].map(tr))
            show_chart(alt.Chart(reviewed).mark_bar(size=22, cornerRadiusEnd=2).encode(
                y=alt.Y("timing_label:N", title=tr("Timing"), sort=reviewed["timing_label"].tolist(),
                        axis=alt.Axis(title=None, labelLimit=108, labelPadding=8, labelOverlap=False),
                        scale=alt.Scale(paddingInner=0.45, paddingOuter=0.25)),
                x=alt.X("low_share:Q", title=tr("Low-score share"),
                        axis=alt.Axis(format=".0%", values=[0, 0.25, 0.5, 0.75, 1],
                                      title=tr("Share scoring 1–2")),
                        scale=alt.Scale(domain=[0, 1])),
                color=alt.condition("datum.timing === 'Late'", alt.value(NEGATIVE), alt.value(ACCENT)),
                tooltip=[
                    alt.Tooltip("timing_label:N", title=tr("Timing")),
                    alt.Tooltip("reviews:Q", title=tr("Reviewed orders"), format=",d"),
                    alt.Tooltip("low_reviews:Q", title=tr("Scores 1–2"), format=",d"),
                    alt.Tooltip("low_share:Q", title=tr("Low-score share"), format=".2%"),
                ],
            ), height=170)
        st.subheader(tr("Reviews by receipt phase"))
        phases = delivery_review_phases(data.experience)
        phases["timing"] = phases["timing"].map(tr)
        phases["review_phase"] = phases["review_phase"].map(tr)
        phase_cols = {
            "timing": "Timing", "review_phase": "Receipt phase", "orders": "Delivered orders",
            "phase_orders": "Orders in phase", "reviews": "Reviewed orders", "low_reviews": "Scores 1–2",
            "low_share": "Low-score share", "review_coverage": "Review coverage",
        }
        table(phases[list(phase_cols)].rename(columns=phase_cols), {
            "Low-score share": "percent", "Review coverage": "percent",
        }, pinned="Timing")
        st.caption(tr("Each order contributes its latest valid response. Coverage divides the number of responses in a phase by all delivered orders in that timing group. Low-score shares divide by responses in the phase."))
        st.caption(tr("These groups can differ in who responds and when. The timing comparison is observational."))

    with st.expander(tr('Objectives and outcomes'), key='research-objectives'):
        objectives = [
            ("Sales performance", "Partially completed", "Monthly orders and delivered merchandise value reconciled. Recurring seasonality needs more years."),
            ("Category/product contributions", "Completed" if len(data.products) else "Not completed", "Item price shares reconcile to the delivered total. Profit and availability need additional data."),
            ("Basket behavior", "Completed" if len(data.baskets) else "Not completed", "One basket per delivered order with lines. Distinct-product and item-line bins reconcile."),
            ("Market basket associations", "Completed" if len(data.product_pairs) else "Not completed", "Canonical pairs, both confidence directions, support and lift from distinct delivered orders."),
            ("Cross-selling", "Partially completed" if len(pilot_candidates(data.product_pairs)) else "Not completed", "Historical candidates are screened. Commercial feasibility and incremental impact need a live experiment."),
            ("Customer experience", "Completed" if data.experience["review_score"].count() else "Not completed", "Delivery and cancellation counts plus matched reviews. Observational evidence with response bias."),
            ("Business recommendations", "Not validated", "Actions have test designs and KPIs. Impact requires running the proposed tests."),
        ]
        table(pd.DataFrame([tuple(map(tr, row)) for row in objectives], columns=["Objective", "Status", "Evidence and remaining work"]))

    with st.expander(tr('Data quality and exclusions'), key='research-data-quality'):
        checks = [
            ("Orders outside the period", "Excluded", "orders_outside_period"),
            ("Item rows missing an order", "Checked", "item_rows_without_order"),
            ("Item rows missing a catalog product", "Checked", "item_rows_without_catalog_product"),
            ("Delivered orders missing item lines", "Excluded from basket-size cohort", "delivered_orders_without_item_lines"),
            ("Delivered item lines without category", "Included as Uncategorized in sales", "delivered_item_lines_missing_category"),
            ("Delivered item lines missing a catalog product", "Included as Uncategorized in sales", "delivered_item_lines_without_catalog"),
            ("Delivered catalog lines missing a category code", "Included as Uncategorized in sales", "delivered_catalog_lines_missing_category"),
            ("Delivered item lines with untranslated category codes", "Source codes retained", "delivered_untranslated_lines"),
            ("Product pairs with an unclassified side", "Included in product associations", "delivered_product_pairs_missing_category"),
            ("Delivered orders with invalid timing", "Excluded from timing comparison", "delivered_orders_invalid_delivery_dates"),
            ("Invalid review rows in delivered cohort", "Excluded", "delivered_review_rows_invalid"),
            ("Extra valid review rows for a delivered order", "Deduplicated", "delivered_review_rows_deduplicated"),
            ("Delivered orders without a valid review", "Outside the review denominator", "delivered_orders_without_valid_review"),
        ]
        table(pd.DataFrame([(tr(label), data.quality[key], tr(treatment)) for label, treatment, key in checks],
                           columns=["Check", "Count", "Treatment"]))
        st.caption(tr("Unclassified delivered merchandise value: R$ {value:,.2f}.",
                      value=data.quality["delivered_uncategorized_cents"] / 100))
        st.caption(tr('For independent SQLite reconciliation and reproducibility, see the repository’s Methodology and QA reports.'))
