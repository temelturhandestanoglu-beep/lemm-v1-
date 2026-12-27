"""Repeat checks for the 14th series. Load local files without modifying sys.path."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
n = SimpleNamespace(**runpy.run_path(str(D/"nullveil.py")))
ref = SimpleNamespace(**runpy.run_path(str(D/"test_veil.py")))
CODE = "fp16_rgb8"


def rows(doc):
    for label,data in (("",doc),("Kapalı · ",doc["off"])):
        for i,name in enumerate(data["names"]):
            if label and name in n.v.BASE:
                continue
            yield label+name,data,i


def report(doc):
    out = ref.report(doc)
    for code in (CODE,"raw"):
        traces,steps = [],[]
        for label,data,i in rows(doc):
            def mean(region,key):
                return ref.fmt(ref.aggregate(data,code,region,key)[i])
            def total(region,key):
                return ref.aggregate(data,code,region,key)[i]
            def losses(region):
                return ref.worse(data,code,region,"trail")[i]
            r = [mean(g,"trail") for g in ("reveal","open0","open1","event1","event2")]
            traces.append([label,*r,losses("open0"),losses("open1")])
            steps.append([label,*(mean("open1",k) for k in ("change","growth","decay","flip")),
                          total("open0","new_area"),total("open1","new_area"),
                          total("open1","new_step"),total("open1","new_colour")])
        out.extend((ref.table(["Yöntem","İlk açık","Çift 1","Çift 2","Olay 1","Olay 2","1 kötü","2 kötü"],traces),
                    ref.table(["Yöntem","Değişim","Büyüme","Azalma","İşaret","Alan 1","Alan 2","RGB","Renk"],steps)))
    totals,loc = [],[]
    for label,data,i in rows(doc):
        def val(zone,metric):
            return ref.aggregate(data,CODE,zone,metric)[i]
        totals.append([label,ref.fmt(val("all","mae")),ref.fmt(val("all","temporal")),
                       ref.fmt(val("final","mae")),ref.fmt(val("final_film","mae")),
                       val("clear","new_area"),val("clear","new_step"),val("clear","new_colour"),
                       val("final","new_colour")])
        if i >= len(n.v.BASE) and data is doc:
            for zone,metric,title in (("open0","trail","İlk"),("open1","trail","İkinci"),
                                      ("open_steps","colour","Renk adımı")):
                delta,base,own,key,t,x,y = data["peaks"][CODE][zone][metric+"_growth"][i]
                loc.append([label,title,"`"+list(data["cases"])[key]+"`",t,f"{x}, {y}",
                            ref.fmt(base),ref.fmt(own),ref.fmt(delta)])
    out.append(ref.table(["Yöntem","RGB","Zaman","Son","Film","Yeni alan","Yeni RGB","Yeni renk","Son renk"],totals))
    out.append(ref.table(["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Hata","Artış"],loc))
    return out


def counts(doc):
    data = list(doc["cases"].values())
    def number(zone,field="n",code=CODE):
        return sum(z[code][zone][field] for z in data)
    a,b = number("event1"),number("event2")
    third = number("reveal")-a-b
    return dict(first=a,second=b,third=third,paired=number("open1"),
                missed=number("reveal")-number("open1"),stable=number("open1","stable_step"),
                colour=number("open1","stable_colour"),stable_raw=number("open1","stable_step","raw"),
                colour_raw=number("open1","stable_colour","raw"))


def replay(doc,case):
    size,rate,_,_,_ = case.split("/")
    w,h = map(int,size.split("x"))
    masks = n.v.scene.draw(w,h,int(rate))
    index = list(doc["cases"]).index(case)
    peaks = [{code:{} for code in n.v.CODES} for _ in range(2)]
    samples = n.measure(case,index,n.load(),masks,n.reference()["cases"][case],peaks)
    for row,rec,stat in zip(samples,(doc,doc["off"]),peaks,strict=True):
        assert row == rec["cases"][case]
        for code,groups in rec["peaks"].items():
            for zone,metrics in groups.items():
                for field,points in metrics.items():
                    for i,z in enumerate(points):
                        if z[3] == index:
                            np.testing.assert_array_equal(z,stat[code][zone][field][i])


class NullVeil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(n.OUT.read_text())
        cls.prior = n.reference()

    def test_isolated_import(self):
        before = (sys.path[:],sys.modules.get("candidates"),sys.dont_write_bytecode)
        env = {k:os.environ.get(k) for k in n.v.THREADS}
        n.load()
        self.assertEqual(before,(sys.path,sys.modules.get("candidates"),sys.dont_write_bytecode))
        self.assertEqual(env,{k:os.environ.get(k) for k in n.v.THREADS})

    def test_replay_controls(self):
        doc = self.record
        self.assertEqual(doc["sha256"],n.sources())
        self.assertEqual(doc["scene"],self.prior["scene"])
        for part in (doc,doc["off"]):
            self.assertEqual(part["names"],n.NAMES)
            self.assertEqual(list(part["cases"]),list(self.prior["cases"]))
            for case,prior in self.prior["cases"].items():
                seen = part["cases"][case]
                n.check_prior(seen,prior)
                self.assertEqual(len(bytes.fromhex(seen["outputs"])),32)
            for code,groups in self.prior["peaks"].items():
                for zone,metrics in groups.items():
                    for key,peaks in metrics.items():
                        # Zero-only event coordinates can be arbitrary in a masked argmax.
                        if key.startswith("new_"):
                            continue
                        self.assertEqual(part["peaks"][code][zone][key][:5],peaks[:5])

    def test_interrupted_openings(self):
        stages = np.array([False,True,False,True,True,True,False,True])[:,None,None]
        first = stages & ~np.roll(stages,1,axis=0)
        masks = n.masks({"reveal":first,"clear":stages})
        np.testing.assert_array_equal(np.where(masks["open0"])[0],[3])
        np.testing.assert_array_equal(np.where(masks["open1"])[0],[4])
        np.testing.assert_array_equal(np.where(masks["event1"])[0],[1])
        np.testing.assert_array_equal(np.where(masks["event2"])[0],[3])

    def test_geometry(self):
        calculated = np.zeros(5,dtype=int)
        for size in n.v.scene.SIZES:
            for hz in n.v.scene.RATES:
                z = n.masks(n.v.scene.draw(*size,hz)[-1])
                hand = np.zeros(5,dtype=int)
                for y,x in np.argwhere(z["reveal"].any(0)):
                    times = np.flatnonzero(z["reveal"][:,y,x])
                    hand[:len(times)] += 1
                    hand[3] += sum(z["clear"][t+1,y,x] for t in times)
                    hand[4] += sum(not z["clear"][t+1,y,x] for t in times)
                calculated += hand*12
        self.assertEqual(list(calculated),[16284,2484,144,16812,2100])
        for d in (self.record,self.record["off"]):
            c = counts(d)
            self.assertEqual([c[k] for k in ("first","second","third","paired","missed")],list(calculated))

    def test_age_change(self):
        for part in (self.record,self.record["off"]):
            for case in part["cases"].values():
                for code in n.v.CODES:
                    z = case[code]
                    a,b = z["open0"],z["open1"]
                    self.assertEqual(a["n"],b["n"])
                    self.assertEqual(a["n"],b["steps"])
                    growth,decay,flip = (np.array(b[k]) for k in ("growth","decay","flip"))
                    np.testing.assert_allclose(growth+decay+flip,b["change"],atol=n.v.EPS,rtol=0.)
                    np.testing.assert_allclose(growth-decay,np.array(b["trail"])-a["trail"],atol=n.v.EPS,rtol=0.)
                    for k in ("step","colour"):
                        self.assertEqual(b["new_"+k][0],0)
                        self.assertLessEqual(max(b["new_"+k]),b["stable_"+k])

    def test_document(self):
        text = (D/"NULLVEIL.md").read_text()
        for table in report(self.record):
            self.assertIn(table,text)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--show"]:
        print("\n\n".join(report(json.loads(n.OUT.read_text()))))
    elif sys.argv[1:2] == ["--case"]:
        if not __debug__:
            raise RuntimeError("Run without -O")
        doc = json.loads(n.OUT.read_text())
        for case in sys.argv[2:]:
            replay(doc,case)
            print("matched",case)
    else:
        unittest.main()
