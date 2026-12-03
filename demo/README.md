# Smart Basket portfolio demo

The demo is a separate Streamlit entry point. Its runtime reads only [data.json](data.json), a bundled snapshot of selected aggregate results. The [full dashboard](../dashboard/) and [methodology](../docs/methodology.md) cover the complete analysis and its historical holdout.

## Run locally

From the repository root with Python 3.13 installed:

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run demo/app.py
```

The demo needs no database, source CSV files, credentials, or data download. Open the URL printed by Streamlit. Use the **Analysis view** selector to switch between demand, cohorts, basket composition, and delivery reviews. Chart values are available in expandable tables. The demo is in English. The full dashboard also supports Russian.

## Data scope and verification

| View | Canonical SQL checks | Publication grain |
|---|---|---|
| Demand and value | `growth`, `monthly_sales` | One row per purchase month with order count and delivered merchandise value in integer BRL cents |
| Buyer cohorts | `customer_window`, `customer_cohorts` | Window-level buyer counts and month-by-offset cohort cells |
| Basket composition | `basket_bins` | Delivered itemized orders by number of distinct products, grouped at 5+ |
| Delivery reviews | `delivery_review_phases` | Selected review phase by delivery timing, with counts and denominators |

Cohort cells below 10 buyers are withheld. Unobserved cells are marked separately. The review view includes timing groups with known punctuality, before-receipt and at-or-after-receipt responses, and a minimum of 10 reviews in each score group within a displayed cell. Coverage uses the eligible deliveries for the timing group as its denominator. The demo reports the basket distribution and links to the full rule analysis. No source rows, IDs, geography, free-text reviews, or individual dates are bundled.

After rebuilding a local database from the verified Olist files using the [project instructions](../README.md#reproduce-the-analysis), generate the snapshot to a new path and compare it:

```sh
python -m src.build_demo --database runs/smart-basket.db --output runs/demo-check.json
cmp demo/data.json runs/demo-check.json
python -m unittest discover -s tests -p test_demo.py -v
```

GitHub Actions also regenerates and compares the demo snapshot from canonical SQL.

## Hosting and license

The [Olist dataset](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/) is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The demo selects, aggregates and suppresses counts from that source. The bundled snapshot is shared under the same data terms for noncommercial use. The data terms apply to the snapshot separately from the project code. Keep attribution, the license link, and the description of changes visible when sharing the snapshot. Confirm permission with the rights holder before a commercial deployment.

For an approved noncommercial deployment on Streamlit Community Cloud, select `IPOUAE/smart-basket`, the approved deployment branch, entry point `demo/app.py`, and Python 3.13. Leave the secrets configuration empty. After deployment, open the URL in a signed-out browser and verify that the expected order count appears and the view selector and tables work. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
