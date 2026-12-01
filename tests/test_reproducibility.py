from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from src.content_validation import compare_table
from src.contracts import sqlite_schema
from src.dbeaver_sql import render
from src.queries import load_queries
from src.prepare_data import install_data
from src.safe_paths import new_file


class ReproducibilityTests(TestCase):
    def test_dbeaver_script_matches_canonical_queries(self):
        project = Path(__file__).resolve().parents[1]
        script = (project / "sql" / "dbeaver" / "analysis.sql").read_text(encoding="utf-8")
        self.assertEqual(render(), script)
        self.assertNotIn("sb_fisher(", script)
        self.assertNotIn("sb_wilson_", script)

    def test_invalid_dataset_archive_does_not_publish_files(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            checksum = root / "hashes"
            checksum.write_text("0" * 64 + "  source.csv\n", encoding="ascii")
            archive = root / "data.zip"
            with ZipFile(archive, "w") as output:
                output.writestr("source.csv", "column\nrecord\n")
            with patch("src.prepare_data.MANIFEST", checksum):
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    install_data(archive, root / "raw")
            self.assertFalse((root / "raw").exists())

    def test_unchanged_row_count_cannot_hide_modified_content(self):
        with TemporaryDirectory() as temp, closing(sqlite3.connect(":memory:")) as db:
            source = Path(temp) / "olist_sellers_dataset.csv"
            source.write_text("seller_id,seller_zip_code_prefix,seller_city,seller_state\n"
                              "a,01001,city a,SP\nb,02000,city b,SP\n", encoding="utf-8")
            db.execute(sqlite_schema("sellers"))
            db.executemany("INSERT INTO sellers VALUES (?, ?, ?, ?)",
                           [("b", "02000", "city b", "SP"), ("a", "01001", "city a", "SP")])
            _, _, actual, expected = compare_table(db, "sellers", source)
            self.assertEqual(expected, actual)
            db.execute("UPDATE sellers SET seller_city = 'changed' WHERE seller_id = 'a'")
            _, _, actual, expected = compare_table(db, "sellers", source)
            self.assertEqual(expected[0], actual[0])
            self.assertNotEqual(expected[1], actual[1])

    def test_failed_write_and_racing_destination_are_safe(self):
        with TemporaryDirectory() as temp:
            target = Path(temp) / "output.json"
            with self.assertRaises(RuntimeError):
                with new_file(target) as staging:
                    staging.write_text("incomplete", encoding="utf-8")
                    raise RuntimeError("Interrupted")
            self.assertFalse(target.exists())
            with self.assertRaises(FileExistsError):
                with new_file(target) as staging:
                    staging.write_text("ours", encoding="utf-8")
                    target.write_text("other", encoding="utf-8")
            self.assertEqual("other", target.read_text(encoding="utf-8"))
            self.assertEqual([target], list(Path(temp).iterdir()))
            with self.assertRaises(ValueError):
                with new_file(Path(temp) / "source.csv", protected=(temp,)):
                    self.fail("Protected path was written")

    def test_duplicate_named_query_is_rejected(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "bad.sql"
            path.write_text("-- check: orders\nSELECT 1;\n-- check: orders\nSELECT 2;\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_queries(Path(temp))
