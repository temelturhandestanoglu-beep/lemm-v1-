"""Ridge geometry, measured support, aggregate denominators, witnesses and report checks."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"ridge.py")))
prev = SimpleNamespace(**runpy.run_path(str(D/"test_fern.py")))
G,V,ref,CODE = c.G,c.V,prev.ref,prev.CODE
fmt,table,parts,worse = ref.fmt,ref.table,prev.parts,ref.worse


def aggregate(doc,code,zone,key):
    if key=="temporal":
        # The cut contributes to spatial metrics only. Use actual transition counts.
        rows = [item[code][zone] for item in doc["cases"].values()]
        values = np.array([r[key] for r in rows])
        return np.sqrt(np.average(values**2,weights=[r["time_n"] for r in rows],axis=0))
    if key in ("time_n","time_patches","n","patches","edges") or key.startswith("still_"):
        return sum(r[code][zone][key] for r in doc["cases"].values())
    return prev.prior.aggregate(doc,code,zone,key)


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
    group(fields,part=doc["wall"])
    group(vec("mae","İnce Kenar Delik Çerçeve Kabartma Oluk Düz Dokulu",
              "thin border aperture rim track groove smooth rough"))
    group(vec("mae","Hareket Fren Duruş Lamba Sabit Son Son-kare",
              "motion brake halt illumination stable_halt final last"))
    group(vec("mae","Kesme +1 +2 Açılma Kapanma","cut cut1 cut2 reveal hide")+
          vec("trail","Kesme-iz +1-iz +2-iz","cut_wall cut1_wall cut2_wall"))
    group(vec("mae","Eksik Kesmesiz ⅛ ½ ⅞ Kısmi Tam",
              "missing missing_valid eighth half seven_eighths partial full"))
    group([(f"{n}-{s}",f"slot{s}_{k}","mae") for n,k in
           (("Eksik","missing"),("Ara","partial"),("Tam","full")) for s in G.PHASES])
    group(vec("mae","Aynı Farklı Karışık Tümü Duvar İnce Tam Kısmi",
              "same other mixed entirely_other other_wall other_thin full_other partial_other"))
    sub = [prev.subset(doc,g) for g in G.GUIDES]
    columns = [map(fmt,aggregate(d,CODE,z,k)) for z,k in
               (("all","mae"),("reveal","trail"),("other","mae"),("partial_other","mae")) for d in sub]
    tables.append(table(["Yöntem","RGB D","RGB B","İz D","İz B","Farklı D","Farklı B","Kısmi D","Kısmi B"],
                        zip(names,*columns,strict=True)))
    group(vec("trail","İz İlk İkinci Üçüncü Delik Duruş",
              "reveal open0 open1 open2 aperture final_wall")+
          same("reveal","Hata Renk","pair_error pair_colour"))
    group(same("clear","Alan RGB Renk","new_area new_step new_colour")+
          same("aligned_motion","Taşınan-RGB Taşınan-renk","new_moved_step new_moved_colour")+
          same("final","Son-RGB Son-renk Zaman","new_step new_colour temporal"))
    group(same("all","Kenar Renk Y Kayıp Ek Solma Artış",
               "detail hue_detail luma_detail detail_loss detail_gain chroma_loss chroma_gain")+
          vec("detail","İnce Delik","thin aperture"))
    group(same("all","RGB Zaman R−G B−G Kenar","mae temporal rg bg detail")+
          vec("mae","Kısmi Kesme Farklı Son","partial cut other final")+[("İz","reveal","trail")],loss=True)
    rows = []
    for title,z in (("Tümü","all"),("Kesme","cut"),("Eksik","missing_valid"),("Kısmi","partial"),
                    ("Tam","full"),("Kısmi-farklı","partial_other")):
        mean,slots,better,bad = prev.contrast(doc,z)
        hue = prev.contrast(doc,z,"colour")[0]
        for j,(a,b) in enumerate(c.MATCH):
            rows.append([title,a+"−"+b,fmt(mean[j]),fmt(slots[0,j]),fmt(slots[1,j]),fmt(hue[j]),
                         better[j],bad[j]])
    tables.append(table(["Bölge","Çift","RGB","Faz 0","Faz 1","Renk","İyileşen","Gerileyen"],rows))
    for growth in (False,True):
        spots = []
        for j in range(len(c.BASE),len(names)):
            for title,zone,k in (("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
                                 ("Zaman","all","time_frame"),("Alan","all","patch"),
                                 ("Kesme","cut","patch"),("Açılma","reveal","trail"),
                                 ("Kısmi","partial_other","patch"),("İnce","thin","patch"),
                                 ("Delik","aperture","patch"),("Son","final","frame")):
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


class Skeleton(unittest.TestCase):
    def test_pin(self):
        doc = c.check_scene()
        self.assertEqual((doc["cases"],doc["frames"],doc["pixels"]),(32,1088,1131520))
        self.assertEqual(c.NAMES,["V3","shield","galena","mica","jasper","reed","willow","larch","alder"])

    def test_masks(self):
        for w,h in G.SIZES:
            for hz in G.RATES:
                data = G.layers(w,h,hz)
                for key in G.STREAMS:
                    for guide in G.GUIDES:
                        for phase in G.PHASES:
                            z = c.masks(data,key,guide,phase)
                            if key=="event":
                                for k in c.PAIR:
                                    self.assertFalse((z[k]&~z["clear"]).any())
                                self.assertFalse(set(c.CONTRAST)-set(z))
                            for k,region in z.items():
                                self.assertTrue(region[:,7:-7,7:-7].any(),k)
                                valid = region&z["valid"]
                                if valid.any():
                                    self.assertTrue(valid[:,7:-7,7:-7].any(),k)
                            for k in ("partial","full","missing"):
                                np.testing.assert_array_equal(z[k],z["slot0_"+k]|z["slot1_"+k])
                            np.testing.assert_array_equal(z["smooth"]|z["rough"],z["clear"])
                            np.testing.assert_array_equal(z["missing"],z["cut"]|z["missing_valid"])
                            np.testing.assert_array_equal(z["partial"],z["eighth"]|z["half"]|z["seven_eighths"])
                            self.assertFalse((z["aligned"]&z["cut"]).any())


class Transitions(unittest.TestCase):
    def test_cross_cut(self):
        # Unit jump at the cut and constant afterwards. No temporal response.
        shape = (4,16,16)
        goal = np.zeros((*shape,3))
        values = np.zeros((*shape,2,3))
        values[2:,:,:,1] = 10.
        core = np.zeros(shape,bool)
        core[1:,5:-5,5:-5] = True
        cut = np.zeros_like(core)
        cut[2] = core[2]
        z = dict(all=core,cut=cut,valid=core&~cut)
        top = {}
        rows = c.comparison(values,goal,np.zeros((*shape,2)),z,0,top)
        self.assertEqual(rows["all"]["time_n"],72)
        self.assertEqual(rows["cut"]["mae"],[0.,10.])
        self.assertNotIn("temporal",rows["cut"])
        self.assertNotIn("time_frame",top["cut"])
        self.assertEqual(rows["all"]["temporal"],[0.,0.])
        self.assertEqual(top["all"]["patch_growth"][1].tolist(),[10.,0.,10.,0.,2.,7.,7.])

    def test_aggregate(self):
        d = dict(cases={i:{CODE:{"all":dict(n=10,time_n=i,temporal=[v])}} for i,v in [(1,0.),(3,2.)]})
        self.assertAlmostEqual(aggregate(d,CODE,"all","temporal")[0],np.sqrt(3.))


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
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),1088)
            for row in d["cases"].values():
                for k in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[k])),32)

    def test_fields(self):
        for tag,d in parts(self.doc).items():
            for code in c.CODES:
                for mask,count in self.doc["scene"]["counts"].items():
                    self.assertEqual(aggregate(d,code,mask,"n"),count)
                self.assertEqual(aggregate(d,code,"all","time_n"),454720)
                np.testing.assert_allclose(aggregate(d,code,"all","temporal"),
                                           aggregate(d,code,"valid","temporal"),rtol=0.,atol=0.)
                for row in d["cases"].values():
                    z = row[code]
                    for mask,r in z.items():
                        self.assertEqual(r["time_n"]>0,"temporal" in r)
                        self.assertEqual(r["time_n"]==0,mask in ("cut","cut_wall"))
                        self.assertTrue(0<r["patches"]<=r["n"])
                        self.assertLessEqual(r["time_patches"],r["time_n"])
                        for key,values in r.items():
                            if isinstance(values,list):
                                self.assertEqual(len(values),len(c.NAMES))
                                self.assertTrue(np.isfinite(values).all() and min(values)>=0.)
                                if key.startswith("new_"):
                                    self.assertEqual(values[0],0)
                        if mask=="full":
                            # Edges and temporal changes may also use a neighbour
                            # or previous frame with partial confidence.
                            for key in ("mae","rgb","rg","bg","luma","chroma_loss","chroma_gain"):
                                self.assertEqual(r[key][-4::2],r[key][-3::2])
                        delta = np.subtract(r["detail_gain"],r["detail_loss"])
                        np.testing.assert_allclose(r["output_detail"],r["reference_detail"]+delta,atol=5.e-10,rtol=0.)
                        for k in ("step","colour"):
                            if mask in c.ALIGN:
                                self.assertLessEqual(max(r["new_moved_"+k]),r["still_"+k])
                                self.assertLessEqual(r["still_"+k],r["n"])
                        self.assertEqual("trail" in r,tag=="event" and mask in c.PAIR)
                    self.assertEqual(z["final"]["steps"],z["final"]["n"])
                    self.assertEqual(z["missing"]["time_n"],z["missing_valid"]["n"])
        for name,fields in self.doc["scene"]["by_guide"].items():
            d = prev.subset(self.doc,name)
            for mask,count in fields.items():
                self.assertEqual(aggregate(d,CODE,mask,"n"),count)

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
            for i,(key,row) in enumerate(d["cases"].items()):
                size,hz,_,phase,guide = key.split("/")
                w,h = map(int,size.split("x"))
                data = self.scenes[w,h,int(hz)]
                z = c.masks(data,tag,guide,int(phase))
                clear = z["valid"]&z["clear"]&np.roll(z["clear"],1,axis=0)
                z.update(clear_steps=clear,final_steps=z["final"])
                for code,groups in d["peaks"].items():
                    if tag=="event":
                        self.assertEqual(row[code]["clear"]["steps"],int(clear.sum()))
                    for zone,metrics in groups.items():
                        for field,points in metrics.items():
                            self.assertEqual(len(points),len(c.NAMES))
                            for j,(val,base,own,idx,t,x,y) in enumerate(points):
                                if idx!=i:
                                    continue
                                growth = field.endswith("_growth")
                                self.assertAlmostEqual(val,own-base if growth else own,places=10)
                                if growth:
                                    self.assertLessEqual(own,metrics[field[:-7]][j][0]+V.EPS)
                                self.assertTrue(4<=t<row["frames"] and z[zone][t].any())
                                if field.startswith("time_"):
                                    self.assertFalse(z["cut"][t].any())
                                if "frame" in field:
                                    self.assertEqual((x,y),(-1,-1))
                                else:
                                    margin = 7 if "patch" in field else 5
                                    self.assertTrue(margin<=x<w-margin and margin<=y<h-margin)
                                    self.assertTrue(z[zone][t,y,x])

    def test_report(self):
        text = (D/"RIDGE.md").read_text()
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
