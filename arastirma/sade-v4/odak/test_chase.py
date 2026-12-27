"""Check the trust model and frozen CPU records. --case replays just the requested witnesses."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"chase.py")))
ref = SimpleNamespace(**runpy.run_path(str(D/"test_veil.py")))
G,V = c.G,c.V
CODE = "fp16_rgb8"
EDGE = ("detail","hue_detail","luma_detail","detail_loss","detail_gain","output_detail")


def parts(doc):
    return {"event":doc,"wall":doc["wall"]}


def aggregate(doc,code,zone,key):
    if key in EDGE:
        items = [case[code][zone] for case in doc["cases"].values()]
        return np.average([r[key] for r in items],weights=[r["edges"] for r in items],axis=0)
    return ref.aggregate(doc,code,zone,key)


def report(doc):
    tables = []
    names = doc["names"]
    def means(headers,fields,stream=doc,code=CODE,worse=False):
        values = []
        for zone,key in fields:
            vals = (ref.worse if worse else aggregate)(stream,code,zone,key)
            values.append(vals if worse or key.startswith("new_") else list(map(ref.fmt,vals)))
        tables.append(ref.table(["Yöntem",*headers],zip(names,*values,strict=True)))
    def row(zone,*keys):
        return [(zone,key) for key in keys]
    def col(key,*zones):
        return [(zone,key) for zone in zones]
    main = row("all","mae","rgb","temporal","rg","bg","luma")
    for code in (CODE,"raw"):
        means(["RGB","RMS","Zaman","R−G","B−G","Y"],main,code=code)
    means(["Eksik","¼","½","¾","Ara","Tam","Kesinti","Duruş"],
          col("mae",*c.LEVELS[:4],"partial","full","outage","final"))
    means(["A eksik","B eksik","A ara","B ara","A tam","B tam"],
          [("slot"+s+"_"+z,"mae") for z in ("missing","partial","full") for s in ("0","1")])
    means(["Aydınlanma","Kararma","Gölge","Çıkış","Sınır","İnce çizgi","Açılma","Hızlı açılma"],
          col("mae","rise","fall","shadow","sun","border","track","reveal","lit_reveal"))
    means(["Açılma","Hızlı açılma","İlk","İkinci","Üçüncü","Hata farkı","Renk farkı"],
          col("trail","reveal","lit_reveal","open0","open1","open2")+row("reveal","pair_error","pair_colour"))
    means(["Yeni alan","RGB adımı","Renk adımı","Son RGB","Son renk","Son zaman"],
          row("clear","new_area","new_step","new_colour")+row("final","new_step","new_colour","temporal"))
    means(["RGB kenar","Renk kenarı","Y kenarı","Kayıp","Ek","Renk kaybı","Renk artışı"],
          row("all","detail","hue_detail","luma_detail","detail_loss","detail_gain","chroma_loss","chroma_gain"))
    means(["RGB","Zaman","R−G","B−G","Eksik","Ara","Tam","Açılma","Kenar","Duruş"],
          row("all","mae","temporal","rg","bg")+col("mae","missing","partial","full")+
          [("reveal","trail"),("all","detail"),("final","mae")],worse=True)
    means(["RGB","RMS","Zaman","R−G","B−G","Y","Eksik","Ara","Tam"],
          main+col("mae","missing","partial","full"),stream=doc["wall"])
    peaks = []
    for j in range(len(c.BASE),len(names)):
        for title,zone,field in (
            ("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
            ("Zaman","all","time_frame"),("Bölge","all","patch"),("Eksik","missing","patch"),
            ("Ara","partial","patch"),("Açılma","reveal","trail"),("Duruş","final","frame")):
            rise,v3,own,i,t,x,y = doc["peaks"][CODE][zone][field+"_growth"][j]
            peaks.append([names[j],title,"`"+list(doc["cases"])[i]+"`",t,"—" if x < 0 else f"{x}, {y}",
                          ref.fmt(v3),ref.fmt(own),ref.fmt(rise)])
    tables.append(ref.table(["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Hata","Artış"],peaks))
    return tables


def replay(doc,key):
    size,rate,op,phase,guide = key.split("/")
    w,h = map(int,size.split("x"))
    geo = G.layers(w,h,int(rate))
    idx = list(doc["cases"]).index(key)
    peaks = c.empty_peaks()
    result = c.case(geo,op,int(phase),guide,c.load(),idx,peaks)
    for stream,d in parts(doc).items():
        assert result[stream] == d["cases"][key]
        for code,groups in d["peaks"].items():
            for zone,metrics in groups.items():
                for field,points in metrics.items():
                    for i,point in enumerate(points):
                        if point[3] == idx:
                            np.testing.assert_array_equal(peaks[stream][code][zone][field][i],point)


class Harness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = c.load(controls_only=True)
        cls.geo = G.layers(36,24,36)

    def test_import_isolation(self):
        before = (sys.path[:],sys.modules.get("candidates"),sys.dont_write_bytecode)
        env = {k:os.environ.get(k) for k in V.THREADS}
        c.load(controls_only=True)
        self.assertEqual(before,(sys.path,sys.modules.get("candidates"),sys.dont_write_bytecode))
        self.assertEqual(env,{k:os.environ.get(k) for k in V.THREADS})

    def test_full_equals_veil(self):
        images,guides,_,_ = self.geo
        q = self.models.q
        for phase,op in enumerate(G.NETWORKS):
            a,b = None,None
            for i,(x,m) in enumerate(zip(images["event"],guides["event"]["exact"]["mv"],strict=True)):
                slot = (phase+i)%2
                t,a,y = c.prepare(x,op,slot,m,np.ones(m.shape[:-1]),a,q)
                other,b,goal = V.prepare(x,op,slot,m,b,q,True)
                self.assertEqual(V.digest(t),V.digest(other))
                np.testing.assert_array_equal(a,b)
                np.testing.assert_array_equal(y,goal)

    def test_missing_and_partial(self):
        images,guides,_,_ = self.geo
        x = images["event"][8]
        mv = guides["event"]["late"]["mv"][8]
        q = self.models.q
        state = [np.full_like(x,.016),np.full_like(x,-.012)]
        for slot in (0,1):
            for v in G.LEVELS:
                conf = np.full(x.shape[:2],v)
                t,saved,goal = c.prepare(x,"fine",slot,mv,conf,state,q)
                self.assertIsNone(t[3])
                self.assertTrue(all(not a.flags.writeable for a in t if isinstance(a,np.ndarray)))
                np.testing.assert_array_equal(t[5],v*state[1-slot])
                np.testing.assert_array_equal(t[6],v*state[slot])
                np.testing.assert_array_equal(t[8],1.-conf)
                put = np.clip(x+slot*v*.016,0.,1.)
                fresh = q.model(put,"fine")-put
                fill = v*state[1-slot]+(1.-v)*.6*fresh
                p = np.clip(x+(fill if slot else fresh),0.,1.)
                base = np.clip(p+(fresh if slot else fill),0.,1.)
                np.testing.assert_allclose(t[1],p,rtol=0.,atol=1.e-15)
                np.testing.assert_allclose(t[2],base,rtol=0.,atol=1.e-15)
                np.testing.assert_array_equal(saved[slot],fresh)
                np.testing.assert_array_equal(saved[1-slot],state[1-slot]*v)
                if v == 0.:
                    alternate = [-state[0],-state[1]]
                    other,both,refgoal = c.prepare(x,"fine",slot,mv,conf,alternate,q)
                    np.testing.assert_array_equal(t[1],other[1])
                    np.testing.assert_array_equal(t[2],other[2])
                    np.testing.assert_array_equal(goal,refgoal)
                    np.testing.assert_array_equal(saved,both)

    def test_detail(self):
        y,x = np.indices((6,8))
        p = np.stack((x*2,y,x+y),axis=-1)[None].astype(float)
        samples = np.stack((p,.5*p,p+1.),axis=-2)
        zones = {key:np.pad(np.ones((1,4,6),bool),((0,0),(1,1),(1,1))) for key in c.DETAIL}
        rows = {key:{} for key in zones}
        c.detail(samples,p,zones,rows,{key:{} for key in zones},0)
        r = rows["all"]
        self.assertEqual(r["edges"],20+18)
        expected = (3*20+2*18)/(38*3)
        np.testing.assert_allclose(r["detail"],[0.,.5*expected,0.])
        np.testing.assert_allclose(r["detail"],r["detail_loss"])
        np.testing.assert_array_equal(r["detail_gain"],[0.]*3)

    def test_controls(self):
        self.assertIsNone(self.models.spectrum)
        peaks = c.empty_peaks()
        samples = c.case(self.geo,"wide",0,"late",self.models,0,peaks)
        for tag in G.STREAMS:
            for code in c.CODES:
                r = samples[tag][code]
                self.assertEqual(r["all"]["n"],8736)
                self.assertEqual(r["all"]["edges"],16512)
                self.assertEqual(len(r["all"]["mae"]),3)
                self.assertEqual("trail" in r["reveal"],tag=="event")
                self.assertEqual(sum(r[k]["n"] for k in c.LEVELS),r["all"]["n"])


@unittest.skipUnless(c.OUT.exists(),"The blinded replay has not been run")
class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(c.OUT.read_text())
        cls.data = parts(cls.doc)
        cls.scenes = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    def test_integrity(self):
        self.assertEqual(self.doc["sha256"],c.sources())
        self.assertEqual(self.doc["scene"],G.check())
        self.assertEqual(self.doc["scene"]["sha256"],c.SCENE)
        keys = [f"{w}x{h}/{r}/{op}/{s}/{v}" for w,h in G.SIZES for r in G.RATES
                for op in G.NETWORKS for s in G.PHASES for v in G.GUIDES]
        for d in self.data.values():
            self.assertEqual(d["names"],c.NAMES)
            self.assertEqual(list(d["cases"]),keys)
            self.assertEqual(len({row["inputs"] for row in d["cases"].values()}),32)
            self.assertEqual(len({row["target"] for row in d["cases"].values()}),8)
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),1152)
            for row in d["cases"].values():
                for key in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[key])),32)

    def test_groups(self):
        for tag,d in self.data.items():
            for code in c.CODES:
                for zone,n in self.doc["scene"]["counts"].items():
                    self.assertEqual(sum(row[code][zone]["n"] for row in d["cases"].values()),n)
                hist = np.zeros((2,5),int)
                for row in d["cases"].values():
                    r = row[code]
                    for zone,counts in row["trust"].items():
                        self.assertEqual(r[zone]["n"],np.sum(counts))
                    hist += row["trust"]["all"]
                    a = np.array(row["trust"]["all"])
                    np.testing.assert_array_equal(a.sum(0),[r[k]["n"] for k in c.LEVELS])
                    for s in (0,1):
                        self.assertEqual(r[f"slot{s}_partial"]["n"],a[s,1:4].sum())
                        self.assertEqual(r[f"slot{s}_missing"]["n"],a[s,0])
                        self.assertEqual(r[f"slot{s}_full"]["n"],a[s,-1])
                    self.assertEqual("trail" in r["clear"],tag=="event")
                    for region,values in r.items():
                        if "patches" in values:
                            self.assertTrue(0 < values["patches"] <= values["n"])
                        for k,v in values.items():
                            if isinstance(v,list):
                                self.assertEqual(len(v),len(c.NAMES))
                                self.assertTrue(np.isfinite(v).all() and min(v) >= 0.)
                            if k.startswith("new_"):
                                self.assertEqual(v[0],0)
                        if "detail" in values:
                            change = np.subtract(values["detail_gain"],values["detail_loss"])
                            np.testing.assert_allclose(values["output_detail"],
                                values["reference_detail"]+change,atol=3.e-10,rtol=0.)
                np.testing.assert_array_equal(hist.sum(0),self.doc["scene"]["trust"][tag])
                np.testing.assert_array_equal(hist[0],hist[1])

    def test_extrema(self):
        for tag,d in self.data.items():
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
                            size,rate,op,phase,guide = key.split("/")
                            w,h = map(int,size.split("x"))
                            _,gs,z,_ = self.scenes[w,h,int(rate)]
                            self.assertTrue(4 <= t < d["cases"][key]["frames"])
                            if "frame" in field:
                                self.assertEqual((x,y),(-1,-1))
                            else:
                                m = 7 if "patch" in field else 5
                                self.assertTrue(m <= x < w-m and m <= y < h-m)
                                if zone in z:
                                    self.assertTrue(z[zone][t,y,x])
                                v = gs[tag][guide]["trust"][t,y,x]
                                if zone in c.LEVELS:
                                    self.assertEqual(v,G.LEVELS[c.LEVELS.index(zone)])
                                if zone == "partial":
                                    self.assertTrue(0. < v < 1.)

    def test_no_history_adjustment(self):
        # The guarded common shift is inactive when usability is false.
        # Use centre errors only; a full-trust neighbour or prior frame can still differ.
        for d in self.data.values():
            for item in d["cases"].values():
                for code in c.CODES:
                    for zone in (*c.LEVELS[:-1],"partial","outage"):
                        row = item[code][zone]
                        for key in ("mae","rgb","luma","rg","bg"):
                            self.assertEqual(row[key][3:5],row[key][5:7])

    def test_report(self):
        text = (D/"CHASE.md").read_text()
        for block in report(self.doc):
            self.assertIn(block,text)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--report"]:
        print("\n\n".join(report(json.loads(c.OUT.read_text()))))
    elif sys.argv[1:2] == ["--case"]:
        if not __debug__ or len(sys.argv) < 3:
            raise RuntimeError("Specify replay keys and do not disable assertions")
        doc = json.loads(c.OUT.read_text())
        for case in sys.argv[2:]:
            replay(doc,case)
            print("verified",case)
    else:
        unittest.main()
