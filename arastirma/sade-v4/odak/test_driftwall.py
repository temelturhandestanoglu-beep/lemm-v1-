"""Replay the support fixture, check same-point contrasts, generate Turkish tables."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import runpy
import sys
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"driftwall.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_chase.py")))
G,V,ref,CODE = c.G,c.V,prior.ref,prior.CODE
fmt,table = ref.fmt,ref.table
TAGS = ("partial","same","wrong","wrong_some","wrong_all","wrong_wall","wrong_wire","wrong_shadow",
        "late_only","both_bad","mixed_reveal","halt_partial","full_wrong")
LABELS = ("Ara","Aynı yüzey","Yanlış pay","Karışık","Tümü yanlış","Açık duvar¹","İnce tel¹","Gölge¹",
          "Yalnız gecikmede","İki rehberde","Açılma²","Duruş²","Tam güven¹")


def restrict(doc,suffix):
    return dict(cases={k:v for k,v in doc["cases"].items() if k.endswith("/"+suffix)})


def transport(doc,zone):
    rows = [v["transport"][zone] for v in doc["cases"].values()]
    n = sum(r["n"] for r in rows)
    m = np.average([r["mean"] for r in rows],axis=0,weights=[r["n"] for r in rows])
    return n,sum(r["nonzero"] for r in rows),m


def delta(doc,zone,metric="mae",code=CODE):
    rows = [r["contrast"][code][zone] for r in doc["cases"].values()]
    z = [v[metric] for v in rows]
    def total(key):
        return np.sum([v[key] for v in z],axis=0)
    den = sum(r["n"] for r in rows)
    slot = np.sum([r["slots"] for r in rows],axis=0)
    return total("sum")/den,total("by_slot")/slot[:,None],total("better"),total("worse")


def report(doc):
    tables = []
    names = doc["names"]
    def means(headers,columns,stream=doc,code=CODE,worse=False):
        vals = []
        for tag,key in columns:
            v = (ref.worse if worse else prior.aggregate)(stream,code,tag,key)
            vals.append(v if worse or key.startswith("new_") else list(map(fmt,v)))
        tables.append(table(["Yöntem",*headers],zip(names,*vals,strict=True)))
    def row(zone,*keys):
        return [(zone,k) for k in keys]
    def col(metric,*tags):
        return [(k,metric) for k in tags]
    main = row("all","mae","rgb","temporal","rg","bg","luma")
    for code in (CODE,"raw"):
        means(["RGB","RMS","Zaman","R−G","B−G","Y"],main,code=code)
    means(["Eksik","⅛","⅜","⅝","⅞","Ara","Tam","Son"],
          col("mae","missing","partial0","partial1","partial2","partial3","partial","full","final"))
    means(["Aynı","Yanlış","Karışık","Tümü yanlış","Duvar¹","Tel¹","Gölge¹","Tam¹"],
          col("mae","same","wrong","wrong_some","wrong_all","wrong_wall","wrong_wire","wrong_shadow","full_wrong"))
    means(["Tel","Çember","Gölge","Çıkış","Açılma","Gölge değişimi","Duruş","Son kare"],
          col("mae","wire","ring","shadow","sun","reveal","shadow_reveal","halt","last"))
    guides = [restrict(doc,k) for k in G.GUIDES]
    paired = [prior.aggregate(m,CODE,tag,"mae") for tag in ("late_only","both_bad","halt_partial") for m in guides]
    titles = ["Yöntem","Yalnız D","Yalnız G","İkisi D","İkisi G","Duruş D","Duruş G"]
    tables.append(table(titles,[[n,*(fmt(v[i]) for v in paired)] for i,n in enumerate(names)]))
    history,second,contrasts = [],[],[]
    for tag,name in zip(TAGS,LABELS,strict=True):
        n,active,h = transport(doc,tag)
        history.append([name,n,active,*map(fmt,h[:5])])
        second.append([name,*map(fmt,h[5:])])
        avg,slots,better,worse = delta(doc,tag)
        chroma = delta(doc,tag,"colour")[0]
        for j,pair in enumerate(("Mica−Cairn","Shale−Talus")):
            contrasts.append([name,pair,fmt(avg[j]),fmt(slots[0,j]),fmt(slots[1,j]),fmt(chroma[j]),
                              better[j],worse[j]])
    tables.append(table(["Bölge","N","Etkin","m","c·m","Pay","Pay hatası","Geçmiş hatası"],history))
    tables.append(table(["Bölge","Önce","Cairn","Talus","Mica","Shale"],second))
    tables.append(table(["Bölge","Çift","RGB","A","B","Renk","Daha iyi","Daha kötü"],contrasts))
    means(["İz","Ara iz","Gölge izi","İlk","İkinci","Üçüncü","Hata farkı","Renk farkı"],
          col("trail","reveal","mixed_reveal","shadow_reveal","open0","open1","open2")+
          row("reveal","pair_error","pair_colour"))
    means(["Yeni alan","Yeni RGB","Yeni renk","Son RGB","Son renk","Son zaman"],
          row("clear","new_area","new_step","new_colour")+row("final","new_step","new_colour","temporal"))
    means(["Kenar","Renk kenarı","Y kenarı","Kayıp","Ek","Renk kaybı","Renk artışı","Yanlış¹"],
          row("all","detail","hue_detail","luma_detail","detail_loss","detail_gain","chroma_loss","chroma_gain")+
          [("wrong","detail")])
    means(["RGB","Zaman","R−G","B−G","Eksik","Ara","Aynı","Yanlış","İz","Son","Kenar"],
          row("all","mae","temporal","rg","bg")+col("mae","missing","partial","same","wrong")+
          [("reveal","trail"),("final","mae"),("all","detail")],worse=True)
    means(["RGB","RMS","Zaman","R−G","B−G","Y","Ara","Son"],main+col("mae","partial","final"),
          stream=doc["wall"])
    locations = []
    for j in range(len(c.BASE),len(names)):
        for title,zone,field in (
            ("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
            ("Zaman","all","time_frame"),("Bölge","all","patch"),("Yanlış pay","wrong","patch"),
            ("Açılma","reveal","trail"),("Duruş","halt","patch"),("Son","final","frame")):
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


class Driftwall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(c.OUT.read_text())
        cls.data = parts(cls.doc)
        cls.scenes = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    def test_isolation(self):
        before = (sys.path[:],sys.modules.get("candidates"),sys.dont_write_bytecode)
        env = {k:os.environ.get(k) for k in V.THREADS}
        c.load()
        self.assertEqual(before,(sys.path,sys.modules.get("candidates"),sys.dont_write_bytecode))
        self.assertEqual(env,{k:os.environ.get(k) for k in V.THREADS})

    def test_sources(self):
        self.assertEqual(self.doc["sha256"],c.sources())
        self.assertEqual(self.doc["scene"],G.check())
        self.assertEqual(self.doc["scene"]["sha256"],c.SCENE)
        self.assertEqual(self.doc["contrast"],list(c.CONTRAST))
        keys = [f"{w}x{h}/{r}/{op}/{s}/{v}" for w,h in G.SIZES for r in G.RATES
                for op in G.NETWORKS for s in G.PHASES for v in G.GUIDES]
        for d in self.data.values():
            self.assertEqual(d["names"],c.NAMES)
            self.assertEqual(list(d["cases"]),keys)
            self.assertEqual(len({row["inputs"] for row in d["cases"].values()}),32)
            self.assertEqual(len({row["target"] for row in d["cases"].values()}),8)
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),1008)
            for row in d["cases"].values():
                for k in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[k])),32)

    def test_counts(self):
        for code in c.CODES:
            for tag,d in self.data.items():
                for name,n in self.doc["scene"]["counts"].items():
                    self.assertEqual(sum(row[code][name]["n"] for row in d["cases"].values()),n)
                for row in d["cases"].values():
                    r = row[code]
                    self.assertEqual("trail" in r["clear"],tag=="event")
                    for region in r.values():
                        if "patches" in region:
                            self.assertTrue(0 < region["patches"] <= region["n"])
                        for key,a in region.items():
                            if isinstance(a,list):
                                self.assertEqual(len(a),8)
                                self.assertTrue(np.isfinite(a).all() and min(a)>=0.)
                            if key.startswith("new_"):
                                self.assertEqual(a[0],0)
                        if "detail" in region:
                            change = np.subtract(region["detail_gain"],region["detail_loss"])
                            np.testing.assert_allclose(region["output_detail"],
                                region["reference_detail"]+change,atol=4.e-10,rtol=0.)
            for guide,fields in self.doc["scene"]["by_guide"].items():
                subset = restrict(self.doc,guide)
                for zone,count in fields.items():
                    self.assertEqual(sum(row[code][zone]["n"] for row in subset["cases"].values()),count)

    def test_limits(self):
        for code in c.CODES:
            for d in self.data.values():
                for row in d["cases"].values():
                    for k in ("mae","rgb","rg","bg","luma"):
                        self.assertEqual(len(set(row[code]["full"][k][4:])),1)
                        a = row[code]["missing"][k]
                        self.assertEqual(a[4:6],a[6:])

    def test_transport(self):
        for key,row in self.doc["cases"].items():
            size,r,_,_,guide = key.split("/")
            w,h = map(int,size.split("x"))
            _,_,common,groups,d = self.scenes[w,h,int(r)]
            zones = {**common,**groups[guide]}
            for tag,rec in row["transport"].items():
                mask = zones[tag]
                mass = d["wrong_mass"][guide][mask]
                self.assertEqual(rec["n"],len(mass))
                self.assertTrue(0<=rec["nonzero"]<=rec["n"])
                np.testing.assert_allclose(rec["mean"][:2],[mass.mean(),(mass*d["trust"][mask]).mean()],
                                           atol=2.e-14,rtol=0.)
                self.assertTrue(np.all(np.asarray(rec["peak"])+1.e-10 >= rec["mean"]))
            for j in (2,3):
                self.assertLess(row["transport"]["same"]["peak"][j],1.e-7)
            self.assertGreater(row["transport"]["wrong"]["nonzero"],0)

    def test_contrasts(self):
        for i,(key,row) in enumerate(self.doc["cases"].items()):
            for code in c.CODES:
                for tag,rec in row["contrast"][code].items():
                    r = row[code][tag]
                    self.assertEqual(sum(rec["slots"]),rec["n"])
                    self.assertEqual(rec["n"],r["n"])
                    for field in ("mae","colour"):
                        z = rec[field]
                        a = np.array(r["mae"]) if field=="mae" else .5*np.add(r["rg"],r["bg"])
                        np.testing.assert_allclose(np.array(z["sum"])/r["n"],a[6:]-a[4:6],atol=3.e-10,rtol=0.)
                        np.testing.assert_allclose(np.sum(z["by_slot"],axis=0),z["sum"],atol=1.e-8,rtol=0.)
                        self.assertTrue((np.add(z["better"],z["worse"])<=r["n"]).all())
                        for change,base,val,j,t,x,y in z["peaks"]:
                            self.assertEqual(j,i)
                            self.assertAlmostEqual(change,val-base,places=10)
                            self.assertTrue(4<=t<row["frames"] and x>=5 and y>=5)

    def test_positions(self):
        for d in self.data.values():
            for groups in d["peaks"].values():
                for zone,metrics in groups.items():
                    for field,points in metrics.items():
                        self.assertEqual(len(points),8)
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
                                mask = z.get(zone,m[guide].get(zone))
                                if mask is not None:
                                    self.assertTrue(mask[t,y,x])

    def test_report(self):
        doc = (D/"DRIFTWALL.md").read_text()
        for block in report(self.doc):
            self.assertIn(block,doc)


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
