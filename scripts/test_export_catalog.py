"""Independent equation examples + real adapter failure/grouping behavior."""

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from export_catalog import base_score, display_severity, export_catalog


class CatalogTests(unittest.TestCase):
    def test_first_known_base_scores(self):
        examples = {
            "AV:N/AC:L/Au:N/C:C/I:C/A:C": 10.0,
            "AV:L/AC:H/Au:N/C:C/I:C/A:C": 6.2,
            "AV:N/AC:L/Au:N/C:N/I:N/A:C": 7.8,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H": 9.8,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H": 10.0,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N": 6.1,
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N": 0.0,
        }
        for vector, score in examples.items():
            with self.subTest(vector=vector):
                self.assertEqual(base_score(vector), score)

    def test_unknown_not_silently_safe(self):
        severity, issues = display_severity(
            [{"scheme": "CVSS", "value": {"vector": "CVSS:4.0/AV:N"}}]
        )
        self.assertEqual(severity, "UNKNOWN")
        self.assertEqual(issues, ["unsupported-cvss-v4"])
        with self.assertRaises(ValueError):
            base_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:X/I:H/A:H")

    def test_grouping_variant_retention_and_read_only(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            db, output = Path(directory) / "fixture.db", Path(directory) / "out.jsonl"
            con = sqlite3.connect(db)
            con.executescript(
                """CREATE TABLE db_metadata(model int,revision int,addition int,build_timestamp text);
                INSERT INTO db_metadata VALUES(6,1,10,'2026-11-20T00:00:00Z');
                CREATE TABLE providers(id text,version text,processor text,date_captured text,input_digest text);
                INSERT INTO providers VALUES('debian','1','fixture','2026-11-20','fixture');
                CREATE TABLE vulnerability_handles(id integer,name text,provider_id text,status text,published_date text,modified_date text,withdrawn_date text,blob_id integer);
                CREATE TABLE blobs(id integer,value text);"""
            )
            for row_id, severity, status in [
                (1, "negligible", "active"),
                (2, "critical", "rejected"),
            ]:
                con.execute(
                    "INSERT INTO vulnerability_handles VALUES(?,?,?,?,?,?,?,?)",
                    (
                        row_id,
                        "CVE-2021-44228",
                        "debian",
                        status,
                        None,
                        None,
                        None,
                        row_id,
                    ),
                )
                reported_id = "CVE-2021-44228" if row_id == 1 else "cve-2021-44228"
                con.execute(
                    "INSERT INTO blobs VALUES(?,?)",
                    (
                        row_id,
                        json.dumps(
                            {
                                "id": reported_id,
                                "description": "abcdef",
                                "severities": [{"scheme": "CHMLN", "value": severity}],
                            }
                        ),
                    ),
                )
            con.commit()
            con.close()
            before = hashlib.sha256(db.read_bytes()).hexdigest()
            result = export_catalog(db, output, 3)
            records = [json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual(result["counts"]["upstreamVariants"], 2)
            self.assertEqual(result["counts"]["catalogEntries"], 1)
            self.assertEqual(result["distinctCveIds"], 1)
            self.assertEqual(result["counts"]["caseNormalizedIdentifiers"], 1)
            self.assertEqual(records[0]["variants"][1]["reportedId"], "cve-2021-44228")
            self.assertEqual(records[0]["severity"], "CRITICAL")
            self.assertEqual(
                [v["status"] for v in records[0]["variants"]], ["active", "rejected"]
            )
            self.assertTrue(
                all(v["descriptionTruncated"] for v in records[0]["variants"])
            )
            self.assertTrue(
                all(
                    v["description"] == "abc" and v["descriptionOriginalLength"] == 6
                    for v in records[0]["variants"]
                )
            )
            self.assertEqual(before, hashlib.sha256(db.read_bytes()).hexdigest())
            self.assertTrue(result["sourceUnchanged"])
            with self.assertRaises(FileExistsError):
                export_catalog(db, output)
            con = sqlite3.connect(db)
            con.execute("UPDATE db_metadata SET revision=2")
            con.commit()
            con.close()
            with self.assertRaisesRegex(ValueError, "unsupported schema"):
                export_catalog(db, Path(directory) / "wrong-schema.jsonl")
            self.assertFalse((Path(directory) / "wrong-schema.jsonl").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
