import csv
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/map-open-data/scripts/map_open_data.py"
RING = [[0, 0], [1, 0], [1, 1], [0, 0]]


def feature(code, name):
    return {
        "type": "Feature",
        "properties": {"code": code, "name": name},
        "geometry": {"type": "Polygon", "coordinates": [RING]},
    }


class MapOpenDataTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.csv_file = self.directory / "data.csv"
        self.geojson = self.directory / "regions.geojson"
        self.aliases = self.directory / "aliases.json"
        self.output = self.directory / "result"

    def prepare(self, csv_text, features, aliases=None):
        self.csv_file.write_text(csv_text, encoding="utf-8")
        self.geojson.write_text(
            json.dumps({"type": "FeatureCollection", "features": features}),
            encoding="utf-8",
        )
        if aliases is not None:
            self.aliases.write_text(json.dumps(aliases), encoding="utf-8")

    def build(self, *extra):
        command = [
            sys.executable, str(SCRIPT), "build",
            "--csv", str(self.csv_file), "--geojson", str(self.geojson),
            "--csv-key", "region", "--geo-key", "code", "--value-column", "value",
            "--label-property", "name", "--out-dir", str(self.output),
        ]
        if self.aliases.exists():
            command.extend(["--aliases", str(self.aliases)])
        return subprocess.run(command + list(extra), text=True, capture_output=True, check=False)

    def report(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.output / "map.html").is_file())
        self.assertTrue((self.output / "review.csv").is_file())
        return json.loads((self.output / "report.json").read_text(encoding="utf-8"))

    def test_exact_string_ids_zero_value_and_missing_leading_zero(self):
        self.prepare(
            "region,value\n01001,0\n1003,12\n99999,2\n",
            [feature("01001", "Autauga"), feature("01003", "Baldwin")],
        )
        report = self.report(self.build())
        self.assertEqual(report["counts"], {
            "input_rows": 3, "matched_rows": 1, "review_rows": 2,
            "total_features": 2, "unmatched_features": 1,
        })
        match = report["features"][0]["match"]
        self.assertEqual((match["key"], match["row_number"], match["value"]), ("01001", 2, 0))
        self.assertEqual(report["rows"][1]["status"], "unmatched")
        self.assertIn("01003", report["rows"][1]["detail"])
        self.assertIsNone(report["features"][1]["match"])

    def test_confirmed_alias_and_same_name_ambiguity(self):
        self.prepare(
            "region,value\nCidade Nova,42\nBom Jesus,3\n",
            [feature("A1", "Cidade Nova"), feature("B1", "Bom Jesus"), feature("B2", "Bom Jesus")],
            {"Cidade Nova": "A1"},
        )
        report = self.report(self.build())
        self.assertEqual(report["rows"][0]["method"], "alias")
        self.assertEqual(report["rows"][1]["status"], "ambiguous")
        self.assertIn("B1", report["rows"][1]["detail"])
        self.assertIn("B2", report["rows"][1]["detail"])

    def test_repeated_claim_does_not_use_last_row_even_if_other_value_is_invalid(self):
        self.prepare(
            "region,value\nA,7\nCity,NaN\nB,4\nB,9\n",
            [feature("A", "City"), feature("B", "Town")],
            {"City": "A"},
        )
        report = self.report(self.build())
        self.assertEqual(report["counts"]["matched_rows"], 0)
        self.assertEqual([row["status"] for row in report["rows"]],
                         ["duplicate", "invalid_value", "duplicate", "duplicate"])

    def test_repeated_geo_id_reports_ambiguity(self):
        self.prepare("region,value\nD,3\n", [feature("D", "East"), feature("D", "West")])
        report = self.report(self.build())
        self.assertEqual(report["rows"][0]["status"], "ambiguous")
        self.assertEqual(report["counts"]["unmatched_features"], 2)

    def test_multiline_records_keep_physical_source_line(self):
        self.prepare('region,value,note\nA,4,"line 1\nline 2"\n\nB,9,z\n',
                     [feature("A", "A"), feature("B", "B")])
        report = self.report(self.build())
        self.assertEqual([row["row_number"] for row in report["rows"]], [2, 5])

    def test_report_and_map_preserve_input_but_csv_and_html_are_safe(self):
        label = "</script><img src=x onerror=alert(1)>"
        self.prepare("region,value\nA,4\n=1+1,+SUM(1)\n", [feature("A", label)])
        report = self.report(self.build("--title", label))
        self.assertEqual(report["title"], label)
        self.assertEqual(report["features"][0]["label"], label)
        self.assertNotIn("geometry", report["features"][0])
        page = (self.output / "map.html").read_text(encoding="utf-8")
        self.assertNotIn(label, page)
        self.assertIn(r"\u003c/script\u003e", page)
        self.assertNotIn("__MAP_PAYLOAD__", page)
        with (self.output / "review.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["key"], "'=1+1")
        self.assertEqual(rows[0]["raw_value"], "'+SUM(1)")

    def test_invalid_input_leaves_existing_output_untouched(self):
        self.prepare("region,value\nA,2\n", [feature("A", "A")])
        self.assertEqual(self.build().returncode, 0)
        original = (self.output / "report.json").read_bytes()
        rerun = self.build()
        self.assertNotEqual(rerun.returncode, 0)
        self.assertEqual((self.output / "report.json").read_bytes(), original)
        self.output = self.directory / "new-result"
        self.prepare("region,value\nA\n", [feature("A", "A")])
        malformed = self.build()
        self.assertNotEqual(malformed.returncode, 0)
        self.assertRegex(malformed.stderr, re.compile("row 2|line 2", re.IGNORECASE))
        self.assertFalse(self.output.exists())

    def test_unsupported_geometry_has_actionable_error(self):
        point = feature("A", "A")
        point["geometry"] = {"type": "Point", "coordinates": [1, 1]}
        self.prepare("region,value\nA,2\n", [point])
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Polygon", result.stderr)
        self.assertFalse(self.output.exists())

    def test_ring_requires_three_distinct_xy_positions(self):
        region = feature("A", "A")
        region["geometry"]["coordinates"] = [[[0, 0, 0], [1, 0, 1], [1, 0, 2], [0, 0, 0]]]
        self.prepare("region,value\nA,2\n", [region])
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("distinct", result.stderr)
        self.assertFalse(self.output.exists())

    def test_underflow_is_not_interpreted_as_zero(self):
        self.prepare(
            "region,value\nA,1e-999\nB,0e-999\n", [feature("A", "A"), feature("B", "B")]
        )
        report = self.report(self.build())
        self.assertEqual(report["rows"][0]["status"], "invalid_value")
        self.assertEqual(report["rows"][0]["raw_value"], "1e-999")
        self.assertEqual(report["features"][1]["match"]["value"], 0)


if __name__ == "__main__":
    unittest.main()
