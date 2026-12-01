"""Customer cohorts over fully observed purchase months."""

from dataclasses import dataclass

import pandas as pd


@dataclass
class CustomerResearch:
    monthly: pd.DataFrame
    retention: pd.DataFrame
    order_value: pd.DataFrame
    buyers: int
    repeat_buyers: int


def customer_research(orders, item_values, customers, start, end):
    """Use delivered orders with lines and resolve order-level customer keys."""
    start = pd.Timestamp(start)
    end = pd.Timestamp(end)
    first = start.to_period("M").start_time
    if first < start:
        first += pd.offsets.MonthBegin()
    stop = end.to_period("M").start_time
    months = pd.date_range(first, stop, freq="MS", inclusive="left") if first < stop else pd.DatetimeIndex([])
    eligible = orders.loc[
        orders["order_status"].eq("delivered") & orders["order_purchase_timestamp"].lt(stop)
    ].merge(item_values, on="order_id", validate="one_to_one")
    eligible = eligible.merge(customers, on="customer_id", how="left", validate="many_to_one")
    if eligible["customer_unique_id"].isna().any():
        raise ValueError("A delivered order with item lines lacks a customer_unique_id.")
    eligible = eligible.sort_values(["order_purchase_timestamp", "order_id"])
    eligible["first_order"] = ~eligible["customer_unique_id"].duplicated()
    eligible["month"] = eligible["order_purchase_timestamp"].dt.to_period("M").dt.to_timestamp()
    first_seen = eligible.loc[eligible["first_order"]].set_index("customer_unique_id")["month"]
    eligible["cohort_month"] = eligible["customer_unique_id"].map(first_seen)
    in_window = eligible.loc[eligible["month"].isin(months)].copy()
    in_window["purchase_type"] = in_window["first_order"].map({True: "First purchase", False: "Repeat purchase"})

    activity = in_window[["customer_unique_id", "month", "cohort_month"]].drop_duplicates()
    active = activity.groupby("month").size().reindex(months, fill_value=0)
    new = activity.loc[activity["month"].eq(activity["cohort_month"])].groupby("month").size().reindex(months, fill_value=0)
    monthly = pd.DataFrame({"active_buyers": active, "new_buyers": new, "returning_buyers": active - new})
    monthly.index.name = "month"

    cells = activity.groupby(["cohort_month", "month"]).size()
    retention = []
    for i, cohort in enumerate(months):
        size = int(new.loc[cohort])
        for offset in range(len(months)):
            observed = i + offset < len(months)
            buyers = int(cells.get((cohort, months[i + offset]), 0)) if observed else None
            retention.append((cohort, offset, observed, size, buyers, buyers / size if size and observed else None))
    retention = pd.DataFrame(retention, columns=[
        "cohort_month", "offset", "observed", "cohort_size", "buyers", "retention",
    ])
    order_value = in_window.groupby("purchase_type").agg(
        orders=("order_id", "size"), merchandise_cents=("value_cents", "sum"),
    ).reindex(["First purchase", "Repeat purchase"], fill_value=0)
    order_value["average_value"] = order_value["merchandise_cents"].div(
        order_value["orders"].where(order_value["orders"].gt(0))
    ) / 100
    counts = in_window.groupby("customer_unique_id").size()
    return CustomerResearch(monthly.reset_index(), retention, order_value.reset_index(),
                            len(counts), int(counts.ge(2).sum()))
