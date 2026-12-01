# Smart Basket in DBeaver

1. Follow the [setup instructions](../README.md) to verify the Olist snapshot.
2. Run `python -m src.load_data --output runs/smart-basket.db` from the project root.
3. In DBeaver, choose **New Database Connection → SQLite** and select the generated database. Use the read-only connection setting when available.
4. Open [analysis.sql](../sql/dbeaver/analysis.sql) in the SQL Editor for that connection. Execute individual statements or use **Execute SQL Script** for the full selection. The queries use SQLite 3.38+ and contain the study parameters as literals. [DBeaver SQLite documentation](https://dbeaver.com/docs/dbeaver/Database-driver-SQLite/) · [DBeaver SQL execution](https://dbeaver.com/docs/dbeaver/SQL-Execution/)

| Script | What it contains |
| --- | --- |
| [analysis.sql](../sql/dbeaver/analysis.sql) | Current read-only order, sales, basket, cohort and delivery queries. The association holdout section exposes the frozen 2×2 counts. |
| [original_saved_script.sql](../sql/dbeaver/original_saved_script.sql) | The original nonempty Smart Basket script recovered from the DBeaver workspace, preserved byte-for-byte. Its EDA runs over the complete raw snapshot. |
| [historical_eda.sql](../sql/dbeaver/historical_eda.sql) | The longer historical project SQL export. Some queries intentionally preserve exploratory definitions, including row-pair counts and a calendar with missing months. Current queries and the documented corrections are the source for published metrics. |

The full out-of-time export includes the Wilson intervals and Fisher probability using functions registered by Python. The DBeaver script shows the underlying counts using standalone SQLite SQL. Generate all current CSVs with `python -m src.export_results --database runs/smart-basket.db --output-dir runs/exports`. [Methodology](methodology.md)

DBeaver connection profiles and workspace files remain local. The saved SQL script contains a database-list command and a ten-row sample for exploration. The first can display the local path on the reader's machine. The portfolio screenshots use aggregate views.
