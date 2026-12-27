"""Loopshade arithmetic tests, evidence checks and reproducible Markdown tables."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"loopshade.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_latticewall.py")))
G,V,CODE = c.G,c.V,prior.CODE
fmt,table,worse,subset = prior.fmt,prior.table,prior.worse,prior.subset
parts = c.bind(prior.parts,G=G)
replay = c.bind(prior.replay,G=G,c=c,parts=parts)


def aggregate(doc,code,zone,key):
    return prior.aggregate(doc,code,zone,key)


def report(doc):
    blocks,names = [],doc["names"]
    def emit(title,headers,lines):
        blocks.append("### "+title+"\n\n"+table(headers,lines))
    def group(title,fields,part=doc,code=CODE,loss=False):
        columns = []
        for _,tag,key in fields:
            values = (worse if loss else aggregate)(part,code,tag,key)
            columns.append(values if loss or key.startswith("new_") else map(fmt,values))
        emit(title,["Yöntem",*[a for a,_,_ in fields]],zip(names,*columns,strict=True))
    def same(tag,titles,keys):
        return [(t,tag,k) for t,k in zip(titles.split(),keys.split(),strict=True)]
    def vec(key,titles,tags):
        return [(t,z,key) for t,z in zip(titles.split(),tags.split(),strict=True)]
    common = same("all","RGB RMS Zaman R−G B−G Y","mae rgb temporal rg bg luma")
    group("Olay · FP16 → RGB8",common)
    group("Olay · ham",common,code="raw")
    for k,title in (("wall","Karakter yok"),("steady","Sabit ışık")):
        group(title,common,doc[k])
    group("İnce ayrıntı ve renk",same("all","Kenar Renk Y Kayıp Ek Solma Artış",
          "detail hue_detail luma_detail detail_loss detail_gain chroma_loss chroma_gain")+
          vec("detail","Saç Yarık","hair slit"))
    group("Bölgeler ve güven",vec("mae","Saç İnce Yarık Gölge Parlama Geçiş Eksik Kısmi Tam",
          "hair thin slit shadow glare switch missing partial full"))
    group("Hareket ve duruş",vec("temporal","Hareket Fren Duruş Ters-1 Ters-2 Sabit",
          "motion brake halt reverse1 reverse2 final")+same("final","RGB Adım Renk","mae new_step new_colour"))
    group("Duvar izi",vec("trail","Açık Açılan Saç Düz İlk İkinci Üçüncü",
          "clear reveal hair_reveal flat_reveal open0 open1 open2")+
          same("clear","Alan Adım Renk","new_area new_step new_colour"))
    group("Açılmada hedef farkı çıkarıldıktan sonra",
          vec("pair_error","Açılan Saç Düz İlk İkinci Üçüncü","reveal hair_reveal flat_reveal open0 open1 open2")+
          vec("pair_colour","Renk-1 Renk-2 Renk-3","open0 open1 open2"))
    for tag,title in (("event","Olay"),("wall","Duvar"),("steady","Sabit ışık")):
        group(title+" · aynı kadraja dönüş",same("home1","RGB-1 Renk-1 Olay-1 Kromatik-1",
              "cycle_rgb cycle_colour new_cycle_rgb new_cycle_colour")+
              same("home2","RGB-2 Renk-2 Olay-2 Kromatik-2",
              "cycle_rgb cycle_colour new_cycle_rgb new_cycle_colour"),parts(doc)[tag])
    for tag,title in (("home1","İlk dönüş"),("home2","İkinci dönüş")):
        group(title+" · arada örtülen ve açık kalan duvar",
              vec("cycle_rgb","Tümü Örtülen Açık Düz Düz-örtülen Düz-açık",
                  " ".join(tag+"_"+k for k in ("wall","covered","exposed","flat","flat_covered","flat_exposed")))+
              vec("cycle_colour","Renk-örtülen Renk-açık",tag+"_covered "+tag+"_exposed"))
    group("İkinci dönüş eksi birinci dönüş",same("home2","RGB Renk RGB-olay Renk-olay",
          "between_rgb between_colour new_between_rgb new_between_colour")+
          vec("between_rgb","Duvar Örtülen Açık Düz","home2_wall home2_covered home2_exposed home2_flat"))
    group("Önceki ışığın etkisi",vec("post_rgb","İlk İkinci Sabit Son","home1 home2 final last")+
          vec("post_colour","Renk-1 Renk-2","home1 home2")+
          vec("new_post_rgb","Olay-1 Olay-2","home1 home2"))
    cols = []
    for tag,key in (("full_wrong","mae"),("full_lost","mae"),("full_wrong_wall","trail"),
                    ("home1","cycle_rgb"),("home2","cycle_rgb")):
        for guide in G.GUIDES:
            cols.append(map(fmt,aggregate(subset(doc,guide),CODE,tag,key)))
    emit("Tam güven ve iki hareket rehberi",["Yöntem","RGB D","RGB B","Kayıp D","Kayıp B",
         "İz D","İz B","İlk D","İlk B","İkinci D","İkinci B"],zip(names,*cols,strict=True))
    group("V3’e göre gerileyen koşul sayısı",same("all","RGB Zaman R−G B−G Kenar","mae temporal rg bg detail")+
          vec("mae","Kayıp Sabit","full_lost final")+vec("cycle_rgb","İlk İkinci","home1 home2")+
          [("İz","reveal","trail")],loss=True)
    rows = []
    for tag,title in (("all","Tümü"),("partial","Kısmi")):
        measure = prior.prior.prior.prior.prev.contrast
        mean,slots,better,bad = measure(doc,tag)
        hue = measure(doc,tag,"colour")[0]
        for i,(a,b) in enumerate(c.MATCH):
            if tag=="all" or b in c.NEW:
                rows.append([title,a+"−"+b,fmt(mean[i]),fmt(slots[0,i]),fmt(slots[1,i]),fmt(hue[i]),
                             better[i],bad[i]])
    emit("Aynı noktada yöntem farkları",["Bölge","Çift","RGB","Faz 0","Faz 1","Renk","İyileşen","Gerileyen"],rows)
    for suffix,title in (("","En yüksek hata"),("_growth","V3’e göre en büyük yerel artış")):
        rows = []
        for name in c.NEW:
            for label,z,key in (("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
                                ("Zaman","all","time_frame"),("Bölge","all","patch"),
                                ("Destek","full_lost","patch"),("İz","reveal","trail"),
                                ("Dönüş-1","home1","cycle_rgb"),("Dönüş-2","home2","cycle_rgb"),
                                ("Dönüşler","home2","between_patch"),("Sabit","final","frame")):
                _,a,b,i,t,x,y = doc["peaks"][CODE][z][key+suffix][names.index(name)]
                rows.append([name,label,"`"+list(doc["cases"])[i]+"`",t,
                             "—" if x<0 else f"{x}, {y}",fmt(a),fmt(b),fmt(b-a)])
        emit(title,["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Aday","Fark"],rows)
    return blocks


class Arithmetic(unittest.TestCase):
    test_patch = c.bind(prior.Arithmetic.test_patch,c=c)
    test_weights = c.bind(prior.Arithmetic.test_weights,aggregate=aggregate)
    test_contrast = c.bind(prior.prior.Arithmetic.test_contrast,c=c)

    def test_contract(self):
        self.assertEqual(c.check_scene()["sha256"],c.SCENE)
        self.assertEqual(c.NAMES,["V3","shield","ash","beech","hazel","holly","aspen","rowan",
                                  "olive","cherry","plum","quince"])
        self.assertEqual(tuple(c.empty_peaks()),("event","wall","steady"))
        self.assertEqual((len(c.MATCH),c.MATCH[-1]),(10,("quince","plum")))

    def test_display(self):
        def old(t,m,check):
            return V.digest(t),np.stack([t[0]]*len(c.BASE),axis=2)
        run = c.bind(c.display,previous=old)
        m = SimpleNamespace(memo={},orchard=SimpleNamespace(batch=lambda t:{k:t[0] for k in c.NEW}))
        t = (np.full((2,2,3),.5),)*3+(None,0,np.zeros((2,2,3)),np.zeros((2,2,3)),
             np.ones((2,2)),np.zeros((2,2)),np.zeros((2,2,2)))
        G.freeze(t[:3]+t[5:])
        k,y = run(t,m,True)
        self.assertEqual(y.shape,(2,2,12,3))
        self.assertIs(y,run(t,m,False)[1])
        m.orchard.batch = lambda u:{k:u[0] if u[3] is None else u[3] for k in c.NEW}
        with self.assertRaises(AssertionError):
            run(t,m,True)
        m.orchard.batch = lambda u:{k:u[0]+.1*(k=="quince") for k in c.NEW}
        for trust,age in ((1.,0.),(0.,1.),(.5,0.),(.5,.5)):
            u = (*t[:7],*G.freeze((t[7]*trust,t[7]*age)),t[9])
            if trust==age:
                run(u,m,True)
            else:
                with self.assertRaises(AssertionError):
                    run(u,m,True)

    def test_cycles(self):
        # Signed differences must cancel before RMS, and phase 0 must use frame 2.
        y = np.zeros((7,16,16,2,3))
        y[3] = 9.
        y[4,:,:,1] = (1.,-1.,0.)
        y[6,:,:,1] = (3.,3.,3.)
        z = {k:np.zeros(y.shape[:3],bool) for k in c.HOME}
        for key,mask in z.items():
            mask[4 if key.startswith("home1") else 6,5:-5,5:-5] = True
        top = {k:{} for k in z}
        rows = {k:dict(patches=4) for k in z}
        c.cycles(y,z,np.full(7,2),rows,top,8)
        self.assertEqual(rows["home1"]["new_cycle_rgb"],[0,0])
        self.assertEqual(rows["home1"]["new_cycle_colour"],[0,36])
        self.assertEqual(rows["home2"]["new_cycle_rgb"],[0,36])
        self.assertEqual(rows["home2"]["between_rgb"],[0.,3.])
        self.assertEqual(rows["home2"]["between_colour"],[0.,1.5])
        self.assertEqual(top["home2"]["cycle_patch_growth"][1].tolist(),[3.,0.,3.,8.,6.,7.,7.])
        self.assertEqual(top["home2"]["between_rgb_growth"][1].tolist(),[4.,0.,4.,8.,6.,5.,5.])
        with self.assertRaises(AssertionError):
            c.cycles(y,z,np.full(7,3),rows,top,8)

    def test_returns(self):
        z = {k:np.zeros((7,1,1),bool) for k in ("home1","home2","clear","final")}
        z["home1"][4] = z["home2"][6] = z["clear"][6] = True
        x = {k:np.zeros((7,1,1,3)) for k in G.STREAMS}
        goal = {k:a.copy() for k,a in x.items()}
        c.check_inputs(x,goal,z,np.full(7,2))
        for a in (x,goal):
            a["event"][6] = 1.e-12
            with self.assertRaises(AssertionError):
                c.check_inputs(x,goal,z,np.full(7,2))
            a["event"][6] = 0.


@unittest.skipUnless(c.OUT.is_file(),"Loopshade kaydı hazır olunca denetlenecek")
class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(c.OUT.read_text())
        cls.scenes = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    test_isolation = c.bind(prior.Record.test_isolation,c=c)
    test_contrasts = c.bind(prior.Record.test_contrasts,c=c)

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
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),816)
            for row in d["cases"].values():
                for k in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[k])),32)

    def test_fields(self):
        for tag,d in parts(self.doc).items():
            for code in c.CODES:
                for mask,count in self.doc["scene"]["counts"].items():
                    if tag=="event" or mask in c.CONTROL:
                        self.assertEqual(aggregate(d,code,mask,"n"),count)
                if tag=="event":
                    for guide,counts in self.doc["scene"]["by_guide"].items():
                        for mask,count in counts.items():
                            self.assertEqual(aggregate(subset(d,guide),code,mask,"n"),count)
                for rec in d["cases"].values():
                    z = rec[code]
                    for mask,r in z.items():
                        self.assertTrue(0<r["patches"]<=r["n"])
                        self.assertEqual((r["time_n"],r["time_patches"]),(r["n"],r["patches"]))
                        for key,values in r.items():
                            if isinstance(values,list):
                                self.assertEqual(len(values),len(c.NAMES))
                                if mask in ("full","full_wrong","full_lost","missing","final","home1","home2") and key in ("mae","rgb","rg","bg","luma"):
                                    self.assertEqual(values[-4::2],values[-3::2])
                                self.assertTrue(np.isfinite(values).all() and min(values)>=0.)
                                if key.startswith("new_"):
                                    self.assertEqual(values[0],0)
                                    self.assertLessEqual(max(values),r.get("stable_"+key[4:],r["n"]))
                        if "edges" in r:
                            delta = np.subtract(r["detail_gain"],r["detail_loss"])
                            np.testing.assert_allclose(r["output_detail"],r["reference_detail"]+delta,
                                                       atol=5.e-10,rtol=0.)
                        self.assertEqual("trail" in r,tag=="event" and mask in c.PAIR)
                        self.assertEqual("cycle_rgb" in r,mask in c.HOME)
                        self.assertEqual("between_rgb" in r,mask.startswith("home2"))
                        self.assertEqual("post_rgb" in r,tag=="event" and (mask in c.HOME or mask in ("final","last")))
                    self.assertEqual(z["final"]["steps"],z["final"]["n"])
                    if tag=="event":
                        self.assertEqual(z["open0"]["n"],z["open2"]["n"])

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
                z = c.masks(data,tag,guide)
                z["final_steps"] = z["final"]
                if tag=="event":
                    z["clear_steps"] = z["clear"]&np.roll(z["clear"],1,axis=0)
                    self.assertEqual(row[CODE]["clear"]["steps"],int(z["clear_steps"].sum()))
                for zone,field,t,x,y in indexed[i]:
                    self.assertTrue(4<=t<row["frames"] and z[zone][t].any())
                    if "frame" in field:
                        self.assertEqual((x,y),(-1,-1))
                    else:
                        m = 7 if "patch" in field else 5
                        self.assertTrue(m<=x<w-m and m<=y<h-m)
                        self.assertTrue(z[zone][t,y,x])

    def test_report(self):
        text = (D/"LOOPSHADE.md").read_text()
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
