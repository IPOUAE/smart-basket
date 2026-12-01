# Release verification

Verified locally on **1 December 2026**. The checks exercised a separate clean checkout on macOS arm64 with Python 3.13.15, SQLite 3.50.4, pandas 3.1.1, Altair 6.3.0, and Streamlit 1.67.0.

| Area | Verification and result |
|---|---|
| Dependencies | A new virtual environment installed dependencies from PyPI using `pip install -r requirements.txt`. The requirements file applies the checked-in constraints. `pip check` passed. |
| Verified data | Installed the nine Olist CSVs from the reference ZIP. The installer verified their SHA-256 values before making the files available. Built a new typed SQLite database from those CSVs. |
| Python | All **26 tests passed** after the final SQL changes. Coverage includes cohort censoring, review phases, basket rules, validation integrity, and regeneration of the DBeaver script. |
| Reconciliation | **105 passed, one archive-only group skipped** with the rebuilt database in the clean checkout. **122 passed** against the original database with the local historical CSVs available. No failures in either run. |
| Export reproducibility | **18/18 CSV files were byte-identical** across the original and rebuilt databases. All 18 also matched the clean exports produced before the cohort SQL optimization. |
| DBeaver and SQLite | The original saved file matches the DBeaver workspace copy byte-for-byte. Executed its 10 statements, all 13 statements in the regenerated DBeaver script, and all 53 historical statements in read-only SQLite. All 22 canonical named queries ran through the validation pipeline. |
| Historical lineage | 43 of 47 older CSVs matched the historical SQL directly. Reconstructed filters and rounding reproduced the other four. The map records the distinction. [Historical lineage](historical_exports.json) |
| Streamlit | Started the HTTP server and opened the app in Chrome for Testing 157.0.8103.78. Checked six tabs, EN/RU switching, Sales controls, basket filtering and reset, and evidence for reviews and the retrospective holdout. The checks recorded no JavaScript or Streamlit exceptions. The association chart fit a 320 px viewport. |
| Public directory | Checked the staged file list, documentation links, image metadata and likely secret or local-path patterns. Tested Git ignore behavior with sample secret, data, database-journal, editor, and temporary paths. The original workspace files were compared against checksums taken before the work. |

## Analytical cross-check

A separate calculation read the raw CSVs with the Python standard library. It reproduced 99,092 orders, the November 2017 peak of 7,544 orders, R$13,181,027.13 in delivered merchandise value, the 39.88% top-five category share, and 3,188 of 96,211 eligible baskets with multiple distinct products. It also checked the customer counts, all 12 review phase rows, and both frozen association rules, including the exact Fisher probabilities and Holm adjustment.

The two cohort SQL queries had a correlated item-existence scan that was slow on the original unindexed SQLite database. The release copy joins a distinct set of order IDs instead. On the local original database, the resulting queries returned the 400 cohort grid rows and 20 monthly rows in about 0.94 and 0.85 seconds respectively. The validation and export comparisons above confirmed the output. [Current methodology](methodology.md)

## Screenshots and data handling

The five screenshots were captured from the verified local application. They show order-level aggregates, category totals, cohort summary counts, review phase statistics, and an aggregate mobile basket ranking. This directory contains no raw CSVs, SQLite files, detailed exports, local workspace configuration, environment, or backup archives. Generated data stays local when following the README. [Data attribution](../README.md#data-attribution)

[Overview](screenshots/overview-en.png) · [Sales](screenshots/sales-en.png) · [Cohorts](screenshots/cohorts-en.png) · [Reviews](screenshots/reviews-en.png) · [Mobile baskets](screenshots/basket-ru-mobile.png)

## Remaining limitations

- GitHub Actions is configured. Its runner execution, Windows and Linux installations, and a live hosting deployment were outside this local verification.
- The DBeaver SQL executed in SQLite. The DBeaver graphical connection flow and JDBC driver were outside this verification.
- The four reconstructed archives match the saved values. Their exact original SQL was unavailable.
- The association holdout is retrospective and its stronger product rule has only four joint orders in the holdout. The data cannot establish causal effects, recurring seasonality, or commercial impact.
- Running the project requires acquiring the verified Olist snapshot. The owner has yet to select a separate license for the project code.
