"""Özetleri ve bağımsız açılabilen arşivi sınar."""
import csv
import io
import json
import unittest
import overview26 as o


B = "evidence/rb26b_matrix.json"


def batch(index):
    doc = json.loads((o.D/B).read_bytes())
    rows = doc["results"]
    for name in ("slope","secant","tangent"):
        del rows[name]
    text = json.dumps(doc)
    for name in ("origin","contour","orbit"):
        text = text.replace('"'+name+'"','"'+index+name+'"')
    return text.encode()


class Overview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {B:(o.D/B).read_bytes()}
        cls.first = o.collect(cls.files)["methods"]

    def test_first(self):
        self.assertEqual(len(self.first),8)
        e = self.first["echo"]
        self.assertEqual([len(g["cases"]) for g in e.values()],[8,12,16])
        self.assertEqual([sum(x[i]>0 for x in e["fringe"]["cases"].values()) for i in range(3)],[0,12,7])
        self.assertEqual(sum(g["new"]["scene_colour"] for g in e.values()),9300)
        self.assertEqual(e["fringe"]["peaks"][1]["pixel"]["delta"],63925)
        hit = self.first["tangent"]["fringe"]["peaks"][1]["pixel"]
        self.assertEqual((hit["tag"],hit["delta"]),("alt/cool_near/offset",1445))

    def test_ratio_and_csv(self):
        self.assertEqual(o.pct(-50,-20),-37.5)
        self.assertIsNone(o.pct(2,-100))
        self.assertIsNone(o.pct(None,0))
        data = o.collect(self.files)
        rows = list(csv.reader(io.StringIO(o.spreadsheet(data).decode("utf-8-sig")),delimiter=";"))
        self.assertEqual(len(rows),8*36+1)
        for m,g,k,*values in rows[1:]:
            self.assertEqual(len(values),6)
            if m=="echo":
                self.assertEqual(values[3:],["0"]*3)
            if m=="V3":
                self.assertEqual(values[:3],["0"]*3)

    def test_extensions(self):
        files = dict(self.files)
        for k,n in (("c",11),("d",14),("e",17)):
            files[f"evidence/rb26{k}_matrix.json"] = batch(k)
            data = o.collect(files)
            self.assertEqual(len(data["methods"]),n)
            self.assertEqual(data["methods"]["echo"],self.first["echo"])
            self.assertEqual(data["series"][k+"orbit"],"rb26"+k)

    def test_frozen_peer(self):
        path="evidence/rb27a_matrix.json"
        files=o.discover(o.D)
        self.assertIn(path,files)
        self.assertEqual(len(o.collect(files)["methods"]),20)
        doc=json.loads(files[path])
        doc["results"]["filament"]["camera"]["new"]["scene_step"]+=1
        with self.assertRaises(ValueError):
            o.collect({**files,path:json.dumps(doc).encode()})

    def test_reject_changes(self):
        for group in ("count","reference","control","peak","percent"):
            doc = json.loads(batch("c"))
            part = doc["results"]["corbit"]["camera"]
            if group=="count":
                part["n"] -= 1
            elif group=="reference":
                doc["sources"]["evidence/fix26_old.json"]="x"
            elif group=="control":
                doc["results"]["echo"]["fringe"]["new"]["scene_step"] += 1
            elif group=="peak":
                part["worst_step"]["patch"]["delta"] += 1
            else:
                part["mae"]["percent"]["invalid"] = 0
            with self.subTest(field=group), self.assertRaises(ValueError):
                o.collect({**self.files,"evidence/rb26c_matrix.json":json.dumps(doc).encode()})

    def test_archive(self):
        files = o.discover(o.D)
        bundle = o.payload(files)
        self.assertEqual(set(bundle),{*files,o.TITLE+".csv",o.TITLE+".html","overview26.py","test_overview26.py"})
        html = bundle[o.TITLE+".html"].decode()
        self.assertNotIn("https:",html)
        raw = html.split('id="dataset">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw),o.collect(files))
        blob = o.package(bundle)
        o.audit(blob,bundle)
        with self.assertRaises(ValueError):
            o.audit(blob,{**bundle,B:b""})
        self.assertEqual(blob,o.package(bundle))


if __name__=="__main__":
    unittest.main()
