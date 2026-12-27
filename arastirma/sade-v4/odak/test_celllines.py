"""Check stored event addresses, old bit-for-bit summaries and diagnostic tables."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import json
import os
import runpy
import sys
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"celllines.py")))


def fmt(x):
    return f"{x:.5f}".replace(".",",")


def table(headers,rows):
    return "\n".join("| "+" | ".join(map(str,row))+" |" for row in
                     (headers,["---"]+["---:"]*(len(headers)-1),*rows))


def report(doc):
    names = doc["names"]
    normal = doc["groups"]["normal"]
    result = []
    for code in ("fp16_rgb8","raw"):
        rows = []
        for ref in c.REFS:
            for name in c.PAIR:
                z = doc["pairs"][ref][name]["stats"][code]
                rows.append([ref,name,*[z[k] for k in ("before","removed","kept","introduced","after",
                                                     "decreased","increased")]])
        result.append(table(["Grup","Temel","Önce","Gitti","Kaldı","Yeni","Sonra","Azaldı","Arttı"],rows))
    for code in ("fp16_rgb8","raw"):
        rows = []
        for ref in c.REFS:
            r = normal[code][ref]
            for j,n in enumerate(names):
                rows.append([ref,n,fmt(r["step"][j]),r["step_worse"][j],fmt(r["peak_step"][j]),
                             r["new_over1"][j],r["new_over2"][j],fmt(r["new_peak"][j]),
                             fmt(r["colour"][j]),fmt(r["tail"][j])])
        result.append(table(["Grup","Yol","Adım RMS","Kötü","Tepe","Sabit >1","Sabit >2",
                             "Sabit tepe","Renk RMS","Kuyruk"],rows))
    rows = []
    for ref,records in doc["pairs"].items():
        for name,row in records.items():
            for label in ("removed","kept","introduced","growth","after_peak"):
                if label not in row["extremes"]:
                    continue
                a = row["extremes"][label]["sample"]
                levels = np.max(np.abs(a["display"]),axis=-1)
                rows.append([ref,name,label,"`"+a["case"]+"`",a["kind"],a["frame"],f'{a["x"]}, {a["y"]}',*levels])
    result.append(table(["Grup","Temel","Olay","Koşul","Fark","Kare","x, y","V3","Shield","Önce","Sonra"],rows))
    rows = []
    for scope,region in doc["regions"].items():
        values = []
        for ref in c.REFS:
            s = region["fp16_rgb8"][ref]["new_over1"]
            for method in c.PAIR:
                values.append(f"{s[names.index(method)]} → {s[names.index(method+'_cell')]}")
        rows.append([scope,region["n"],*values])
    result.append(table(["Bölge","Koşul","Hue Flint","Hue Jasper","Empty Flint","Empty Jasper"],rows))
    return result


class CellLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(c.OUT.read_text())

    def test_legacy(self):
        c.check_original(self.doc)
        self.assertEqual(len(set(self.doc["cases"])),192)
        self.assertTrue(all("/normal/" in k for k in self.doc["cases"]))
        self.assertEqual(Counter(k.split("/")[0] for k in self.doc["cases"]),
                         Counter(filament=32,transverse=128,oblique=32))
        self.assertEqual(self.doc["groups"]["normal"]["fp16_rgb8"]["hue"]["stable"],11932)
        self.assertEqual(self.doc["groups"]["normal"]["fp16_rgb8"]["empty"]["stable"],24738)

    def test_counts(self):
        stable = np.array([1,1,1,1,1,0],bool)
        a = np.asarray([2.,0.,3.,2.,2.,4.])
        b = np.asarray([0.,2.,2.,2.,3.,0.])
        self.assertEqual(c.pair_stats(a,b,stable),dict(n=6,stable=5,before=4,after=4,kept=3,
                    removed=1,introduced=1,decreased=1,increased=1,same=1))
        for ref,records in self.doc["pairs"].items():
            for name,r in records.items():
                self.assertEqual(sum(r["step_cases"].values()),192)
                z = r["stats"]["fp16_rgb8"]
                events = r["events"]
                keys = {(a["case"],a["frame"],a["x"],a["y"],a["kind"]) for a in events}
                self.assertEqual(len(keys),len(events))
                total = Counter(p["status"] for p in events)
                for tag in ("removed","introduced","kept"):
                    self.assertEqual(total[tag],z[tag])
                for j,path in ((2,name),(3,name+"_cell")):
                    s = self.doc["groups"]["normal"]["fp16_rgb8"][ref]
                    ix = c.NAMES.index(path)
                    active = [p for p in events if max(map(abs,p["display"][j]))>1]
                    self.assertEqual(len(active),s["new_over1"][ix])
                    self.assertEqual(sum(max(map(abs,p["raw"][j]))>1.+c.EPS for p in active),s["raw_over1_at_new"][ix])
                    self.assertEqual(sum(max(map(abs,p["raw"][0]))<c.EPS for p in active),s["raw_stable_at_new"][ix])
                    self.assertEqual(max((max(map(abs,p["display"][j])) for p in active),default=0),s["new_peak"][ix])
                for p in events:
                    levels = np.max(np.abs(p["display"]),axis=-1)
                    self.assertEqual(levels[0],0)
                    self.assertEqual(p["status"],"introduced" if levels[2]<=1 else "removed" if levels[3]<=1 else "kept")
                    self.assertEqual(p["kind"]=="hue",ref=="hue")
                    self.assertIn(p["case"],self.doc["cases"])
                for tag,peak in r["extremes"].items():
                    a = np.max(np.abs(peak["sample"]["display"]),axis=-1)
                    self.assertEqual(peak["value"],a[3]-a[2] if tag=="growth" else
                                     a[2] if tag in ("before_peak","removed") else a[3])

    def test_sources_and_coordinates(self):
        before = (sys.path[:],sys.dont_write_bytecode,sys.modules.get("filament"))
        env = {k:os.environ.get(k) for k in c.THREADS}
        with c.libraries() as (lines,cell,lock):
            self.assertEqual(c.sources(lines),self.doc["inputs"])
            f = lines.filament
            h = f.load(c.ROOT/"omuz/transverse.py")
            q = f.load(c.ROOT/"koruma/quiet/quiet.py")
            indexes = {}
            for key in self.doc["cases"]:
                suite,suffix = key.split("/",1)
                _,x,y,at = c.coordinates(suite,suffix,f,h,lines.oblique,q)
                indexes[key] = {(int(a),int(b)):int(t) for a,b,t in zip(x,y,at,strict=True)}
            for records in self.doc["pairs"].values():
                for rec in records.values():
                    for a in rec["events"]+[v["sample"] for v in rec["extremes"].values()]:
                        at = indexes[a["case"]][a["x"],a["y"]]
                        self.assertEqual(a["frame"],at+a["age"])
                        self.assertTrue(-3<=a["age"]<=8)
        self.assertEqual(before,(sys.path,sys.dont_write_bytecode,sys.modules.get("filament")))
        self.assertEqual(env,{k:os.environ.get(k) for k in c.THREADS})

    def test_report(self):
        text = (D/"CELLLINES.md").read_text()
        for block in report(self.doc):
            self.assertIn(block,text)


if __name__=="__main__":
    if sys.argv[1:]==["--report"]:
        print("\n\n".join(report(json.loads(c.OUT.read_text()))))
    else:
        unittest.main()
