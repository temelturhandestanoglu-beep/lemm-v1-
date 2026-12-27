"""Prism arithmetic tests use synthetic arrays. Evidence checks start after the full run."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"prism.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_canopy.py")))
G,V,CODE = c.G,c.V,prior.CODE
fmt,table,aggregate,worse = prior.fmt,prior.table,prior.aggregate,prior.worse
parts = c.bind(prior.parts,G=G)
replay = c.bind(prior.replay,G=G,c=c,parts=parts)
subset = prior.prior.prev.subset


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
    for k,title in (("dark","Karakter ışık kapalıyken"),("wall","Işıklı eş duvar"),("blank","Koyu eş duvar")):
        group(title,common,part=doc[k])
    group("İnce ayrıntı ve renk",same("all","Kenar Renk Y Kayıp Ek Solma Artış",
          "detail hue_detail luma_detail detail_loss detail_gain chroma_loss chroma_gain")+
          vec("detail","Çubuk İnce","fine thin"))
    group("Sahne ve güven",vec("mae","Gövde İnce Sınır Gölge Eksik Kısmi Tam Farklı",
          "body thin border shadow missing partial full other"))
    group("Duruş ve ışık",vec("mae","Hareket Duruş Açılış Sönüş Sabit Son","motion halt rise0 fall0 final last")+
          same("final","Zaman Adım Renk","temporal new_step new_colour"))
    for key,title in (("event","Lambalı"),("dark","Koyu")):
        part = doc if key=="event" else doc[key]
        group(title+" duvarda doğrudan iz",
              vec("trail","Açılma Çubuk Düz Ardıl İlk İkinci Üçüncü Sabit",
                  "reveal fine_reveal flat_reveal flat_trail open0 open1 open2 final_wall"),part)
        group(title+" duvarda hedef çıkarıldıktan sonra",
              vec("pair_error","Açılma Ardıl İlk İkinci Üçüncü","reveal flat_trail reopen0 reopen1 reopen2")+
              vec("pair_colour","Renk-1 Renk-2 Renk-3","reopen0 reopen1 reopen2"),part)
        group(title+" duvarda yeni olay sayıları",
              same("clear","Alan Adım Renk","new_area new_step new_colour")+
              same("final","Sabit-adım Sabit-renk","new_step new_colour")+
              vec("new_area","Açılma-1 Açılma-2 Açılma-3","open0 open1 open2"),part)
    group("Işık ve karakter etkileşimi",vec("interaction_rgb","İlk İkinci Üçüncü Ardıl Sönüş Sabit",
          "reopen0 reopen1 reopen2 flat_trail fall0 final")+
          same("reopen0","Renk RGB-olay Renk-olay","interaction_colour new_interaction_rgb new_interaction_colour"))
    for tag,title in (("event","Karakterli"),("wall","Karaktersiz")):
        group(title+" akışta önceki ışığın etkisi",
              vec("post_rgb","İlk İkinci Üçüncü Sabit Son","fall0 fall1 fall2 final last")+
              same("after","Renk RGB-olay Renk-olay","post_colour new_post_rgb new_post_colour"),
              doc if tag=="event" else doc[tag])
    columns = []
    for tag,k in (("full_wrong","mae"),("full_wrong_wall","trail"),("full_entirely_other","mae"),
                  ("full_entirely_other","pair_colour"),("final","mae")):
        for g in G.GUIDES:
            columns.append(map(fmt,aggregate(subset(doc,g),CODE,tag,k)))
    emit("Tam güven ve iki hareket rehberi",["Yöntem","RGB D","RGB B","İz D","İz B","Yüzey D","Yüzey B",
         "Renk D","Renk B","Sabit D","Sabit B"],zip(names,*columns,strict=True))
    group("V3’e göre gerileyen koşul sayısı",same("all","RGB Zaman R−G B−G Kenar","mae temporal rg bg detail")+
          vec("mae","Yanlış Sabit","full_wrong final")+vec("trail","İz Ardıl","reveal flat_trail")+
          [("İlk","reopen0","pair_error")],loss=True)
    rows = []
    for tag,title in (("all","Tümü"),("partial","Kısmi"),("full_wrong","Tam farklı"),("final","Sabit")):
        mean,slots,better,bad = prior.prior.prev.contrast(doc,tag)
        hue = prior.prior.prev.contrast(doc,tag,"colour")[0]
        for i,(a,b) in enumerate(c.MATCH):
            if tag!="all" and (a,b) not in c.MATCH[-2:]:
                continue
            rows.append([title,a+"−"+b,fmt(mean[i]),fmt(slots[0,i]),fmt(slots[1,i]),fmt(hue[i]),
                         better[i],bad[i]])
    emit("Aynı noktada yöntem farkları",["Bölge","Çift","RGB","Faz 0","Faz 1","Renk","İyileşen","Gerileyen"],rows)
    for suffix,title in (("","En yüksek hata"),("_growth","V3’e göre en büyük yerel artış")):
        rows = []
        for j in range(len(c.BASE),len(names)):
            for label,z,key in (("Piksel","all","pixel"),("Renk","all","colour"),("Kare","all","frame"),
                                ("Zaman","all","time_frame"),("Bölge","all","patch"),
                                ("Yanlış","full_wrong","patch"),("Açılma","reveal","trail"),
                                ("İlk","reopen0","pair_error"),("Etkileşim","reopen0","interaction_rgb"),
                                ("Sönüş","fall0","post_rgb"),("Sabit","final","frame")):
                _,a,b,i,t,x,y = doc["peaks"][CODE][z][key+suffix][j]
                rows.append([names[j],label,"`"+list(doc["cases"])[i]+"`",t,
                             "—" if x<0 else f"{x}, {y}",fmt(a),fmt(b),fmt(b-a)])
        emit(title,["Yöntem","Ölçü","Koşul","Kare","x, y","V3","Aday","Fark"],rows)
    return blocks


class Arithmetic(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(c.check_scene()["sha256"],c.SCENE)
        self.assertEqual(c.NAMES,["V3","shield","willow","larch","elm","cedar","ash","birch","beech","maple"])
        self.assertEqual(tuple(c.empty_peaks()),("event","wall","dark","blank"))
        self.assertEqual((len(c.MATCH),c.MATCH[-2:]),(10,(("birch","ash"),("maple","beech"))))

    def test_display(self):
        # Dummy arithmetic functions only. The blank slot must stay inert.
        def module(names):
            return SimpleNamespace(batch=lambda t:{n:t[0] for n in names})
        m = SimpleNamespace(shield=module(["shield"]),grove=module(c.BASE[2:4]),crown=module(c.BASE[4:]),
                            glade=module(c.NEW),q=SimpleNamespace(boost=lambda *z:0.))
        t = (np.full((2,2,3),.5),)*3+(None,0,np.zeros((2,2,3)),np.zeros((2,2,3)),
             np.ones((2,2)),np.zeros((2,2)),np.zeros((2,2,2)))
        G.freeze(t[:3]+t[5:])
        state = SimpleNamespace(**vars(m),memo={})
        state.q.sat = lambda x:x
        state.q.model = lambda x,op:x
        raw,goal,_ = c.stream(t[0][None],t[9][None],t[7][None],"wide",0,state)
        np.testing.assert_array_equal(raw[0,:,:,0,:],goal[0])
        self.assertEqual(len(state.memo),1)
        k,v = c.display(t,state,True)
        self.assertEqual(k,V.digest(t))
        self.assertTrue((v==.5).all())
        self.assertIs(c.display(t,state,False)[1],v)
        m.glade.batch = lambda u:{k:u[0] if u[3] is None else u[3] for k in c.NEW}
        with self.assertRaises(AssertionError):
            c.display(t,state,True)
        m.glade.batch = lambda u:{k:u[0]+.1*(k=="maple") for k in c.NEW}
        with self.assertRaises(AssertionError):
            c.display(t,state,True)

    def test_light_guard(self):
        x = {k:np.zeros((2,1,1,3)) for k in G.STREAMS}
        goal = {k:v.copy() for k,v in x.items()}
        d = dict(lamp=np.array([True,False]))
        x["wall"][0] = 1.
        goal["event"][0] = .6
        c.check_light(x,goal,d)
        for data in (x,goal):
            data["event"][1] = 1.e-12
            with self.assertRaises(AssertionError):
                c.check_light(x,goal,d)
            data["event"][1] = 0.

    def test_interaction(self):
        error = {k:np.zeros((1,1,3,2,3)) for k in G.STREAMS}
        error["dark"][:] = 5.
        error["event"][:] = 6.
        error["wall"][:] = 1.
        error["event"][0,0,0,1] += (1.,-1.,0.)
        error["blank"][0,0,1,1] += (0.,0.,3.)
        z = {k:np.ones((1,1,3),bool) for k in c.CROSS}
        rows,top = ({k:{} for k in z} for _ in range(2))
        c.response(error,"event",z,rows,top,2)
        row = rows["fall0"]
        self.assertEqual(row["new_interaction_rgb"],[0,1])
        self.assertEqual(row["new_interaction_colour"],[0,2])
        self.assertEqual(row["new_post_rgb"],[0,0])
        self.assertEqual(row["post_rgb"],[1.,1.])
        self.assertEqual(row["interaction_rgb"],[0.,5./9.])
        self.assertEqual(top["fall0"]["interaction_rgb_growth"][1].tolist(),[3.,0.,3.,2.,0.,1.,0.])

    def test_patch(self):
        shape = (3,16,16)
        y = np.zeros((*shape,2,3))
        y[1:,:,:,1] = 3.
        z = np.zeros(shape,bool)
        z[1:,5:-5,5:-5] = True
        top = {}
        row = c.comparison(y,np.zeros((*shape,3)),np.zeros((*shape,2)),dict(all=z,valid=z),4,top)["all"]
        self.assertEqual((row["n"],row["patches"]),(72,8))
        self.assertEqual(row["mae"],[0.,3.])
        self.assertAlmostEqual(row["temporal"][1],3./np.sqrt(2.))
        self.assertEqual(top["all"]["patch_growth"][1].tolist(),[3.,0.,3.,4.,1.,7.,7.])

    def test_contrast(self):
        y = np.zeros((2,1,1,len(c.NAMES),3))
        y[0,0,0,-1] = (3.,-3.,0.)
        y[1,0,0,-2] = (1.,1.,1.)
        zones = {k:np.ones((2,1,1),bool) for k in c.CONTRAST}
        diff = c.contrast(y,np.zeros((2,1,1,3)),zones,7,1)["all"]
        self.assertEqual(diff["mae"]["sum"][-1],1.)
        self.assertEqual(diff["colour"]["sum"][-1],4.5)
        self.assertEqual([s[-1] for s in diff["mae"]["by_slot"]],[-1.,2.])
        self.assertEqual(diff["mae"]["peaks"][-1],[2.,0.,2.,7,0,0,0])

    def test_weights(self):
        d = dict(cases={i:{CODE:{"all":dict(n=i,time_n=i,temporal=[v],edges=1,detail=[v],
                                            post_rgb=[v],new_post_rgb=[1])}} for i,v in [(1,0.),(3,2.)]})
        self.assertAlmostEqual(aggregate(d,CODE,"all","temporal")[0],np.sqrt(3.))
        self.assertEqual(aggregate(d,CODE,"all","post_rgb")[0],1.5)
        self.assertEqual(aggregate(d,CODE,"all","detail")[0],1.)
        self.assertEqual(aggregate(d,CODE,"all","new_post_rgb")[0],2)


@unittest.skipUnless(c.OUT.is_file(),"Prism ölçümü tamamlanınca denetlenecek")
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
            self.assertEqual(sum(row["frames"] for row in d["cases"].values()),768)
            for row in d["cases"].values():
                for k in ("inputs","target","controls","outputs"):
                    self.assertEqual(len(bytes.fromhex(row[k])),32)

    def test_fields(self):
        for tag,d in parts(self.doc).items():
            for code in c.CODES:
                for mask,count in self.doc["scene"]["counts"].items():
                    if mask not in ("rise","fall") and (tag in c.BACKGROUND or mask in c.CONTROL):
                        self.assertEqual(aggregate(d,code,mask,"n"),count)
                if tag in c.BACKGROUND:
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
                                self.assertTrue(np.isfinite(values).all() and min(values)>=0.)
                                if key.startswith("new_"):
                                    self.assertEqual(values[0],0)
                                    if "stable_"+key[4:] in r:
                                        self.assertLessEqual(max(values),r["stable_"+key[4:]])
                        if mask in ("full","full_wrong","full_entirely_other","full_wrong_wall","final"):
                            for key in ("mae","rgb","rg","bg","luma"):
                                self.assertEqual(r[key][-4::2],r[key][-3::2])
                        if "edges" in r:
                            delta = np.subtract(r["detail_gain"],r["detail_loss"])
                            np.testing.assert_allclose(r["output_detail"],r["reference_detail"]+delta,
                                                       atol=5.e-10,rtol=0.)
                        self.assertEqual("trail" in r,tag in c.BACKGROUND and mask in c.PAIR)
                        self.assertEqual("post_rgb" in r,tag in c.UNLIT and mask in c.POST)
                        self.assertEqual("interaction_rgb" in r,tag=="event" and mask in c.CROSS)
                    self.assertEqual(z["final"]["steps"],z["final"]["n"])
                    for p in ("reopen","open"):
                        self.assertEqual(z[p+"0"]["n"],z[p+"2"]["n"])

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
                clear = z["clear"]&np.roll(z["clear"],1,axis=0)
                z.update(clear_steps=clear,final_steps=z["final"])
                if tag in c.BACKGROUND:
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
        text = (D/"PRISM.md").read_text()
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
