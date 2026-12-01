# Smart Basket changelog

## GitHub release candidate · 1 December 2026

- Rewrote the English README around the marketplace decisions, model assumptions, and reproducible evidence.
- Captured five dashboard views from a fresh installation and checked the set for record-level data and local paths.
- Applied dependency constraints through the default requirements file and expanded local-file exclusions.
- Replaced repeated item-existence scans in two cohort queries with joins at distinct order grain. Regenerated the DBeaver script.
- Reconciled the candidate against the verified source and the rebuilt database. [Release verification](docs/RELEASE_CHECKS.md)

## Portfolio revision · 1 December 2026

| Stage | Changes |
|---|---|
| 0 · Preservation | Saved a complete external archive before editing, verified raw CSV and SQLite SHA-256 hashes, and established stage checkpoints. The working folder had no Git metadata. |
| 1 · Methodology | Split reviews before receipt and at/after receipt. Added coverage and a separate denominator for each phase, clarified the observational finding and added arithmetic and geometric growth. Standardized merchandise-value wording. |
| 2 · Analytics | Added buyer cohorts at `customer_unique_id` grain, retention with censoring, repeat purchase rate and order-value analysis. Added out-of-time rule validation with Wilson intervals, Fisher tests, Holm adjustment and an experimental design. |
| 3 · Data and SQL | Added explicit source contracts, strict SQLite tables, named reproducible query exports and historical lineage. Corrected pair counting and sparse calendars in dedicated historical reconciliation queries. |
| 4 · Python | Added content fingerprints and a same-row-count mutation regression. Guarded rebuild and report paths, bounded cache entries, reused price input validation and locked transitive dependencies. |
| 5 · Interface | Fixed narrow-screen chart clipping, added cohort and holdout evidence to EN/RU navigation, applied clear conditional-share labels and checked Chrome and Safari. |
| 6 · Reproduction | Added SHA-256-verified input installation, compact public-tree rules, source attribution and GitHub Actions. Verified a clean checkout simulation. |
| 7 · Release audit | Reconciled raw CSV, SQLite, exports and dashboard. Added screenshot previews and three DBeaver SQL files, including the original saved script. |

[Audit report](AUDIT_REPORT.md) · [Issue matrix](docs/ISSUE_MATRIX.md) · [Test results](docs/TEST_RESULTS.md)
