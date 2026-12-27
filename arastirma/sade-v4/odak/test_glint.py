"""Verify the frozen Glint replay, its witnesses, and generated Turkish tables."""
import json
import os
from pathlib import Path
import runpy
import sys
import unittest
from types import SimpleNamespace
import numpy as np

D = Path(__file__).resolve().parent
g = SimpleNamespace(**runpy.run_path(str(D/"glint.py")))
ref = SimpleNamespace(**runpy.run_path(str(D/"test_veil.py")))
fmt,table = ref.fmt, ref.table
CODE = "fp16_rgb8"


def parts(doc):
    return {k:doc if k == "event" else doc[k] for k in g.G.STREAMS}


def report(doc):
    data = parts(doc)
    names = doc["names"]
    def means(labels,cols,code=CODE,counts=False):
        values = []
        for stream,zone,key in cols:
            fn = ref.worse if counts else ref.aggregate
            z = fn(data[stream],code,zone,key)
            values.append(z if counts or key.startswith("new_") else [fmt(x) for x in z])
        return table(["Yöntem",*labels],list(zip(names,*values,strict=True)))
    def primary(keys):
        return [("event",r,k) for r,k in keys]
    main = primary([("all",k) for k in ("mae","rgb","temporal","rg","bg","luma")])
    labels = ("RGB","RMS","Zaman","R−G","B−G","Y")
    out = [means(labels,main,code) for code in (CODE,"raw")]
    zones = ("motion","brake","halt","settling","glint_hair","overlap","final","final_wall","final_character")
    out.append(means(["Hareket","Fren","İlk duruş","Geçiş","Işıklı saç","Örtüşme","Son","Duvar","Karakter"],
                     primary([(z,"mae") for z in zones])))
    out.append(means(["RGB","Zaman","R−G","B−G","Işıklı saç","Örtüşme","Açılma","Son","Son zaman"],
                     primary([("all",k) for k in ("mae","temporal","rg","bg")]+
                             [("glint_hair","mae"),("overlap","mae"),("reveal","trail"),
                              ("final","mae"),("final","temporal")]),counts=True))
    for stream in ("event","character"):
        out.append(means(["Açık","Açılma","Yeni alan","Yeni RGB","Yeni renk","Son RGB","Son renk"],
                   [(stream,z,k) for z,k in (("clear","trail"),("reveal","trail"),("clear","new_area"),
                    ("clear","new_step"),("clear","new_colour"),("final","new_step"),("final","new_colour"))]))
    for tag in ("open","lit_open"):
        cols = [(stream,tag+str(i),"trail") for stream in ("event","character") for i in range(3)]
        out.append(means(["Işık 1","Işık 2","Işık 3","Koyu 1","Koyu 2","Koyu 3"],cols))
    out.append(means(["Ön 1","Ön 2","Ön 3","Boş 1","Boş 2","Boş 3","İkisi yok"],
                     [(stream,"off"+str(i),"trail") for stream in ("event","light") for i in range(3)]+
                     [("event","empty","trail")]))
    roles = ("Olay","Işık","Karakter","Duvar")
    for a,b in ((("all","mae","RGB"),("all","temporal","zaman")),
                (("all","rg","R−G"),("all","bg","B−G")),
                (("final","mae","son"),("final","temporal","son zaman"))):
        out.append(means([name+" "+k for _,_,k in (a,b) for name in roles],
                         [(stream,z,k) for z,k,_ in (a,b) for stream in g.G.STREAMS]))
    locations = []
    for j in range(len(g.BASE),len(names)):
        for title,zone,field in (("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
                                 ("Zaman","all","time_frame"),("Bölge","all","patch"),
                                 ("Işıklı saç","glint_hair","patch"),("Açılma","reveal","trail"),
                                 ("Son kare","final","frame"),("Son bölge","final","patch")):
            change,v3,own,i,t,x,y = doc["peaks"][CODE][zone][field+"_growth"][j]
            locations.append([names[j],title,"`"+list(doc["cases"])[i]+"`",t,"—" if x<0 else f"{x}, {y}",
                              fmt(v3),fmt(own),fmt(change)])
    out.append(table(["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Hata","Artış"],locations))
    return out


def spotcheck(doc,key):
    size,rate,op,phase,guide = key.split("/")
    w,h = map(int,size.split("x"))
    geo = g.G.layers(w,h,int(rate))
    idx = list(doc["cases"]).index(key)
    peaks = g.empty_peaks()
    samples = g.case(geo,op,int(phase),guide,g.load(),idx,peaks)
    for stream,d in parts(doc).items():
        assert samples[stream] == d["cases"][key]
        for code,groups in d["peaks"].items():
            for zone,summary in groups.items():
                for field,points in summary.items():
                    for i,z in enumerate(points):
                        if z[3] == idx:
                            np.testing.assert_array_equal(peaks[stream][code][zone][field][i],z)


class Glint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(g.OUT.read_text())
        cls.data = parts(cls.doc)
        cls.scenes = {(w,h,r):g.G.layers(w,h,r) for w,h in g.G.SIZES for r in g.G.RATES}

    def test_isolation(self):
        before = (sys.path[:],sys.modules.get("candidates"),sys.dont_write_bytecode)
        env = {k:os.environ.get(k) for k in g.V.THREADS}
        g.load()
        self.assertEqual(before,(sys.path,sys.modules.get("candidates"),sys.dont_write_bytecode))
        self.assertEqual(env,{k:os.environ.get(k) for k in g.V.THREADS})

    def test_sources_and_guides(self):
        self.assertEqual(self.doc["sha256"],g.sources())
        self.assertEqual(self.doc["scene"],g.G.check())
        self.assertEqual(self.doc["scene"]["sha256"],g.SCENE)
        expected = [f"{w}x{h}/{hz}/{op}/{p}/{kind}" for w,h in g.G.SIZES for hz in g.G.RATES
                    for op in g.G.NETWORKS for p in g.G.PHASES for kind in g.G.GUIDES]
        for d in self.data.values():
            self.assertEqual(d["names"],g.NAMES)
            self.assertEqual(list(d["cases"]),expected)
            self.assertEqual(len({c["inputs"] for c in d["cases"].values()}),32)
            self.assertEqual(len({c["target"] for c in d["cases"].values()}),8)
            for c in d["cases"].values():
                for k in ("inputs","controls","outputs","target"):
                    self.assertEqual(len(bytes.fromhex(c[k])),32)
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),1584)

    def test_counts_and_pairs(self):
        for name,d in self.data.items():
            for code in g.CODES:
                for zone,count in self.doc["scene"]["counts"].items():
                    self.assertEqual(sum(c[code][zone]["n"] for c in d["cases"].values()),count)
                for case in d["cases"].values():
                    for zone,row in case[code].items():
                        if "patches" in row:
                            self.assertTrue(0 < row["patches"] <= row["n"])
                        if "steps" in row:
                            for item in ("step","colour"):
                                self.assertLessEqual(max(row["new_"+item]),row["stable_"+item])
                                self.assertEqual(row["new_"+item][0],0)
                        if "new_area" in row:
                            self.assertEqual(row["new_area"][0],0)
                    self.assertEqual("trail" in case[code]["clear"],name in ("event","character"))
                    self.assertEqual("off" in case[code],name in ("event","light"))
                    if "off" in case[code]:
                        self.assertEqual(len({case[code]["off"+str(k)]["n"] for k in range(3)}),1)

    def test_gap_zero(self):
        # Evaluate both methods independently in glint.py, then verify all stored metrics.
        for d in self.data.values():
            for code in g.CODES:
                for case in d["cases"].values():
                    for region in case[code].values():
                        for value in region.values():
                            if isinstance(value,list):
                                self.assertEqual(len(value),9)
                                self.assertEqual(value[3:5],value[5:7])
                for region in d["peaks"][code].values():
                    for points in region.values():
                        self.assertEqual(points[3:5],points[5:7])

    def test_lamp_off(self):
        for images,_,zones,details in self.scenes.values():
            off = g.light_masks(details,zones)
            was_lit = np.any(images["light"] != images["blank"],axis=-1)
            fall = np.zeros_like(was_lit)
            fall[1:] = was_lit[:-1] & ~was_lit[1:] & zones["all"][1:]
            np.testing.assert_array_equal(fall,off["off0"])
            for age in range(3):
                mask = off["off"+str(age)]
                np.testing.assert_array_equal(np.argwhere(mask),np.argwhere(fall)+[age,0,0])
                for a,b in (("event","character"),("light","blank")):
                    np.testing.assert_array_equal(images[a][mask],images[b][mask])

    def test_peak_positions(self):
        for d in self.data.values():
            cases = list(d["cases"])
            for code in g.CODES:
                for zone,metrics in d["peaks"][code].items():
                    for field,points in metrics.items():
                        for j,(metric,base,val,idx,t,x,y) in enumerate(points):
                            w,h = map(int,cases[idx].split("/")[0].split("x"))
                            r = int(cases[idx].split("/")[1])
                            growth = field.endswith("_growth")
                            self.assertAlmostEqual(metric,val-base if growth else val,places=10)
                            if growth:
                                self.assertLessEqual(val,metrics[field[:-7]][j][0]+g.G.EPS)
                            self.assertTrue(4 <= t < d["cases"][cases[idx]]["frames"])
                            if "frame" in field:
                                self.assertEqual((x,y),(-1,-1))
                            else:
                                m = 7 if "patch" in field else 5
                                self.assertTrue(m <= x < w-m and m <= y < h-m)
                                masks = self.scenes[(w,h,r)][2]
                                if zone in masks:
                                    self.assertTrue(masks[zone][t,y,x])

    def test_report(self):
        doc = (D/"GLINT.md").read_text()
        for t in report(self.doc):
            self.assertIn(t,doc)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--show"]:
        print("\n\n".join(report(json.loads(g.OUT.read_text()))))
    elif sys.argv[1:2] == ["--case"]:
        if not __debug__:
            raise RuntimeError("Run without -O")
        doc = json.loads(g.OUT.read_text())
        for key in sys.argv[2:]:
            spotcheck(doc,key)
            print("verified",key)
    else:
        unittest.main()
