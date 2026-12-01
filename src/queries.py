"""Named, deterministic SQLite query catalog shared by validation and exports."""

from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3

from dashboard.associations import fisher_positive, wilson
from dashboard.basket_data import END, MIN_MARGINAL, MIN_SHARED, ROOT, START, VALIDATION_START


SQL_ROOT = ROOT / "sql"
MARKER = re.compile(r"^-- check: ([a-z][a-z0-9_]*)\s*$", re.M)


@dataclass(frozen=True)
class Query:
    file: Path
    sql: str


def load_queries(directory=SQL_ROOT):
    queries = {}
    for path in sorted(directory.glob("*.sql")):
        parts = MARKER.split(path.read_text(encoding="utf-8"))
        if len(parts) < 3 or any(line.strip() and not line.lstrip().startswith("--") for line in parts[0].splitlines()):
            raise ValueError(f"{path.name}: expected named SQL checks.")
        for name, sql in zip(parts[1::2], parts[2::2], strict=True):
            if name in queries or not sqlite3.complete_statement(sql):
                raise ValueError(f"{path.name}: duplicate or incomplete SQL check: {name}")
            queries[name] = Query(path, sql.strip())
    if not queries:
        raise ValueError(f"No configured SQL queries in {directory}.")
    return queries


def parameters():
    return {
        "start": str(START.date()), "end": str(END.date()), "holdout": str(VALIDATION_START.date()),
        "minimum_shared": MIN_SHARED, "minimum_marginal": MIN_MARGINAL,
    }


def open_readonly(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA query_only = ON")
    db.create_function("sb_fisher", 4, fisher_positive, deterministic=True)
    db.create_function("sb_wilson_low", 2, lambda k, n: wilson(k, n)[0], deterministic=True)
    db.create_function("sb_wilson_high", 2, lambda k, n: wilson(k, n)[1], deterministic=True)
    return db
