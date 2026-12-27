"""Latticewall arithmetic tests, evidence checks and reproducible Markdown tables."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"latticewall.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_prism.py")))
G,V,CODE = c.G,c.V,prior.CODE
fmt,table,worse,subset = prior.fmt,prior.table,prior.worse,prior.subset
parts = c.bind(prior.parts,G=G)
replay = c.bind(prior.replay,G=G,c=c,parts=parts)


def aggregate(doc,code,zone,key):
    if key in ("actor_steps","fence_steps"):
        return sum(r[code][zone][key] for r in doc["cases"].values())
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
    for k,title in (("fence","Karakter yok"),("actor","Çit yok")):
        group(title,common,doc[k])
    group("İnce ayrıntı ve renk",same("all","Kenar Renk Y Kayıp Ek Solma Artış",
          "detail hue_detail luma_detail detail_loss detail_gain chroma_loss chroma_gain")+
          vec("detail","Tel Düğüm","thin knot"))
    group("Yüzeyler ve güven",vec("mae","Gövde Tel Kavşak Açılan Örtülen Eksik Kısmi Tam",
          "actor thin crossing uncover_actor cover_actor missing partial full"))
    for k,title in (("event","Olay"),("fence","Çit"),("actor","Karakter")):
        group(title+" · hareket ve duruş",
              vec("temporal","Hareket Fren-1 Kalkış Fren-2 Sabit","motion halt1 restart halt2 final")+
              same("final","RGB Adım Renk","mae new_step new_colour"),parts(doc)[k])
    for name,title,own,other in (("actor","Karakter","actor_reveal","wire_only"),
                                 ("fence","Çit","fence_reveal","uncover_actor")):
        group(title+" · doğrudan iz",
              vec(name+"_trail","Açık Açılan Kendi Ortak İlk İkinci Üçüncü Sabit",
                  "clear reveal "+own+" joint_reveal open0 open1 open2 final_wall"))
        group(title+" · hedef farkı çıkarıldıktan sonra",
              vec(name+"_pair_error","Açılan Kendi Diğer İlk İkinci Üçüncü",
                  "reveal "+own+" "+other+" open0 open1 open2")+
              vec(name+"_pair_colour","Renk-1 Renk-2 Renk-3","open0 open1 open2"))
        group(title+" · fren ve yeniden başlama",
              vec(name+"_trail","İz-1 Kalkış İz-2","halt1_wall restart_wall halt2_wall")+
              vec("new_"+name+"_step","Adım-1 Kalkış-RGB Adım-2","halt1_wall restart_wall halt2_wall")+
              vec("new_"+name+"_colour","Renk-1 Kalkış-renk Renk-2","halt1_wall restart_wall halt2_wall"))
        group(title+" · yeni olaylar",
              same("clear","Alan Adım Renk",f"new_{name}_area new_{name}_step new_{name}_colour")+
              vec("new_"+name+"_area","İlk İkinci Üçüncü","open0 open1 open2")+
              same("final_wall","Sabit-adım Sabit-renk",f"new_{name}_step new_{name}_colour"))
    cols = []
    for tag,key in (("full_wrong","mae"),("full_lost","mae"),("full_wrong_wall","actor_trail"),
                    ("full_wrong_wall","fence_trail"),("full_lost","temporal")):
        for guide in G.GUIDES:
            cols.append(map(fmt,aggregate(subset(doc,guide),CODE,tag,key)))
    emit("Tam güven ve iki hareket rehberi",["Yöntem","RGB D","RGB B","Kayıp D","Kayıp B",
         "Karakter D","Karakter B","Çit D","Çit B","Zaman D","Zaman B"],zip(names,*cols,strict=True))
    group("V3’e göre gerileyen koşul sayısı",same("all","RGB Zaman R−G B−G Kenar","mae temporal rg bg detail")+
          vec("mae","Kayıp Sabit","full_lost final")+same("reveal","Karakter Çit","actor_trail fence_trail"),loss=True)
    rows = []
    for tag,title in (("all","Tümü"),("partial","Kısmi"),("full_lost","Destek kaybı"),("final","Sabit")):
        compare = prior.prior.prior.prev.contrast
        mean,slots,better,bad = compare(doc,tag)
        hue = compare(doc,tag,"colour")[0]
        for i,(a,b) in enumerate(c.MATCH):
            if tag=="all" or (tag=="partial" and b in c.NEW) or (tag in ("full_lost","final") and a in c.NEW[::2]):
                rows.append([title,a+"−"+b,fmt(mean[i]),fmt(slots[0,i]),fmt(slots[1,i]),fmt(hue[i]),
                             better[i],bad[i]])
    emit("Aynı noktada yöntem farkları",["Bölge","Çift","RGB","Faz 0","Faz 1","Renk","İyileşen","Gerileyen"],rows)
    for suffix,title in (("","En yüksek hata"),("_growth","V3’e göre en büyük yerel artış")):
        rows = []
        for name in c.NEW:
            for label,z,key in (("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
                                ("Zaman","all","time_frame"),("Bölge","all","patch"),
                                ("Destek","full_lost","patch"),("Fren 1","halt1","patch"),
                                ("Fren 2","halt2","patch"),("Karakter","actor_reveal","actor_trail"),
                                ("Çit","fence_reveal","fence_trail"),("Sabit","final","frame")):
                _,a,b,i,t,x,y = doc["peaks"][CODE][z][key+suffix][names.index(name)]
                rows.append([name,label,"`"+list(doc["cases"])[i]+"`",t,
                             "—" if x<0 else f"{x}, {y}",fmt(a),fmt(b),fmt(b-a)])
        emit(title,["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Aday","Fark"],rows)
    return blocks


class Arithmetic(unittest.TestCase):
    test_patch = c.bind(prior.Arithmetic.test_patch,c=c)
    test_weights = c.bind(prior.Arithmetic.test_weights,aggregate=aggregate)

    def test_contract(self):
        self.assertEqual(c.check_scene()["sha256"],c.SCENE)
        self.assertEqual(c.NAMES,["V3","shield","ash","beech","hazel","holly","aspen","rowan"])
        self.assertEqual(tuple(c.empty_peaks()),("event","fence","actor"))
        self.assertEqual((len(c.MATCH),c.MATCH[-1]),(10,("rowan","aspen")))

    def test_display(self):
        # Only dummy functions, unrelated to the real models or input images.
        def module(names):
            return SimpleNamespace(batch=lambda t:{n:t[0] for n in names})
        m = SimpleNamespace(shield=module(["shield"]),glade=module(c.BASE[2:]),bough=module(c.NEW),
                            q=SimpleNamespace(boost=lambda *z:0.,sat=lambda x:x,model=lambda x,op:x),memo={})
        t = (np.full((2,2,3),.5),)*3+(None,0,np.zeros((2,2,3)),np.zeros((2,2,3)),
             np.ones((2,2)),np.zeros((2,2)),np.zeros((2,2,2)))
        G.freeze(t[:3]+t[5:])
        raw,goal,_ = c.stream(t[0][None],t[9][None],t[7][None],"wide",0,m)
        np.testing.assert_array_equal(raw[0,:,:,0,:],goal[0])
        self.assertEqual(len(m.memo),1)
        key,v = c.display(t,m,True)
        self.assertEqual(key,V.digest(t))
        self.assertTrue((v==.5).all())
        self.assertIs(c.display(t,m,False)[1],v)
        m.bough.batch = lambda u:{k:u[0] if u[3] is None else u[3] for k in c.NEW}
        with self.assertRaises(AssertionError):
            c.display(t,m,True)
        m.bough.batch = lambda u:{k:u[0]+.1*(k=="rowan") for k in c.NEW}
        with self.assertRaises(AssertionError):
            c.display(t,m,True)
        for trust in (0.,.5):
            u = (*t[:7],*G.freeze((t[7]*trust,t[7]*(1.-trust))),t[9])
            if trust:
                c.display(u,m,True)
            else:
                with self.assertRaises(AssertionError):
                    c.display(u,m,True)

    def test_pair(self):
        p = np.zeros((3,1,2,2,3))
        p[2,0,0,1] = [1.,-1.,0.]
        p[2,0,1,1] = [3.,3.,3.]
        goal = np.zeros((3,1,2,3))
        goal[2,0,1] = 3.
        for name in c.PAIR:
            z = {k:np.ones(p.shape[:3],bool) for k in c.PAIR[name]}
            for mask in z.values():
                mask[0] = False
            rows,top = ({k:{} for k in z} for _ in range(2))
            c.paired(name,p,goal,z,rows,top,4)
            r = rows["clear"]
            self.assertEqual(r[name+"_steps"],2)
            self.assertEqual(r["new_"+name+"_area"],[0,1])
            self.assertEqual(r["new_"+name+"_step"],[0,1])
            self.assertEqual(r["new_"+name+"_colour"],[0,1])
            self.assertEqual(r[name+"_trail"],[0.,11./12.])
            self.assertEqual(r[name+"_pair_error"],[.75,1./6.])
            self.assertEqual(r[name+"_pair_colour"],[0.,.375])
            self.assertEqual(top[name+"_clear_steps"]["new_colour"][1].tolist(),[2.,0.,2.,4.,2.,0.,0.])

    def test_masks(self):
        for w,h in G.SIZES:
            for hz in G.RATES:
                data = G.layers(w,h,hz)
                for guide in G.GUIDES:
                    z = c.masks(data,"event",guide)
                    c.check_centres(data[0],z)
                    self.assertTrue(all(a[:,7:-7,7:-7].any() for a in z.values()))
                    self.assertTrue(all(a.any() and not a[0].any() for a in c.step_masks(z).values()))
                    bad = dict(data[0],actor=data[0]["actor"].copy())
                    bad["actor"][z["uncover_actor"]] += 1.e-12
                    with self.assertRaises(AssertionError):
                        c.check_centres(bad,z)

    def test_contrast(self):
        y = np.zeros((2,1,1,len(c.NAMES),3))
        y[0,0,0,-1] = (3.,-3.,0.)
        y[1,0,0,c.NAMES.index("aspen")] = (1.,1.,1.)
        z = {k:np.ones((2,1,1),bool) for k in c.CONTRAST}
        diff = c.contrast(y,np.zeros((2,1,1,3)),z,7,1)["all"]
        self.assertEqual(diff["mae"]["sum"][-1],1.)
        self.assertEqual(diff["colour"]["sum"][-1],4.5)
        self.assertEqual([s[-1] for s in diff["mae"]["by_slot"]],[-1.,2.])
        self.assertEqual(diff["mae"]["peaks"][-1],[2.,0.,2.,7,0,0,0])


@unittest.skipUnless(c.OUT.is_file(),"Latticewall kaydı hazır olunca denetlenecek")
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
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),848)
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
                                if mask in ("full","full_wrong","full_lost","missing","final") and key in ("mae","rgb","rg","bg","luma"):
                                    self.assertEqual(values[-4::2],values[-3::2])
                                self.assertTrue(np.isfinite(values).all() and min(values)>=0.)
                                if key.startswith("new_"):
                                    self.assertEqual(values[0],0)
                                    self.assertLessEqual(max(values),r.get("stable_"+key[4:],r["n"]))
                        if "edges" in r:
                            delta = np.subtract(r["detail_gain"],r["detail_loss"])
                            np.testing.assert_allclose(r["output_detail"],r["reference_detail"]+delta,
                                                       atol=5.e-10,rtol=0.)
                        for name,tags in c.PAIR.items():
                            self.assertEqual(name+"_trail" in r,tag=="event" and mask in tags)
                            self.assertEqual(name+"_steps" in r,tag=="event" and mask in c.STEPS)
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
                    for mask,valid in c.step_masks(z).items():
                        for name in c.PAIR:
                            z[name+"_"+mask+"_steps"] = valid
                            self.assertEqual(row[CODE][mask][name+"_steps"],int(valid.sum()))
                for zone,field,t,x,y in indexed[i]:
                    self.assertTrue(4<=t<row["frames"] and z[zone][t].any())
                    if "frame" in field:
                        self.assertEqual((x,y),(-1,-1))
                    else:
                        m = 7 if "patch" in field else 5
                        self.assertTrue(m<=x<w-m and m<=y<h-m)
                        self.assertTrue(z[zone][t,y,x])

    def test_report(self):
        text = (D/"LATTICEWALL.md").read_text()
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
