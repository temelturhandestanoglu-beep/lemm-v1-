"""Canopy arithmetic tests use only constructed arrays. Record checks wait for the complete replay."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"canopy.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_ridge.py")))
G,V,CODE = c.G,c.V,prior.CODE
fmt,table = prior.fmt,prior.table
aggregate,worse = prior.aggregate,prior.worse


def parts(doc):
    return {k:doc if k=="event" else doc[k] for k in G.STREAMS}


def report(doc):
    names = doc["names"]
    tables = []
    def group(fields,code=CODE,part=doc,loss=False):
        cols = []
        for title,z,k in fields:
            vals = (worse if loss else aggregate)(part,code,z,k)
            cols.append(vals if loss or k.startswith("new_") else list(map(fmt,vals)))
        tables.append(table(["Yöntem",*[z[0] for z in fields]],zip(names,*cols,strict=True)))
    def same(tag,titles,keys):
        return [(t,tag,k) for t,k in zip(titles.split(),keys.split(),strict=True)]
    def vec(key,titles,tags):
        return [(t,z,key) for t,z in zip(titles.split(),tags.split(),strict=True)]
    fields = same("all","RGB RMS Zaman R−G B−G Y","mae rgb temporal rg bg luma")
    for code in (CODE,"raw"):
        group(fields,code)
    for other in ("hue","wall"):
        group(fields,part=doc[other])
    group(vec("mae","Karakter Saç Bitki Örtüşme İnce Sınır Düz",
              "figure hair plant overlap thin border flat"))
    group(vec("mae","Fren Bekleme Titreşim Başlama Duruş Sabit Son",
              "brake pause jitter restart halt final last"))
    group(vec("mae","Eksik ¼ ½ ¾ Ara Tam Karışık",
              "missing quarter half three_quarters partial full other"))
    group(vec("screen_error","Sabit Yakın Uzak Kamera Gölge İkisi Kaplama Yeniden",
              "constant still_near still_far camera_only shadow_only both_change coverage_change restart"))
    group(vec("trail","Açılma Karakter Bitki Düz Ardıl İlk İkinci Üçüncü",
              "reveal actor_reveal plant_reveal flat_reveal flat_trail open0 open1 open2"))
    group(vec("pair_error","Açılma Düz Ardıl Yakın Uzak Sabit",
              "reveal flat_reveal flat_trail still_near still_far final_wall"))
    group(vec("hue_colour","Açık Komşu Diğer Sabit Ayrılan Uzak",
              "clear hue_near hue_far still_near hue_departed hue_remote"))
    group(vec("leak_colour","Komşu Sabit Kamera Gölge İkisi Düz Ardıl Uzak",
              "hue_near still_near camera_only shadow_only both_change flat_reveal flat_trail hue_remote"))
    group([("Uzak-RGB","hue_remote","hue_rgb"),("Uzak-renk","hue_remote","hue_colour"),
           ("RGB-adım","hue_remote","new_hue_rgb"),("Renk-adım","hue_remote","new_hue_colour"),
           ("Ayrılan-RGB","hue_departed","hue_rgb"),("Ayrılan-renk","hue_departed","hue_colour"),
           ("RGB-adım","hue_departed","new_hue_rgb"),("Renk-adım","hue_departed","new_hue_colour")])
    group(same("clear","Alan RGB Renk","new_area new_step new_colour")+
          same("still_near","Sabit-RGB Sabit-renk","new_fixed_step new_fixed_colour")+
          same("aligned_motion","Hareket-RGB Hareket-renk","new_moved_step new_moved_colour")+
          same("final","Son-RGB Son-renk","new_step new_colour"))
    group(same("all","Kenar Renk Y Kayıp Ek Solma Artış",
               "detail hue_detail luma_detail detail_loss detail_gain chroma_loss chroma_gain")+
          vec("detail","Saç Bitki İnce","hair plant thin"))
    group(same("all","RGB Zaman R−G B−G Kenar","mae temporal rg bg detail")+
          vec("mae","İnce Başlama Son","thin restart final")+
          [("İz","reveal","trail"),("Düz iz","flat_trail","trail"),("Uzak","hue_remote","hue_colour")],loss=True)
    columns = []
    for z,k in (("all","mae"),("flat_trail","trail"),("hue_remote","hue_colour"),("other","mae")):
        for g in G.GUIDES:
            sub = prior.prev.subset(doc,g)
            columns.append(map(fmt,aggregate(sub,CODE,z,k)))
    tables.append(table(["Yöntem","RGB D","RGB B","Ardıl D","Ardıl B","Uzak D","Uzak B",
                         "Karışık D","Karışık B"],zip(names,*columns,strict=True)))
    rows = []
    for title,z in (("Tümü","all"),("Kısmi","partial"),("Başlama","restart"),("Uzak","hue_remote"),
                    ("Sabit","final")):
        mean,slots,better,bad = prior.prev.contrast(doc,z)
        hue = prior.prev.contrast(doc,z,"colour")[0]
        for j,(a,b) in enumerate(c.MATCH):
            rows.append([title,a+"−"+b,fmt(mean[j]),fmt(slots[0,j]),fmt(slots[1,j]),fmt(hue[j]),
                         better[j],bad[j]])
    tables.append(table(["Bölge","Çift","RGB","Faz 0","Faz 1","Renk","İyileşen","Gerileyen"],rows))
    for growth in (False,True):
        spots = []
        for j in range(len(c.BASE),len(names)):
            for title,zone,k in (("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
                                 ("Zaman","all","time_frame"),("Alan","all","patch"),
                                 ("İnce","thin","patch"),("Yeniden","restart","patch"),
                                 ("Açılma","reveal","trail"),("Ardıl","flat_trail","trail"),
                                 ("Uzak","hue_remote","hue_colour"),("Son","final","frame")):
                z,a,b,i,t,x,y = doc["peaks"][CODE][zone][k+("_growth" if growth else "")][j]
                spots.append([names[j],title,"`"+list(doc["cases"])[i]+"`",t,
                              "—" if x<0 else f"{x}, {y}",fmt(a),fmt(b),fmt(b-a)])
        tables.append(table(["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Aday","Fark"],spots))
    return tables


def replay(doc,key):
    size,rate,op,phase,guide = key.split("/")
    w,h = map(int,size.split("x"))
    idx = list(doc["cases"]).index(key)
    peaks = c.empty_peaks()
    observed = c.case(G.layers(w,h,int(rate)),op,int(phase),guide,c.load(),idx,peaks)
    for tag,part in parts(doc).items():
        assert observed[tag]==part["cases"][key]
        for code,groups in part["peaks"].items():
            for mask,fields in groups.items():
                for field,z in fields.items():
                    for j,point in enumerate(z):
                        if point[3]==idx:
                            np.testing.assert_array_equal(peaks[tag][code][mask][field][j],point)


class Arithmetic(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(V.sha(D/"canopy_scene.py"),"db07973f4f747e31d416468aa684639c53775bc0a201a1928c2fe24f0e28cd55")
        self.assertEqual(G.PIN,c.SCENE)
        self.assertEqual(c.NAMES,["V3","shield","galena","mica","jasper","willow","larch",
                                  "elm","cedar","pine","spruce"])
        self.assertEqual(len(c.MATCH),10)
        self.assertEqual((G.MARGIN,G.PATCH,G.WARM,G.EPS),(5,5,4,1.e-10))
        self.assertEqual(tuple(c.empty_peaks()),("event","hue","wall"))

    def test_remote_guard(self):
        mask = np.ones((1,2,3),bool)
        z = {k:mask for k in ("clear",*c.REMOTE)}
        x = {k:np.zeros((*mask.shape,3)) for k in G.STREAMS}
        target = {k:v.copy() for k,v in x.items()}
        c.check_remote(x,target,z)
        for pair in (target,x):
            pair["hue"][0,0,1,0] = 1.e-9
            with self.assertRaises(AssertionError):
                c.check_remote(x,target,z)
            pair["hue"].fill(0.)

    def test_hue_residual(self):
        # A true difference beside the dye, a colour-only jump at distance,
        # and equal RGB increments with no opponent change at another location.
        target = np.zeros((1,1,3,3))
        target[0,0,0] = (4.,0.,0.)
        y = np.repeat(target[...,None,:],2,axis=-2)
        y[0,0,1,1] = (1.,-1.,0.)
        y[0,0,2,1] = (2.,2.,2.)
        remote = np.array([[[False,True,True]]])
        z = {k:remote if k in c.REMOTE else ~remote for k in c.HUE}
        rows,top = ({k:{} for k in z} for _ in range(2))
        c.contamination(y,np.zeros_like(y),target,np.zeros_like(target),z,rows,top,5)
        self.assertEqual(rows["hue_near"]["hue_colour"],[2.,2.])
        self.assertEqual(rows["hue_near"]["leak_colour"],[0.,0.])
        q = rows["hue_remote"]
        self.assertEqual(q["new_hue_rgb"],[0,1])
        self.assertEqual(q["new_hue_colour"],[0,1])
        self.assertEqual(q["hue_colour"],q["leak_colour"])
        self.assertEqual(q["stable_hue_colour"],2)
        self.assertEqual(top["hue_remote"]["hue_colour_growth"][1].tolist(),[2.,0.,2.,5.,0.,1.,0.])
        self.assertEqual(top["hue_remote"]["hue_rgb_growth"][1].tolist(),[2.,0.,2.,5.,0.,2.,0.])

    def test_screen(self):
        x = np.zeros((2,1,2,3))
        x[1,0,0] = 9./255.
        target = x*255.
        y = np.repeat(target[...,None,:],2,axis=-2)
        y[1,0,1,1] = (0.,3.,0.)
        z = {k:np.zeros(x.shape[:3],bool) for k in c.SCREEN}
        for k in z:
            z[k][1,0,int(k in c.STABLE)] = True
        rows,top = ({k:{} for k in z} for _ in range(2))
        c.screen(y,target,x,z,rows,top,3)
        self.assertEqual(rows["camera_only"]["screen_output"],[9.,9.])
        self.assertEqual(rows["camera_only"]["screen_error"],[0.,0.])
        self.assertEqual(rows["still_near"]["new_fixed_colour"],[0,1])
        self.assertEqual(rows["constant"]["screen_error"],[0.,1.])
        self.assertEqual(rows["constant"]["screen_colour"],[0.,3.])
        x[1,0,1,0] = 1.
        with self.assertRaises(AssertionError):
            c.screen(y,target,x,z,rows,top,3)

    def test_local_and_temporal(self):
        shape = (3,16,16)
        y = np.zeros((*shape,2,3))
        y[1:,:,:,1] = 3.
        z = np.zeros(shape,bool)
        z[1:,5:-5,5:-5] = True
        masks = dict(all=z,valid=z,restart=z)
        top = {}
        row = c.comparison(y,np.zeros((*shape,3)),np.zeros((*shape,2)),masks,4,top)["restart"]
        self.assertEqual(row["mae"],[0.,3.])
        self.assertEqual(row["time_n"],72)
        self.assertAlmostEqual(row["temporal"][1],3./np.sqrt(2.))
        self.assertEqual(top["restart"]["patch_growth"][1].tolist(),[3.,0.,3.,4.,1.,7.,7.])
        self.assertEqual(top["all"]["time_frame"][1].tolist(),[3.,0.,3.,4.,1.,-1.,-1.])

    def test_weighting(self):
        d = dict(cases={i:{CODE:{"all":dict(n=i,time_n=i,temporal=[v],edges=1,detail=[v],
                                            leak_colour=[v],new_hue_rgb=[1])}} for i,v in [(1,0.),(3,2.)]})
        self.assertAlmostEqual(aggregate(d,CODE,"all","temporal")[0],np.sqrt(3.))
        self.assertEqual(aggregate(d,CODE,"all","leak_colour")[0],1.5)
        self.assertEqual(aggregate(d,CODE,"all","detail")[0],1.)
        self.assertEqual(aggregate(d,CODE,"all","new_hue_rgb")[0],2)


@unittest.skipUnless(c.OUT.is_file(),"Waiting for the frozen Canopy replay")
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
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),928)
            for row in d["cases"].values():
                for k in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[k])),32)

    def test_fields(self):
        for tag,d in parts(self.doc).items():
            for code in c.CODES:
                for mask,count in self.doc["scene"]["counts"].items():
                    self.assertEqual(aggregate(d,code,mask,"n"),count)
                for row in d["cases"].values():
                    z = row[code]
                    for mask,r in z.items():
                        self.assertTrue(0<r["patches"]<=r["n"])
                        self.assertEqual((r["time_n"],r["time_patches"]),(r["n"],r["patches"]))
                        for key,values in r.items():
                            if isinstance(values,list):
                                self.assertEqual(len(values),len(c.NAMES))
                                self.assertTrue(np.isfinite(values).all() and min(values)>=0.)
                                if key.startswith("new_"):
                                    self.assertEqual(values[0],0)
                                    if "stable_"+key[4:] in r:
                                        self.assertLessEqual(max(values),r["stable_"+key[4:]])
                        if mask=="full":
                            for key in ("mae","rgb","rg","bg","luma","chroma_loss","chroma_gain"):
                                self.assertEqual(r[key][-4::2],r[key][-3::2])
                        delta = np.subtract(r["detail_gain"],r["detail_loss"])
                        np.testing.assert_allclose(r["output_detail"],r["reference_detail"]+delta,atol=5.e-10,rtol=0.)
                        self.assertEqual("trail" in r,tag!="wall" and mask in c.PAIR)
                        self.assertEqual("hue_rgb" in r,tag=="event" and mask in c.HUE)
                        if mask in c.STABLE:
                            self.assertLessEqual(r["input_delta"],V.EPS)
                        if mask in c.REMOTE and tag=="event":
                            self.assertEqual(r["hue_target"],0.)
                            for suffix in ("rgb","colour"):
                                for prefix in ("","new_","stable_"):
                                    self.assertEqual(r[prefix+"hue_"+suffix],r[prefix+"leak_"+suffix])
                    self.assertEqual(z["final"]["steps"],z["final"]["n"])
                    self.assertEqual(z["open0"]["n"],z["open2"]["n"])
                if tag!="wall":
                    for name,fields in self.doc["scene"]["by_guide"].items():
                        subset = prior.prev.subset(d,name)
                        for mask,count in fields.items():
                            self.assertEqual(aggregate(subset,code,mask,"n"),count)

    def test_contrasts(self):
        for i,row in enumerate(self.doc["cases"].values()):
            for code in c.CODES:
                for tag,rec in row["contrast"][code].items():
                    r = row[code][tag]
                    self.assertEqual(sum(rec["slots"]),rec["n"])
                    self.assertEqual(rec["n"],r["n"])
                    for field in ("mae","colour"):
                        z = rec[field]
                        vals = np.array(r["mae"]) if field=="mae" else .5*np.add(r["rg"],r["bg"])
                        expected = [vals[c.NAMES.index(a)]-vals[c.NAMES.index(b)] for a,b in c.MATCH]
                        np.testing.assert_allclose(np.array(z["sum"])/r["n"],expected,atol=5.e-10,rtol=0.)
                        np.testing.assert_allclose(np.sum(z["by_slot"],axis=0),z["sum"],atol=1.e-8,rtol=0.)
                        self.assertTrue((np.add(z["better"],z["worse"])<=r["n"]).all())
                        for diff,a,b,idx,t,x,y in z["peaks"]:
                            self.assertEqual(i,idx)
                            self.assertAlmostEqual(diff,b-a,places=10)
                            self.assertTrue(4<=t<row["frames"] and x>=5 and y>=5)

    def test_positions(self):
        for tag,d in parts(self.doc).items():
            indexed = {i:[] for i in range(32)}
            for code,groups in d["peaks"].items():
                for zone,metrics in groups.items():
                    for field,points in metrics.items():
                        self.assertEqual(len(points),len(c.NAMES))
                        for j,(value,base,own,idx,t,x,y) in enumerate(points):
                            growth = field.endswith("_growth")
                            self.assertAlmostEqual(value,own-base if growth else own,places=10)
                            if growth:
                                self.assertLessEqual(own,metrics[field[:-7]][j][0]+V.EPS)
                            indexed[idx].append((zone,field,t,x,y))
            for i,(key,row) in enumerate(d["cases"].items()):
                size,hz,_,phase,guide = key.split("/")
                w,h = map(int,size.split("x"))
                data = self.scenes[w,h,int(hz)]
                z = c.masks(data,tag,guide,int(phase))
                clear = z["valid"]&z["clear"]&np.roll(z["clear"],1,axis=0)
                z.update(clear_steps=clear,final_steps=z["final"])
                if tag!="wall":
                    self.assertEqual(row[CODE]["clear"]["steps"],int(clear.sum()))
                for zone,field,t,x,y in indexed[i]:
                    self.assertTrue(4<=t<row["frames"] and z[zone][t].any())
                    if "frame" in field:
                        self.assertEqual((x,y),(-1,-1))
                    else:
                        margin = 7 if "patch" in field else 5
                        self.assertTrue(margin<=x<w-margin and margin<=y<h-margin)
                        self.assertTrue(z[zone][t,y,x])

    def test_report(self):
        text = (D/"CANOPY.md").read_text()
        for block in report(self.doc):
            self.assertIn(block,text)


if __name__=="__main__":
    if sys.argv[1:2]==["--report"]:
        print("\n\n".join(report(json.loads(c.OUT.read_text()))))
    elif sys.argv[1:2]==["--case"]:
        if not __debug__ or len(sys.argv)<3:
            raise RuntimeError("Koşul anahtarı gerekli")
        doc = json.loads(c.OUT.read_text())
        for key in sys.argv[2:]:
            replay(doc,key)
            print("verified",key)
    else:
        unittest.main()
