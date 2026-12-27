"""Fern, strength 3.00. Structural tests do not load or evaluate any candidate."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import runpy
import sys
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"fern.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_chase.py")))
G,V,ref,CODE = c.G,c.V,prior.ref,prior.CODE
fmt,table = ref.fmt,ref.table


def subset(doc,guide):
    return dict(cases={k:v for k,v in doc["cases"].items() if k.endswith("/"+guide)})


def contrast(doc,zone,metric="mae",code=CODE):
    recs = [r["contrast"][code][zone] for r in doc["cases"].values()]
    n = sum(r["n"] for r in recs)
    slots = np.sum([r["slots"] for r in recs],axis=0)
    def total(k):
        return np.sum([r[metric][k] for r in recs],axis=0)
    return total("sum")/n,total("by_slot")/slots[:,None],total("better"),total("worse")


def report(doc):
    tables = []
    names = doc["names"]
    def means(headers,cols,stream=doc,code=CODE,worse=False):
        arr = []
        for group,key in cols:
            z = (ref.worse if worse else prior.aggregate)(stream,code,group,key)
            arr.append(z if worse or key.startswith("new_") else list(map(fmt,z)))
        tables.append(table(["Yöntem",*headers],zip(names,*arr,strict=True)))
    def row(group,*fields):
        return [(group,k) for k in fields]
    def col(field,*groups):
        return [(k,field) for k in groups]
    main = row("all","mae","rgb","temporal","rg","bg","luma")
    for code in (CODE,"raw"):
        means(["RGB","RMS","Zaman","R−G","B−G","Y"],main,code=code)
    means(["Kimlik","Eş renk","Komşu farklı","Komşular aynı","Işık","Sabit duvar","Tam eş","Tam ışık"],
          col("mae","switch","alias","alias_neighbours","alias_flat","illumination","stable_wall",
              "full_alias","full_light"))
    means(["Farklı yüzey","Eş renk","Farklı renk","Aynı ve eş","Aynı ve farklı","Tam eş","Gerçek ışık"],
          col("mae","other","other_equal","other_unequal","same_equal","same_unequal",
              "full_other_equal","same_lamp"))
    guides = [subset(doc,v) for v in G.GUIDES]
    joined = [prior.aggregate(d,CODE,tag,"mae") for tag in ("alias","alias_flat","illumination","reveal")
              for d in guides]
    tables.append(table(["Yöntem","Eş D","Eş B","Dört D","Dört B","Işık D","Işık B","Açılma D","Açılma B"],
                  [[name,*(fmt(a[j]) for a in joined)] for j,name in enumerate(names)]))
    means(["Sap","Uç","Örtüşme","Sınır","Kamera","Geçiş","Duruş","Son","Son kare"],
          col("mae","stem","tips","overlap","border","pan_stop","settling","halt","final","last"))
    means(["Eksik","Ara","Tam","Açılma","Kapanma","Açık duvar","Bitki"],
          col("mae","missing","partial","full","reveal","hide","clear","covered"))
    means(["İz","Eş renk","Işık","İlk","İkinci","Üçüncü","Hata farkı","Renk farkı"],
          col("trail","reveal","alias_reveal","lamp_reveal","open0","open1","open2")+
          row("reveal","pair_error","pair_colour"))
    means(["Yeni alan","Yeni RGB","Yeni renk","Son RGB","Son renk","Son zaman"],
          row("clear","new_area","new_step","new_colour")+row("final","new_step","new_colour","temporal"))
    means(["Eş RGB","Eş renk","Dört RGB","Dört renk","Seçili RGB","Seçili renk","Duvar RGB","Duvar renk"],
          [(z,k) for z in ("alias","alias_flat","other_equal","stable_wall")
           for k in ("new_moved_step","new_moved_colour")])
    means(["Kenar","Renk kenarı","Y kenarı","Kayıp","Ek","Renk kaybı","Renk artışı","Eş","Işık"],
          row("all","detail","hue_detail","luma_detail","detail_loss","detail_gain","chroma_loss","chroma_gain")+
          col("detail","alias","illumination"))
    means(["RGB","Zaman","R−G","B−G","Eş","Dört","Işık","Farklı yüzey","İz","Son","Kenar"],
          row("all","mae","temporal","rg","bg")+col("mae","alias","alias_flat","illumination","other")+
          [("reveal","trail"),("final","mae"),("all","detail")],worse=True)
    means(["RGB","RMS","Zaman","R−G","B−G","Y","Ara","Son"],main+col("mae","partial","final"),doc["wall"])
    rows = []
    for label,tag in (("Tümü","all"),("Eş","alias"),("Dört","alias_flat"),("Işık","illumination"),
                      ("Farklı yüzey","other"),("Son","final")):
        mean,slots,better,worse = contrast(doc,tag)
        hue = contrast(doc,tag,"colour")[0]
        for j,(a,b) in enumerate(c.MATCH):
            rows.append([label,a+"−"+b,fmt(mean[j]),fmt(slots[0,j]),fmt(slots[1,j]),fmt(hue[j]),
                         better[j],worse[j]])
    tables.append(table(["Bölge","Çift","RGB","A","B","Renk","Daha iyi","Daha kötü"],rows))
    locations = []
    for j in range(len(c.BASE),len(names)):
        for title,zone,field in (
            ("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
            ("Zaman","all","time_frame"),("Bölge","all","patch"),("Eş","alias","pixel"),
            ("Dört","alias_flat","colour"),("Işık","illumination","patch"),
            ("Farklı yüzey","other","patch"),("Açılma","reveal","trail"),("Son","final","frame")):
            rise,v3,own,i,t,x,y = doc["peaks"][CODE][zone][field+"_growth"][j]
            locations.append([names[j],title,"`"+list(doc["cases"])[i]+"`",t,"—" if x<0 else f"{x}, {y}",
                              fmt(v3),fmt(own),fmt(rise)])
    tables.append(table(["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Hata","Artış"],locations))
    return tables


def parts(doc):
    return {"event":doc,"wall":doc["wall"]}


def replay(doc,key):
    size,rate,op,phase,guide = key.split("/")
    w,h = map(int,size.split("x"))
    idx = list(doc["cases"]).index(key)
    peaks = c.empty_peaks()
    samples = c.case(G.layers(w,h,int(rate)),op,int(phase),guide,c.load(),idx,peaks)
    for stream,d in parts(doc).items():
        assert samples[stream] == d["cases"][key]
        for code,groups in d["peaks"].items():
            for zone,metrics in groups.items():
                for field,points in metrics.items():
                    for j,z in enumerate(points):
                        if z[3]==idx:
                            np.testing.assert_array_equal(peaks[stream][code][zone][field][j],z)


class Skeleton(unittest.TestCase):
    def test_pins(self):
        s = c.check_scene()
        self.assertEqual(s["counts"]["alias"]-s["counts"]["alias_neighbours"],3704)
        self.assertEqual(c.NAMES,["V3","shield","galena","iris","mica","flint","slate","jasper","chert"])

    def test_coverage(self):
        for w,h in G.SIZES:
            for rate in G.RATES:
                images,guides,z,b,d = G.layers(w,h,rate)
                for guide in G.GUIDES:
                    m = c.masks(z,b[guide])
                    for name in set(c.CONTRAST+c.PAIR+c.ALIGN+c.DETAIL):
                        self.assertTrue(m[name][:,7:-7,7:-7].any())
                    self.assertFalse((m["alias_flat"] & m["alias_neighbours"]).any())
                    np.testing.assert_array_equal(m["alias_flat"]|m["alias_neighbours"],m["alias"])
                    for tag in c.ALIGN:
                        k = guide if tag in ("other_equal","same_equal") else "exact"
                        image = images["event"]
                        old = G.backward(image,guides["event"][k])
                        np.testing.assert_array_equal(image[m[tag]],old[m[tag]])

    def test_aligned_and_contrasts(self):
        # Artificial sequences with known errors. No scene and no display are loaded.
        shape = (4,3,3)
        target = np.zeros((*shape,3))
        y = np.zeros((*shape,9,3))
        y[1,1,1,5] = [3.,0.,0.]
        y[2,1,1,6] = [0.,6.,0.]
        mask = np.zeros(shape,bool)
        mask[1:3,1,1] = True
        zones = {tag:mask for tag in set(c.CONTRAST+c.ALIGN)}
        rows,top = ({k:{} for k in c.ALIGN} for _ in range(2))
        c.aligned(y,target,{k:np.zeros((*shape,2),int) for k in G.GUIDES},"broken",zones,rows,top,0)
        self.assertEqual(rows["alias"]["new_moved_colour"],[0]*5+[2,1,0,0])
        delta = c.contrast(y,target,zones,2,0)["alias"]["mae"]
        self.assertEqual(delta["sum"],[1.,2.,0.,0.,1.,0.])
        self.assertEqual(delta["worse"],[1,1,0,0,1,0])
        self.assertEqual(delta["better"],[0,0,0,0,1,0])
        self.assertEqual(delta["peaks"][4],[2.,0.,2.,2,2,1,1])


@unittest.skipUnless(c.OUT.is_file(),"Awaiting the frozen model replay")
class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(c.OUT.read_text())
        cls.scenes = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    def test_isolation(self):
        before = (sys.path[:],sys.modules.get("candidates"),sys.dont_write_bytecode)
        env = {k:os.environ.get(k) for k in V.THREADS}
        c.load()
        self.assertEqual(before,(sys.path,sys.modules.get("candidates"),sys.dont_write_bytecode))
        self.assertEqual(env,{k:os.environ.get(k) for k in V.THREADS})

    def test_integrity(self):
        self.assertEqual(self.doc["sha256"],c.sources())
        self.assertEqual(self.doc["scene"],c.check_scene())
        self.assertEqual(self.doc["strength"],3.)
        self.assertEqual(self.doc["contrast"],[list(k) for k in c.MATCH])
        keys = [f"{w}x{h}/{r}/{op}/{s}/{v}" for w,h in G.SIZES for r in G.RATES
                for op in G.NETWORKS for s in G.PHASES for v in G.GUIDES]
        for d in parts(self.doc).values():
            self.assertEqual(d["names"],c.NAMES)
            self.assertEqual(list(d["cases"]),keys)
            self.assertEqual(len({row["inputs"] for row in d["cases"].values()}),32)
            self.assertEqual(len({row["target"] for row in d["cases"].values()}),8)
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),896)
            for row in d["cases"].values():
                for k in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[k])),32)

    def test_groups(self):
        for code in c.CODES:
            for tag,d in parts(self.doc).items():
                for name,n in self.doc["scene"]["counts"].items():
                    self.assertEqual(sum(row[code][name]["n"] for row in d["cases"].values()),n)
                for row in d["cases"].values():
                    r = row[code]
                    self.assertEqual("trail" in r["clear"],tag=="event")
                    for group,values in r.items():
                        self.assertTrue(0 < values["patches"] <= values["n"])
                        for key,z in values.items():
                            if isinstance(z,list):
                                self.assertEqual(len(z),len(c.NAMES))
                                self.assertTrue(np.isfinite(z).all() and min(z)>=0.)
                            if key.startswith("new_"):
                                self.assertEqual(z[0],0)
                        if "detail" in values:
                            change = np.subtract(values["detail_gain"],values["detail_loss"])
                            np.testing.assert_allclose(values["output_detail"],
                                values["reference_detail"]+change,atol=5.e-10,rtol=0.)
                        if tag=="event" and group in c.ALIGN:
                            for k in ("step","colour"):
                                self.assertLessEqual(max(values["new_moved_"+k]),values["still_"+k])
                                self.assertLessEqual(values["still_"+k],values["n"])
            for name,fields in self.doc["scene"]["by_guide"].items():
                d = subset(self.doc,name)
                for tag,count in fields.items():
                    self.assertEqual(sum(row[code][tag]["n"] for row in d["cases"].values()),count)
            for k,item in subset(self.doc,"exact")["cases"].items():
                for label,common in (("other_equal","alias"),("same_unequal","illumination")):
                    for field in ("mae","rgb","temporal","rg","bg","luma"):
                        self.assertEqual(item[code][label][field],item[code][common][field])

    def test_contrasts(self):
        for i,(key,row) in enumerate(self.doc["cases"].items()):
            for code in c.CODES:
                for tag,rec in row["contrast"][code].items():
                    r = row[code][tag]
                    self.assertEqual(sum(rec["slots"]),rec["n"])
                    self.assertEqual(rec["n"],r["n"])
                    for field in ("mae","colour"):
                        z = rec[field]
                        vals = np.array(r["mae"]) if field=="mae" else .5*np.add(r["rg"],r["bg"])
                        expected = [vals[c.NAMES.index(a)]-vals[c.NAMES.index(b)] for a,b in c.MATCH]
                        np.testing.assert_allclose(np.array(z["sum"])/r["n"],expected,atol=4.e-10,rtol=0.)
                        np.testing.assert_allclose(np.sum(z["by_slot"],axis=0),z["sum"],atol=1.e-8,rtol=0.)
                        self.assertTrue((np.add(z["better"],z["worse"])<=r["n"]).all())
                        for change,base,val,j,t,x,y in z["peaks"]:
                            self.assertEqual(j,i)
                            self.assertAlmostEqual(change,val-base,places=10)
                            self.assertTrue(4<=t<row["frames"] and x>=5 and y>=5)

    def test_positions(self):
        for d in parts(self.doc).values():
            for groups in d["peaks"].values():
                for zone,metrics in groups.items():
                    for field,points in metrics.items():
                        self.assertEqual(len(points),len(c.NAMES))
                        for j,(val,base,own,idx,t,x,y) in enumerate(points):
                            growth = field.endswith("_growth")
                            self.assertAlmostEqual(val,own-base if growth else own,places=10)
                            if growth:
                                self.assertLessEqual(own,metrics[field[:-7]][j][0]+V.EPS)
                            key = list(d["cases"])[idx]
                            size,r,_,_,guide = key.split("/")
                            w,h = map(int,size.split("x"))
                            _,_,z,m,_ = self.scenes[w,h,int(r)]
                            self.assertTrue(4<=t<d["cases"][key]["frames"])
                            if "frame" in field:
                                self.assertEqual((x,y),(-1,-1))
                            else:
                                pad = 7 if "patch" in field else 5
                                self.assertTrue(pad<=x<w-pad and pad<=y<h-pad)
                                mask = c.masks(z,m[guide]).get(zone)
                                if mask is not None:
                                    self.assertTrue(mask[t,y,x])

    def test_report(self):
        text = (D/"FERN.md").read_text()
        for block in report(self.doc):
            self.assertIn(block,text)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--report"]:
        print("\n\n".join(report(json.loads(c.OUT.read_text()))))
    elif sys.argv[1:2] == ["--case"]:
        if not __debug__ or len(sys.argv)<3:
            raise RuntimeError("Koşul anahtarı gerekli")
        doc = json.loads(c.OUT.read_text())
        for key in sys.argv[2:]:
            replay(doc,key)
            print("verified",key)
    else:
        unittest.main()
