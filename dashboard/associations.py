"""Assess frozen discovery rules in an out-of-time sample."""

from math import exp, fsum, lgamma, sqrt

import pandas as pd


def wilson(successes, total, z=1.959963984540054):
    if not total:
        return None, None
    rate = successes / total
    scale = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / scale
    half_width = z * sqrt(rate * (1 - rate) / total + z * z / (4 * total * total)) / scale
    return max(0, center - half_width), min(1, center + half_width)


def fisher_positive(shared, source, target, total):
    """One-sided Fisher exact probability for a positive 2×2 association."""
    if not total or not source or not target:
        return 1.0
    lower, upper = max(0, source + target - total), min(source, target)
    if shared <= lower:
        return 1.0

    def log_choose(n, k):
        return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)

    normalizer = log_choose(total, source)

    def mass(k):
        return exp(log_choose(target, k) + log_choose(total - target, source - k) - normalizer)

    if shared * total > source * target:
        probability = fsum(mass(k) for k in range(shared, upper + 1))
    else:
        probability = 1 - fsum(mass(k) for k in range(lower, shared))
    return min(1.0, max(0.0, probability))


def holm(probabilities):
    """Control familywise error under arbitrary dependence."""
    adjusted = [1.0] * len(probabilities)
    running_max = 0.0
    for rank, index in enumerate(sorted(range(len(probabilities)), key=probabilities.__getitem__)):
        running_max = max(running_max, min(1.0, probabilities[index] * (len(probabilities) - rank)))
        adjusted[index] = running_max
    return adjusted


def study_rules(selected, holdout_presence, discovery_orders, holdout_orders, level):
    presence = holdout_presence.drop_duplicates(["order_id", "item"])
    by_item = {item: set(rows) for item, rows in presence.groupby("item")["order_id"]}
    rows = []
    for rule in selected.itertuples():
        source = by_item.get(rule.source_id, set())
        target = by_item.get(rule.target_id, set())
        shared = len(source & target)
        n_source, n_target = len(source), len(target)
        confidence = shared / n_source if n_source else None
        base = n_target / holdout_orders if holdout_orders else None
        low, high = wilson(shared, n_source)
        train_low, train_high = wilson(rule.pair_count, rule.source_orders)
        rows.append({
            "level": level, "source": rule.source, "target": rule.target, "source_id": rule.source_id,
            "target_id": rule.target_id, "discovery_orders": discovery_orders,
            "discovery_source": rule.source_orders, "discovery_target": rule.target_orders,
            "discovery_shared": rule.pair_count, "discovery_confidence": rule.confidence,
            "discovery_low": train_low, "discovery_high": train_high, "discovery_lift": rule.lift,
            "holdout_orders": holdout_orders, "holdout_source": n_source, "holdout_target": n_target,
            "holdout_shared": shared, "holdout_support": shared / holdout_orders if holdout_orders else None,
            "holdout_confidence": confidence, "holdout_low": low, "holdout_high": high, "holdout_base": base,
            "holdout_lift": confidence / base if confidence is not None and base else None,
            "confidence_delta": confidence - rule.confidence if confidence is not None else None,
            "p_value": fisher_positive(shared, n_source, n_target, holdout_orders),
        })
    return rows


def correct_study(rows):
    if not rows:
        return pd.DataFrame()
    tests = pd.DataFrame(rows)
    tests["p_adjusted"] = holm(tests["p_value"].tolist())
    tests["replicated"] = tests["p_adjusted"].le(0.05) & tests["holdout_lift"].gt(1)
    return tests
