"""Read-only checks of the report inputs, weighted metrics and both export formats."""
import csv
from html.parser import HTMLParser
import io
import json
import sys
import unittest
from unittest.mock import patch

import durum35 as r


class Layout(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cols = 0
        self.links = []
        self.labels = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.cols = 0
        if tag in ("th", "td"):
            self.cols += 1
        if tag == "a":
            self.links.append(a["href"])
        if tag == "option":
            self.labels.append(a["value"])

    def handle_endtag(self, tag):
        if tag == "tr":
            self.rows.append(self.cols)


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.preview = not (r.E/"mast35_review.json").exists()
        cls.doc = r.gather(cls.preview)

    def test_groups(self):
        items = self.doc["cases"]
        methods = self.doc["methods"]
        self.assertEqual(len(items), 52)
        self.assertEqual(sum(z["n"] for z in items.values()), 613080)
        self.assertEqual(len(methods), 11 if self.preview else 14)
        for k, row in methods.items():
            self.assertEqual(r.weighted(list(items.values()), k), row["means"])
            if k not in ("V3", "pinion"):
                c = row["pair"]
                self.assertEqual(c["added"]-c["gone"], row["steps"]-methods["pinion"]["steps"])
        v = methods["V3"]["means"]
        self.assertEqual(r.percent(v["mae"], methods["skeg"]["means"]["mae"]), "%71,266")
        self.assertEqual(methods["heddle"]["steps"], 17188)
        self.assertEqual(methods["axle"]["halo"], methods["pinion"]["halo"]+1)

    def test_tampered_totals_and_reference(self):
        doc, part = (json.loads((r.E/("rudder34_"+label+".json")).read_bytes()) for label in ("review", "44"))
        doc["totals"]["skeg"]["means"]["temporal"] += 1e-9
        with self.assertRaisesRegex(ValueError, "skeg"):
            r.check_suite(doc, part, r.SUITES["rudder34"])
        part["groups"]["light"]["records"].clear()
        with self.assertRaisesRegex(ValueError, "44"):
            r.check_suite(doc, part, r.SUITES["rudder34"])

    def test_dark(self):
        a = self.doc["brake"]
        self.assertEqual((a["V3"]["n"], a["V3"]["scene_stable"]), (46752, 11540))
        self.assertEqual(r.percent(a["V3"]["energy"], a["tiller"]["energy"], 2), "%27,77")
        self.assertEqual(a["tiller"]["scene_jump"]-a["heddle"]["scene_jump"], 2433-485)
        raw = json.loads((r.E/"rudder34brake.json").read_bytes())
        raw["totals"]["all"]["dark_same"]["tiller"]["n"] = 11540
        with self.assertRaises(ValueError):
            r.braking(raw)

    def test_drift(self):
        d = self.doc["drift"]
        self.assertEqual(len(d["lost"]), 3)
        self.assertEqual(sum(row["n"] for row in d["records"].values()), 196824)
        self.assertEqual(d["totals"]["pinion"]["new"], {"halo": 1221, "scene_colour": 4783})
        raw = json.loads((r.E/"drift31_review.json").read_bytes())
        raw["records"]["alt/exact/early"]["values"]["pinion"]["windows"]["stop"]["means"]["temporal"] = 99
        with self.assertRaisesRegex(ValueError, "Duruş"):
            r.drift(raw)

    def test_csv(self):
        text = r.export(self.doc)
        self.assertTrue(text.startswith("\ufeff"))
        header, *rows = csv.reader(io.StringIO(text[1:]), delimiter=";")
        self.assertEqual(len(header), 16)
        self.assertTrue(all(len(row) == len(header) for row in rows))
        self.assertEqual(len(rows), 52*len(self.doc["methods"])+24+(5 if self.preview else 8))
        drift = [row for row in rows if row[0] == "Drift ilk sınav"]
        self.assertEqual({row[4] for row in drift}, {"V3", "Pinion"})
        self.assertEqual(sum(int(z[10]) for z in drift), 4783)
        self.assertEqual(sum(int(z[11]) for z in drift), 1221)
        self.assertEqual(sum(int(z[6]) for z in rows if z[0] == "52 koşul" and z[4] == "V3"), 3065400)

    def test_html(self):
        page = r.render(self.doc)
        layout = Layout()
        layout.feed(page)
        layout.close()
        self.assertIn(r.TITLE+".csv", layout.links)
        self.assertTrue(all(i > 2 for i in layout.rows))
        self.assertEqual(set(layout.labels), set(self.doc["methods"])-{"V3"})
        self.assertIn("%71,266", page)
        self.assertNotIn("%71,267", page)
        if self.preview:
            self.assertNotIn("Cut", page)
        else:
            self.assertIn("Cut",page)
            self.assertIn("%41,99 azalma",page)
            self.assertIn("%24,87 artış",page)
            self.assertIn("6.184",page)
            self.assertEqual(self.doc["brake"]["davit"]["energy"],228407)
            self.assertEqual(self.doc["brake"]["cleat"]["scene_jump"],1853)
        self.assertIn("V3 kullanımda kalıyor", page)
        self.assertIn("güvenilir bir tarih yok", page)
        self.assertIn("11.540", page)
        self.assertIn("46.752", page)
        self.assertEqual("Ön izleme" in page, self.preview)
        self.assertEqual("Cleat" in page, not self.preview)
        values = json.loads(page.split("const values=", 1)[1].split(";\n", 1)[0])
        self.assertEqual(list(values), layout.labels)
        for key, item in values.items():
            self.assertIn(r.number(self.doc["methods"][key]["steps"]), item["story"])

    def test_preview_location(self):
        with patch.object(sys, "argv", ["durum35.py", "/workspace", "--preview"]), \
                patch.object(r, "gather", side_effect=AssertionError("no output")):
            with self.assertRaisesRegex(ValueError, "scratch"):
                r.main()


if __name__ == "__main__":
    unittest.main()
