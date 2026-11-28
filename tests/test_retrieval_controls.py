"""Offline tests for blinded retrieval control generation."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_retrieval_controls import DayList, build


class RetrievalControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.day_file = self.root / "context/2026-11-24/index.html"
        self.day_file.parent.mkdir(parents=True)
        self.day_file.write_text('''<!doctype html><html lang="en-GB"><main><ul>
<li><a href="a1b2.html#turn-1">SEND reform debate</a> · Commons · 2 turns</li>
<li><a href="../2026-11-24/c3d4.html#turn-1">Oral questions</a> · Lords · 1 turns</li>
</ul></main></html>''', encoding="utf-8")
        self.output = self.root / "static/deep/mount/controls"
        self.public_url = "https://example.test/nested/site/controls/"
        self.base_url = "https://example.test/nested/site/context/2026-11-24/index.html"

    def test_four_blinded_conditions_keep_visible_evidence_and_order_equivalent(self):
        manifest, operator = build(self.day_file, self.base_url, self.output, self.public_url)
        self.assertEqual(2, manifest["section_count"])
        self.assertTrue(operator.is_relative_to(self.root))
        self.assertFalse(operator.parent == self.output)
        self.assertEqual(4, len(manifest["conditions"]))
        ids = {row["id"] for row in manifest["conditions"]}
        self.assertEqual({"html_absolute", "html_relative", "json_absolute", "json_relative"}, ids)
        files = {row["id"]: self.output / row["file"] for row in manifest["conditions"]}
        for row in manifest["conditions"]:
            import uuid
            uuid.UUID(Path(row["file"]).stem, version=4)
        absolute = json.loads(files["json_absolute"].read_text())["sections"]
        relative = json.loads(files["json_relative"].read_text())["sections"]
        self.assertEqual(absolute[0]["destination"], urljoin(self.public_url, relative[0]["destination"]))
        self.assertEqual(absolute[1]["destination"], urljoin(self.public_url, relative[1]["destination"]))
        self.assertEqual(["SEND reform debate", "Oral questions"], [r["title"] for r in absolute])
        self.assertEqual(["Commons", "Lords"], [r["house"] for r in absolute])
        self.assertEqual([2, 1], [r["turn_count"] for r in absolute])
        self.assertIn("SEND reform debate", files["html_absolute"].read_text())
        self.assertNotIn("html_absolute", files["html_absolute"].read_text())
        self.assertNotIn("condition_mapping", files["json_relative"].read_text())
        op = json.loads(operator.read_text())
        self.assertEqual(manifest["semantic_sha256"], op["equivalence"]["semantic_sha256"])
        self.assertEqual(4, len(op["condition_mapping"]))

    def test_serialised_html_and_json_resolve_to_the_same_rows(self):
        manifest, _ = build(self.day_file, self.base_url, self.output, self.public_url)
        all_rows = []
        for condition in manifest["conditions"]:
            source = self.output / condition["file"]
            if source.suffix == ".json":
                rows = json.loads(source.read_bytes())["sections"]
            else:
                parser = DayList()
                parser.feed(source.read_text())
                parser.close()
                rows = [{**i, "destination": i["href"]} for i in parser.items]
            all_rows.append([(r["title"], r["house"], r["turn_count"],
                              urljoin(self.public_url, r["destination"])) for r in rows])
        self.assertTrue(all(rows == all_rows[0] for rows in all_rows))
        with self.assertRaisesRegex(ValueError, "outside"):
            build(self.day_file, self.base_url, self.output, self.public_url, self.output / "operator.json")

    def test_malformed_markup_fails(self):
        self.day_file.write_text('<ul><li><a href="x.html">Missing details</a></li></ul>', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not match"):
            build(self.day_file, self.base_url, self.output, self.public_url)

    def test_cross_origin_relative_destination_fails_closed(self):
        self.day_file.write_text('<ul><li><a href="https://other.test/x.html">Other</a> · Commons · 1 turns</li></ul>',
                                 encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "share the canonical day-list origin"):
            build(self.day_file, self.base_url, self.output, self.public_url)

    def test_public_url_must_share_origin_and_be_a_directory(self):
        with self.assertRaisesRegex(ValueError, "share an origin"):
            build(self.day_file, self.base_url, self.output, "https://cdn.test/controls/")
        with self.assertRaisesRegex(ValueError, "end with '/'"):
            build(self.day_file, self.base_url, self.output, "https://example.test/controls")


if __name__ == "__main__":
    unittest.main()
