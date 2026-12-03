# Smart Basket | E-commerce decision analytics

Smart Basket is a reproducible analysis of **99,092 Brazilian marketplace orders**. It follows orders from demand and merchandise value through buyer retention, basket composition, and delivery experience. The interactive dashboard supports English and Russian.

## The business question

Where should a marketplace team spend its next cycle of analytical or experimental effort? The project evaluates whether buyers return, whether common item combinations suggest a cross-sell test, and how the timing of customer reviews affects the interpretation of delivery performance. The output is a set of measurable findings and hypotheses for future experiments.

![Smart Basket overview showing order KPIs and evidence cards](docs/screenshots/overview-en.png)

## Findings and decisions

| Question | Observed result | Decision relevance |
|---|---|---|
| When was demand highest? | November 2017 led with **7,544 orders**. Demand is measured at order grain across all statuses. | Use the peak to examine capacity and staffing. The window contains one complete calendar year, which limits seasonal inference. |
| Where was merchandise value concentrated? | Delivered merchandise value was **R$13,181,027.13**. The top five categories accounted for **39.88%**. | Start category-level diagnostics with the largest contributors. Merchandise value excludes freight, payments, refunds, and accounting adjustments. |
| How often did customers return? | **2,789 of 93,104** buyers with delivered orders and item lines made at least two eligible purchases during the window (**3.00%**). | Compare cohorts at the same observed month offset. Buyers entering near the cutoff have less follow-up. |
| Is the basket large enough for cross-selling? | **3,188 of 96,211** eligible delivered baskets contained more than one distinct product (**3.31%**). One of two rules from 2017 passed the retrospective holdout screen, with four shared orders. | Validate eligible traffic, inventory, and product compatibility before sizing a randomized test. The category rule's holdout lift was below 1. |
| How should the delivery-review gap be read? | Among buyers responding at or after receipt, low scores occurred for **371 of 1,907** late deliveries (**19.45%**) and **8,217 of 89,005** on-time or early deliveries (**9.23%**). | Inspect review timing and response coverage alongside the score. The comparison is observational and does not estimate the effect of delivery delays or alerts. |

[Sales and categories](docs/screenshots/sales-en.png) · [Customer retention heatmap](docs/screenshots/cohorts-en.png) · [Delivery and review analysis](docs/screenshots/reviews-en.png) · [Basket ranking on mobile](docs/screenshots/basket-ru-mobile.png)

## Methodology and tools

- **SQLite and DBeaver** handle typed ingestion, data-quality checks, and SQL reconciliation. Named queries use CTEs, window functions, order-grain aggregations, and explicit time bounds. The analysis period is January 2017 through August 2018, based on purchase date.
- **Python and pandas** verify nine input files against fixed SHA-256 values, separate order and item grain, and calculate merchandise value in integer BRL cents. Customer cohorts use the first observed eligible purchase and distinguish an unobserved follow-up month from zero retention.
- **Association rules** use support, directional confidence, and lift. Candidates are selected on 2017 orders and assessed on January–August 2018 orders. Wilson intervals describe uncertainty, and Fisher tests with Holm correction account for testing multiple frozen rules. Earlier exploration used the historical extract, so the holdout should be confirmed on fresh data.
- **Streamlit and Altair** present six views covering orders, sales, cohorts, baskets, recommendations, and evidence. The review view separates responses before receipt from those at or after receipt, with phase-specific denominators and coverage.

[Full methodology and formulas](docs/methodology.md) · [DBeaver walkthrough](docs/dbeaver.md) · [Historical export lineage](docs/historical_exports.json)

## Run from a clean checkout

Use Python **3.13 or 3.15** and SQLite **3.38+**, as provided by Python's `sqlite3` module. This release's clean installation was verified on macOS with Python 3.13.15. Run commands from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

On Windows, activate the environment with `.\.venv\Scripts\Activate.ps1`. Download the ZIP from the [Olist dataset page](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). The installer verifies all nine files against the reference checksums before publishing them into the local data directory.

```sh
python -m src.prepare_data /path/to/brazilian-ecommerce.zip
python -m streamlit run dashboard/app.py
```

Open the URL printed by Streamlit. Select EN or RU beside the title. To use an existing verified CSV directory, set `SMART_BASKET_RAW` to that directory.

### Reproduce the analysis

```sh
python -m unittest discover -s tests -v
python -m src.load_data --output runs/smart-basket.db
python -m src.validate_research --database runs/smart-basket.db --output runs/validation.json
python -m src.export_results --database runs/smart-basket.db --output-dir runs/exports
```

Use new output paths for repeat runs. The validation report records any skipped archive-only comparisons. The export directory contains 18 CSVs and a manifest linking each file to its SQL query and checksums. To explore the results in DBeaver, connect to the rebuilt SQLite file, preferably read-only, and open the current analysis script. [SQL for DBeaver](sql/dbeaver/analysis.sql) · [Original saved query file](sql/dbeaver/original_saved_script.sql) · [Historical SQL](sql/dbeaver/historical_eda.sql)

## Repository map

| Path | Contents |
|---|---|
| [dashboard/](dashboard/) | Streamlit application, chart views, customer and basket calculations, translations |
| [src/](src/) | Verified input setup, typed SQLite build, validation, and export commands |
| [sql/](sql/) | Canonical queries, a generated DBeaver script, and archived exploration |
| [tests/](tests/) | Statistical, reconciliation, and dashboard regression tests |
| [docs/](docs/) | Methodology, historical lineage, screenshots, and release evidence |
| [.github/workflows/tests.yml](.github/workflows/tests.yml) | Local-equivalent checks configured for GitHub Actions |

[Release verification and remaining limitations](docs/RELEASE_CHECKS.md) · [Change history](CHANGELOG.md)

## Portfolio demo

For a standalone English preview using a bundled aggregate snapshot, see the [Streamlit demo instructions](demo/README.md).

## Data attribution

**Brazilian E-Commerce Public Dataset by Olist**, distributed through Kaggle under **CC BY-NC-SA 4.0**. The project transforms the data into aggregate metrics and analytical views. The dashboard screenshots show aggregate results and carry the same data attribution and terms. The repository excludes the raw files, SQLite database, and detailed generated extracts. The data license is separate from the project code. A code license has yet to be selected by the owner. [Olist data card](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
