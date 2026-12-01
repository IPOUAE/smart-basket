from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
import os
from pathlib import Path

import pandas as pd
from dashboard.associations import correct_study, study_rules
from dashboard.customer_data import customer_research


ROOT = Path(__file__).resolve().parents[1]
STANDARD_RAW = ROOT / "data" / "raw" / "olist"
LEGACY_RAW = ROOT / "data " / "raw" / "olist"
RAW = Path(os.environ.get("SMART_BASKET_RAW") or (
    STANDARD_RAW if STANDARD_RAW.is_dir() or not LEGACY_RAW.is_dir() else LEGACY_RAW
)).expanduser().resolve()
ORDERS = RAW / "olist_orders_dataset.csv"
ITEMS = RAW / "olist_order_items_dataset.csv"
PRODUCTS = RAW / "olist_products_dataset.csv"
TRANSLATIONS = RAW / "product_category_name_translation.csv"
REVIEWS = RAW / "olist_order_reviews_dataset.csv"
CUSTOMERS = RAW / "olist_customers_dataset.csv"
SOURCE_FILES = (ORDERS, ITEMS, PRODUCTS, TRANSLATIONS, REVIEWS)
START = pd.Timestamp("2017-01-01")
END = pd.Timestamp("2018-09-01")
VALIDATION_START = pd.Timestamp("2018-01-01")
MIN_SHARED = 10
MIN_MARGINAL = 50
REVIEW_PHASES = ("Before receipt", "At or after receipt", "Receipt time unavailable", "No valid review")


@dataclass
class ResearchData:
    monthly: pd.DataFrame
    status: pd.DataFrame
    baskets: pd.DataFrame
    product_pairs: pd.DataFrame
    category_pairs: pd.DataFrame
    sales: pd.DataFrame
    categories: pd.DataFrame
    products: pd.DataFrame
    experience: pd.DataFrame
    quality: dict
    temporal_rules: pd.DataFrame

    @property
    def delivered_count(self):
        return int(self.status.set_index("status")["orders"].get("delivered", 0))


def association_metrics(presence, label, total_orders, order_years=None):
    """Build one unordered pair per order and retain both order marginals."""
    presence = presence.drop_duplicates(["order_id", label])
    marginals = presence[label].value_counts()
    multi = presence[presence["order_id"].duplicated(keep=False)]
    counts = Counter()
    years = defaultdict(Counter)
    for order_id, values in multi.groupby("order_id", sort=False)[label].agg(list).items():
        pairs = list(combinations(sorted(values), 2))
        counts.update(pairs)
        if order_years is not None:
            years[order_years[order_id]].update(pairs)
    pairs = pd.DataFrame(
        [(a, b, count, years[2017][a, b], years[2018][a, b]) for (a, b), count in counts.items()],
        columns=["item_a", "item_b", "pair_count", "shared_2017", "shared_2018"],
    )
    pairs["orders_a"] = pairs["item_a"].map(marginals)
    pairs["orders_b"] = pairs["item_b"].map(marginals)
    pairs["support"] = pairs["pair_count"] / total_orders if total_orders else pd.Series(dtype=float)
    pairs["confidence_ab"] = pairs["pair_count"] / pairs["orders_a"]
    pairs["confidence_ba"] = pairs["pair_count"] / pairs["orders_b"]
    pairs["lift"] = pairs["pair_count"] * total_orders / (pairs["orders_a"] * pairs["orders_b"])
    return pairs.sort_values(
        ["pair_count", "lift", "item_a", "item_b"], ascending=[False, False, True, True], ignore_index=True,
    )


def filter_pairs(pairs, minimum_count, minimum_lift):
    return pairs.loc[pairs["pair_count"].ge(minimum_count) & pairs["lift"].ge(minimum_lift)]


def cross_selling_candidates(pairs):
    """Screen historical hypotheses by volume, base-rate evidence and positive lift."""
    return pairs.loc[
        pairs["pair_count"].ge(MIN_SHARED)
        & pairs["orders_a"].ge(MIN_MARGINAL)
        & pairs["orders_b"].ge(MIN_MARGINAL)
        & pairs["lift"].gt(1)
    ].sort_values(
        ["pair_count", "confidence_ab", "confidence_ba", "item_a", "item_b"],
        ascending=[False, False, False, True, True],
    )


def recommendation_directions(pairs, *, products=False):
    """Choose a direction with the higher historical conditional co-purchase rate."""
    result = pairs.copy()
    forward = pairs["confidence_ab"].ge(pairs["confidence_ba"])
    label_a, label_b = pairs["category_a"], pairs["category_b"]
    if products:
        label_a = label_a + " · " + pairs["item_a"].str[:8]
        label_b = label_b + " · " + pairs["item_b"].str[:8]
    result["source"] = label_a.where(forward, label_b)
    result["target"] = label_b.where(forward, label_a)
    result["source_id"] = pairs["item_a"].where(forward, pairs["item_b"])
    result["target_id"] = pairs["item_b"].where(forward, pairs["item_a"])
    result["source_orders"] = pairs["orders_a"].where(forward, pairs["orders_b"])
    result["target_orders"] = pairs["orders_b"].where(forward, pairs["orders_a"])
    result["confidence"] = pairs["confidence_ab"].where(forward, pairs["confidence_ba"])
    result["reverse_confidence"] = pairs["confidence_ba"].where(forward, pairs["confidence_ab"])
    return result


def basket_distribution(baskets, measure):
    sizes = baskets[measure].clip(upper=5).value_counts().reindex(range(1, 6), fill_value=0)
    result = sizes.rename_axis("size").reset_index(name="orders")
    result["size_label"] = ["1", "2", "3", "4", "5+"]
    result["share"] = result["orders"] / len(baskets) if len(baskets) else 0.0
    return result


def read_source(path, columns, *, dtype=None):
    """Read the required fields and report the specific source on schema failure."""
    try:
        return pd.read_csv(path, usecols=columns, dtype=dtype)
    except ValueError as error:
        raise ValueError(f"{path.name}: schema or value error. {error}") from error


def source_versions(paths):
    versions = []
    for path in paths:
        stamp = path.stat()
        versions.append((str(path), stamp.st_size, stamp.st_mtime_ns, stamp.st_ctime_ns, stamp.st_ino))
    return tuple(versions)


def read_item_values():
    items = read_source(ITEMS, columns=["order_id", "order_item_id", "product_id", "price"],
                        dtype={"order_id": "str", "product_id": "str", "order_item_id": "Int64", "price": "float64"})
    if items.isna().any().any() or items["price"].lt(0).any() or items["order_item_id"].lt(1).any():
        raise ValueError("The order items CSV has missing fields, an invalid position, or a negative price.")
    if items.duplicated(["order_id", "order_item_id"]).any():
        raise ValueError("Duplicate order lines in the order items CSV.")
    cents = items["price"] * 100
    if cents.abs().eq(float("inf")).any() or cents.sub(cents.round()).abs().gt(1e-6).any():
        raise ValueError("Item prices must be finite amounts in cents.")
    items["value_cents"] = cents.round().astype("int64")
    return items


def monthly_order_counts(period):
    months = pd.date_range(START, END, freq="MS", inclusive="left")
    monthly = period["month"].value_counts().reindex(months, fill_value=0).rename("orders").to_frame()
    monthly.index.name = "month"
    monthly["previous"] = monthly["orders"].shift()
    monthly["year_ago"] = monthly["orders"].shift(12)
    for baseline, change in (("previous", "growth"), ("year_ago", "yoy")):
        monthly[change] = monthly["orders"].div(monthly[baseline].where(monthly[baseline].gt(0))) - 1
    return monthly


def monthly_growth_summary(monthly):
    orders = monthly["orders"]
    arithmetic = monthly["growth"].mean()
    geometric = None
    if len(orders) > 1 and orders.iloc[0] > 0:
        geometric = (orders.iloc[-1] / orders.iloc[0]) ** (1 / (len(orders) - 1)) - 1
    return arithmetic, geometric


def display_category(names, translations):
    return (names.map(translations).fillna(names)
            .replace({"home_confort": "home_comfort"})
            .str.replace("_", " ").str.title().fillna("Uncategorized"))


def load_core():
    orders = read_source(
        ORDERS, dtype={"order_id": "str", "order_status": "str"},
        columns=["order_id", "order_purchase_timestamp", "order_status",
                 "order_delivered_customer_date", "order_estimated_delivery_date"],
    )
    try:
        orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])
    except ValueError as error:
        raise ValueError(f"{ORDERS.name}: invalid order_purchase_timestamp.") from error
    items = read_item_values()
    products = read_source(PRODUCTS, columns=["product_id", "product_category_name"], dtype={"product_id": "str"})
    translations = read_source(
        TRANSLATIONS, columns=["product_category_name", "product_category_name_english"]
    ).set_index("product_category_name")["product_category_name_english"]
    if orders[["order_id", "order_purchase_timestamp", "order_status"]].isna().any().any():
        raise ValueError("The orders CSV has missing order IDs, purchase timestamps or statuses.")
    if orders["order_id"].duplicated().any():
        raise ValueError("Duplicate order IDs in the orders CSV.")
    if products["product_id"].isna().any() or products["product_id"].duplicated().any():
        raise ValueError("The products CSV must have a unique, non-empty ID for each product.")
    if translations.index.hasnans or not translations.index.is_unique:
        raise ValueError("The translation CSV must have unique category names.")

    period = orders.loc[orders["order_purchase_timestamp"].ge(START)
                        & orders["order_purchase_timestamp"].lt(END)].copy()
    if period.empty:
        raise ValueError("The orders CSV has no orders in the analysis period.")
    period["month"] = period["order_purchase_timestamp"].dt.to_period("M").dt.to_timestamp()
    monthly = monthly_order_counts(period)
    status = period["order_status"].value_counts().rename_axis("status").reset_index(name="orders")
    status["share"] = status["orders"] / len(period)

    delivered = period.loc[period["order_status"].eq("delivered")]
    delivered_items = delivered[["order_id", "month"]].merge(items, on="order_id", validate="one_to_many")
    baskets = delivered_items.groupby("order_id")["product_id"].agg(units="size", unique_products="nunique")
    catalog = products.set_index("product_id")["product_category_name"]
    delivered_items["product_category_name"] = delivered_items["product_id"].map(catalog)
    delivered_items["category"] = display_category(delivered_items["product_category_name"], translations)
    code = delivered_items["product_category_name"]
    orphan_catalog = ~delivered_items["product_id"].isin(catalog.index)
    missing_code = code.isna() & ~orphan_catalog
    untranslated = code.notna() & ~code.isin(translations.index)

    years = delivered.set_index("order_id")["month"].dt.year.to_dict()
    product_pairs = association_metrics(delivered_items, "product_id", len(delivered), years)
    category_pairs = association_metrics(
        delivered_items.dropna(subset=["product_category_name"]), "product_category_name", len(delivered), years,
    )
    product_pairs["pair"] = [f"Pair {rank}" for rank in range(1, len(product_pairs) + 1)]
    for side in ("a", "b"):
        product_pairs[f"category_{side}"] = display_category(product_pairs[f"item_{side}"].map(catalog), translations)
        category_pairs[f"category_{side}"] = display_category(category_pairs[f"item_{side}"], translations)

    quality = {
        "orders_outside_period": len(orders) - len(period),
        "item_rows_without_order": int((~items["order_id"].isin(orders["order_id"])).sum()),
        "item_rows_without_catalog_product": int((~items["product_id"].isin(catalog.index)).sum()),
        "delivered_orders_without_item_lines": len(delivered) - len(baskets),
        "delivered_item_lines_missing_category": int(delivered_items["product_category_name"].isna().sum()),
        "delivered_item_lines_without_catalog": int(orphan_catalog.sum()),
        "delivered_catalog_lines_missing_category": int(missing_code.sum()),
        "delivered_untranslated_lines": int(untranslated.sum()),
        "delivered_uncategorized_cents": int(delivered_items.loc[code.isna(), "value_cents"].sum()),
        "delivered_product_pairs_missing_category": int(
            (product_pairs["category_a"].eq("Uncategorized") | product_pairs["category_b"].eq("Uncategorized")).sum()
        ),
    }
    return monthly.reset_index(), status, baskets, product_pairs, category_pairs, delivered, delivered_items, quality


def sales_rollup(lines, monthly):
    sales = lines.groupby("month").agg(value_cents=("value_cents", "sum"), orders=("order_id", "nunique"))
    sales = sales.reindex(monthly["month"], fill_value=0).reset_index()
    categories = lines.groupby("product_category_name", dropna=False).agg(
        category=("category", "first"), value_cents=("value_cents", "sum"),
        item_lines=("order_item_id", "size"), orders=("order_id", "nunique"),
    ).reset_index()
    if categories["category"].duplicated().any():
        ambiguous = categories["category"].duplicated(keep=False)
        categories.loc[ambiguous, "category"] += " · " + categories.loc[ambiguous, "product_category_name"].fillna("—")
        lines = lines.assign(category=lines["product_category_name"].map(
            categories.set_index("product_category_name")["category"]
        ))
    products = lines.groupby(["product_id", "category"]).agg(
        value_cents=("value_cents", "sum"), item_lines=("order_item_id", "size"), orders=("order_id", "nunique"),
    ).reset_index()
    total = lines["value_cents"].sum()
    for frame in (sales, categories, products):
        frame["value"] = frame["value_cents"] / 100
    for frame in (categories, products):
        frame["share"] = frame["value_cents"] / total if total else 0.0
    return (
        sales,
        categories.sort_values(["value_cents", "category"], ascending=[False, True], ignore_index=True),
        products.sort_values(["value_cents", "product_id"], ascending=[False, True], ignore_index=True),
    )


def load_experience(delivered):
    reviews = read_source(REVIEWS, columns=["order_id", "review_id", "review_score", "review_answer_timestamp"],
                          dtype={"order_id": "str", "review_id": "str", "review_score": "Int64"})
    reviews["review_answer_timestamp"] = pd.to_datetime(reviews["review_answer_timestamp"], errors="coerce")
    eligible = delivered[["order_id", "order_purchase_timestamp", "order_delivered_customer_date",
                          "order_estimated_delivery_date"]].copy()
    purchased = eligible["order_purchase_timestamp"]
    received = pd.to_datetime(eligible["order_delivered_customer_date"], errors="coerce")
    estimated = pd.to_datetime(eligible["order_estimated_delivery_date"], errors="coerce")
    valid_delivery = received.ge(purchased) & estimated.notna()
    matched = reviews.loc[reviews["order_id"].isin(eligible["order_id"])]
    valid_reviews = matched.loc[matched["review_score"].isin([1, 2, 3, 4, 5])
                                & matched["review_answer_timestamp"].notna() & matched["review_id"].notna()]
    latest = valid_reviews.sort_values(["order_id", "review_answer_timestamp", "review_id", "review_score"]
                                      ).drop_duplicates("order_id", keep="last")
    eligible["delivery_days"] = (received - purchased).dt.total_seconds().div(86400).where(valid_delivery)
    eligible["timing"] = (received.dt.normalize() > estimated.dt.normalize()).map(
        {True: "Late", False: "On time or early"}).where(valid_delivery, "Timing unavailable")
    eligible["receipt"] = received.where(received.ge(purchased))
    eligible = eligible.merge(
        latest[["order_id", "review_score", "review_answer_timestamp"]],
        on="order_id", how="left", validate="one_to_one",
    )
    eligible["review_phase"] = (
        eligible["review_answer_timestamp"].lt(eligible["receipt"])
        .map({True: REVIEW_PHASES[0], False: REVIEW_PHASES[1]})
        .where(eligible["receipt"].notna(), REVIEW_PHASES[2])
        .where(eligible["review_score"].notna(), REVIEW_PHASES[3])
    )
    eligible["low_review"] = eligible["review_score"].le(2).where(eligible["review_score"].notna())
    return eligible, {
        "delivered_orders_invalid_delivery_dates": int((~valid_delivery).sum()),
        "delivered_review_rows_invalid": len(matched) - len(valid_reviews),
        "delivered_review_rows_deduplicated": len(valid_reviews) - len(latest),
        "delivered_orders_without_valid_review": len(eligible) - len(latest),
    }


def load_research_data():
    monthly, status, baskets, product_pairs, category_pairs, delivered, items, quality = load_core()
    sales, categories, products = sales_rollup(items, monthly)
    experience, review_quality = load_experience(delivered)
    rules = temporal_candidates(delivered, items, product_pairs, category_pairs)
    return ResearchData(monthly, status, baskets, product_pairs, category_pairs, sales, categories,
                        products, experience, quality | review_quality, rules)


def load_customer_data():
    orders = read_source(ORDERS, ["order_id", "customer_id", "order_status", "order_purchase_timestamp"])
    orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])
    values = read_item_values().groupby("order_id", as_index=False)["value_cents"].sum()
    customers = read_source(CUSTOMERS, ["customer_id", "customer_unique_id"])
    return customer_research(orders, values, customers, START, END)


def temporal_candidates(delivered, items, product_pairs, category_pairs):
    discovery_orders = int(delivered["month"].lt(VALIDATION_START).sum())
    holdout_orders = len(delivered) - discovery_orders
    rows = []
    for level, field, labels in (
        ("Products", "product_id", product_pairs), ("Categories", "product_category_name", category_pairs),
    ):
        valid = items.loc[items[field].notna()]
        discovery = valid.loc[valid["month"].lt(VALIDATION_START), ["order_id", field]]
        holdout = valid.loc[valid["month"].ge(VALIDATION_START), ["order_id", field]].rename(columns={field: "item"})
        selected = cross_selling_candidates(association_metrics(discovery, field, discovery_orders)).merge(
            labels[["item_a", "item_b", "category_a", "category_b"]], on=["item_a", "item_b"], validate="one_to_one",
        )
        directed = recommendation_directions(selected, products=level == "Products")
        rows.extend(study_rules(directed, holdout, discovery_orders, holdout_orders, level))
    return correct_study(rows)


def load_dashboard_data():
    """Return the original five frames for existing callers."""
    return load_core()[:5]


def pilot_candidates(pairs):
    """Require repeat sightings in both calendar segments before proposing a pilot."""
    screened = cross_selling_candidates(pairs)
    return screened.loc[screened["shared_2017"].ge(2) & screened["shared_2018"].ge(2)]


def delivery_summary(experience):
    summary = experience.groupby("timing").agg(
        orders=("order_id", "size"), reviews=("review_score", "count"),
        low_reviews=("low_review", "sum"), average_score=("review_score", "mean"),
        median_days=("delivery_days", "median"),
    )
    summary["low_share"] = summary["low_reviews"] / summary["reviews"].where(summary["reviews"].gt(0))
    summary["review_coverage"] = summary["reviews"] / summary["orders"]
    return summary.reset_index()


def delivery_review_phases(experience):
    totals = experience.groupby("timing").size()
    grouped = experience.groupby(["timing", "review_phase"]).agg(
        phase_orders=("order_id", "size"), reviews=("review_score", "count"),
        low_reviews=("low_review", "sum"),
    )
    phases = pd.MultiIndex.from_product([totals.index, sorted(REVIEW_PHASES)], names=["timing", "review_phase"])
    grouped = grouped.reindex(phases, fill_value=0).reset_index()
    grouped["orders"] = grouped["timing"].map(totals)
    grouped["low_share"] = grouped["low_reviews"] / grouped["reviews"].where(grouped["reviews"].gt(0))
    grouped["review_coverage"] = grouped["reviews"] / grouped["orders"]
    return grouped
