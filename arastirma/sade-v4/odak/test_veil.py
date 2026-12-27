"""Independent checks and deterministic report tables for the 3.00 veil measurements."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
v = SimpleNamespace(**runpy.run_path(str(D/"veil.py")))
SC = v.scene


def fmt(x):
    return f"{x:.4f}".replace(".",",")


def table(columns, rows):
    def line(fields):
        return "| "+" | ".join(map(str,fields))+" |"
    return "\n".join((line(columns),line(["---"]+["---:"]*(len(columns)-1)),*(line(z) for z in rows)))


def aggregate(doc, code, region, field):
    rows = [c[code][region] for c in doc["cases"].values()]
    z = np.array([r[field] for r in rows])
    weights = np.array([r["n"] for r in rows])
    if field.startswith(("new_","stable_")) or field == "steps":
        return z.sum(0)
    if field in ("rgb","temporal"):
        return np.sqrt(np.average(z**2,axis=0,weights=weights))
    return np.average(z,axis=0,weights=weights)


def worse(doc, code, region, field):
    z = np.array([c[code][region][field] for c in doc["cases"].values()])
    return (z > z[:,:1]+SC.EPS).sum(0)


def report(doc):
    out = []
    code = "fp16_rgb8"
    names = doc["names"]
    def rows(group, fields):
        return [[name,*(fmt(aggregate(doc,encoding,group,k)[i]) for k in fields)]
                for i,name in enumerate(names)]
    for encoding in (code,"raw"):
        out.append(table(["Yöntem","RGB","RMS","Zaman","R−G","B−G","Y"],
                         rows("all",("mae","rgb","temporal","rg","bg","luma"))))
    encoding = code
    zones = ("motion","first_stop","second_stop","brake","overlap","final","final_wall","final_film","last")
    out.append(table(["Yöntem","Hareket","İlk duruş","İkinci duruş","Fren","Üst üste","Son sabit","Duvar","Film","Son kare"],
                     [[n,*(fmt(aggregate(doc,code,g,"mae")[i]) for g in zones)] for i,n in enumerate(names)]))
    cols = (("all","mae"),("all","temporal"),("all","rg"),("all","bg"),("overlap","mae"),
            ("reveal","trail"),("final","mae"),("final","temporal"),("last","mae"))
    out.append(table(["Yöntem","RGB","Zaman","R−G","B−G","Üst üste","Açılma","Son sabit","Son zaman","Son kare"],
                     [[n,*(worse(doc,code,g,k)[i] for g,k in cols)] for i,n in enumerate(names)]))
    pairs = (("clear","new_area"),("clear","new_step"),("clear","new_colour"),
             ("final","new_step"),("final","new_colour"))
    out.append(table(["Yöntem","İlk açık","Açık","Yeni alan","RGB","Renk","Son RGB","Son renk"],
                     [[n,*(fmt(aggregate(doc,code,g,"trail")[i]) for g in ("reveal","clear")),
                       *(aggregate(doc,code,g,k)[i] for g,k in pairs)] for i,n in enumerate(names)]))
    cases = list(doc["cases"])
    p = doc["peaks"][code]
    loc = []
    for j in range(len(v.BASE),len(names)):
        for name,g,k in (("Piksel","all","pixel"),("Kare","all","frame"),("Zaman","all","time_frame"),
                         ("Bölge","all","patch"),("Renk","all","colour"),("Son kare","final","frame"),
                         ("Son bölge","final","patch"),("Son renk","final","colour")):
            delta,base,value,idx,t,x,y = p[g][k+"_growth"][j]
            loc.append([names[j],name,"`"+cases[idx]+"`",t,"—" if x < 0 else f"{x}, {y}",
                        fmt(base),fmt(value),fmt(delta)])
    out.append(table(["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Hata","Artış"],loc))
    return out


def spotcheck(doc,key):
    w,rate,op,phase,kind = key.split("/")
    w,h = map(int,w.split("x"))
    images,wall,guides,blanks,zones = SC.draw(w,h,int(rate))
    models = v.load_models()
    a = v.stream(images,guides[kind],op,int(phase),models,True)
    b = v.stream(wall,blanks[kind],op,int(phase),models,False)
    peaks = {c:{} for c in v.CODES}
    index = list(doc["cases"]).index(key)
    row = v.score(a,b,guides["dominant"],zones,images,index,peaks)
    assert row == doc["cases"][key]
    for code,stats in doc["peaks"].items():
        for tag,columns in stats.items():
            for field,rows in columns.items():
                for i,r in enumerate(rows):
                    if r[3] == index:
                        np.testing.assert_array_equal(r,peaks[code][tag][field][i])


class Veil(unittest.TestCase):
    def test_import_state(self):
        paths, modules = sys.path[:], sys.modules.get("candidates")
        old = {k:os.environ.get(k) for k in v.THREADS}
        v.load_models()
        with self.assertRaises(FileNotFoundError):
            v.load_path("absent_veil_fixture.py")
        self.assertEqual(paths,sys.path)
        self.assertIs(modules,sys.modules.get("candidates"))
        self.assertEqual(old,{k:os.environ.get(k) for k in v.THREADS})

    def test_bilinear(self):
        y,x = np.indices((7,8))
        z = np.stack((x,y,2.*x-y),axis=-1)
        mv = np.broadcast_to([.25,-.625],(7,8,2))
        u,w = np.minimum(x+.25,7.), np.maximum(y-.625,0.)
        expected = np.stack((u,w,2.*u-w),axis=-1)
        np.testing.assert_array_equal(v.warp(z,mv),expected)
        np.testing.assert_array_equal(v.warp(z[:,:,None,:],mv)[:,:,0],expected)

    def test_signed_patch(self):
        a = np.random.default_rng(8501).normal(size=(2,10,12,3,3))
        z = v.patch(a)
        for i in range(6):
            for j in range(8):
                ref = np.sqrt((a[:,i:i+5,j:j+5].mean((1,2))**2).mean(-1))
                np.testing.assert_allclose(z[:,i,j],ref,rtol=0.,atol=1.e-12)

    def test_paired_extrema(self):
        holder = {}
        v.extrema(holder,"m",np.array([[3.,5.],[9.,10.],[0.,4.]]),
                  np.array([[1,4,3],[2,8,6],[3,7,5]]),12)
        self.assertEqual(holder["m"][1].tolist(),[10.,9.,10.,12.,2.,6.,8.])
        self.assertEqual(holder["m_growth"][1].tolist(),[4.,0.,4.,12.,3.,5.,7.])

    def test_step_threshold(self):
        z = np.zeros((2,1,2,2,3))
        z[1,0,:,1,0] = [1,2]
        valid = np.zeros(z.shape[:3],bool)
        valid[-1] = True
        rows = {}
        v.events(rows,z,valid,{},0)
        self.assertEqual(rows["new_colour"],[0,1])
        self.assertEqual(rows["new_step"],[0,1])

    def test_json_record_shape(self):
        # Exercise hashing and JSON conversion without evaluating any display model.
        x,wall,motion,_,zones = SC.draw(32,18,36)
        repeat = lambda rgb: np.broadcast_to(rgb[...,None,:], (*rgb.shape[:3],len(v.NAMES),3))
        fig = (repeat(x),x,"frame")
        vacant = (repeat(wall),None,"wall")
        peaks = {k:{} for k in v.CODES}
        result = v.score(fig,vacant,motion["dominant"],zones,x,0,peaks)
        self.assertEqual(result,json.loads(json.dumps(result,allow_nan=False)))
        for name in ("target","controls","outputs"):
            self.assertEqual(len(bytes.fromhex(result[name])),32)
        for code in v.CODES:
            for z in zones:
                self.assertFalse(any(result[code][z]["mae"]))
                self.assertFalse(any(result[code][z]["temporal"]))
            self.assertFalse(any(result[code]["clear"]["new_area"]))

    def test_record(self):
        doc = json.loads(v.OUT.read_text())
        self.assertEqual(doc["sha256"],v.sources())
        self.assertEqual(doc["scene"],SC.check())
        self.assertEqual(doc["scene"]["sha256"],v.LOCK)
        self.assertEqual(doc["names"],v.NAMES)
        keys = [f"{w}x{h}/{hz}/{op}/{phase}/{guide}" for w,h in SC.SIZES for hz in SC.RATES
                for op in SC.NETWORKS for phase in SC.PHASES for guide in SC.GUIDES]
        self.assertEqual(keys,list(doc["cases"]))
        self.assertEqual(sum(c["frames"] for c in doc["cases"].values()),doc["scene"]["frames"])
        for row in doc["cases"].values():
            for field in ("inputs","blank","controls","outputs","target"):
                self.assertEqual(len(bytes.fromhex(row[field])),32)
        self.assertEqual(len({c["inputs"] for c in doc["cases"].values()}),len(keys))
        self.assertEqual(len({c["target"] for c in doc["cases"].values()}),8)
        for code in v.CODES:
            for zone,n in doc["scene"]["counts"].items():
                self.assertEqual(sum(c[code][zone]["n"] for c in doc["cases"].values()),n)
            for z in ("clear","final"):
                for kind in ("step","colour"):
                    added = aggregate(doc,code,z,"new_"+kind)
                    stable = aggregate(doc,code,z,"stable_"+kind)
                    self.assertTrue((added <= stable).all() and added[0] == 0)
            for zone,stats in doc["peaks"][code].items():
                for k,rows in stats.items():
                    self.assertEqual(len(rows),len(doc["names"]))
                    for j,(score,base,val,index,t,x,y) in enumerate(rows):
                        self.assertAlmostEqual(score,val-base if k.endswith("_growth") else val,places=10)
                        size = keys[index].split("/")[0]
                        width,height = map(int,size.split("x"))
                        self.assertTrue(SC.WARM <= t < doc["cases"][keys[index]]["frames"])
                        if "frame" in k:
                            self.assertEqual((x,y),(-1,-1))
                        else:
                            margin = SC.MARGIN + (2 if "patch" in k else 0)
                            self.assertTrue(margin <= x < width-margin and margin <= y < height-margin)
                        if k.endswith("_growth"):
                            self.assertLessEqual(val,stats[k[:-7]][j][0]+v.EPS)

    def test_report(self):
        doc = json.loads(v.OUT.read_text())
        text = (D/"VEIL.md").read_text()
        for t in report(doc):
            self.assertIn(t,text)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--show"]:
        print("\n\n".join(report(json.loads(v.OUT.read_text()))))
    elif sys.argv[1:2] == ["--case"]:
        if not __debug__:
            raise RuntimeError("Run without -O")
        doc = json.loads(v.OUT.read_text())
        for case in sys.argv[2:]:
            spotcheck(doc,case)
            print("verified",case)
    else:
        unittest.main()
