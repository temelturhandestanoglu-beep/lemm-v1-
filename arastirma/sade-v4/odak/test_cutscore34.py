"""Tam boyutlu girdi üretmeden ve Vulkan açmadan, yalnız küçük yapay bellekteki renk dizileri."""
import unittest
from unittest.mock import patch
import sys
from types import SimpleNamespace
import numpy as np
import cutscore34 as s

B = s.B
H,W = 16,17


def tiny():
    return {k:np.zeros((B.offset(k)+128,H,W,3),np.uint8) for k in B.ARMS}


def hashes(data):
    return {k:s.digest(a) for k,a in data.items()}


def fake_planes(k,i):
    style,phase = B.key(k,i)
    return (np.full((H,W,4),style+3*phase,np.uint8),np.zeros((H,W,2),"<f2"),np.ones((H,W),"<f4"))


class Tiny(unittest.TestCase):
    def setUp(self):
        g = patch.object(B,"planes",side_effect=AssertionError("tam görüntü yolu yasak"))
        g.start()
        self.addCleanup(g.stop)

    def test_field_and_peaks(self):
        rng = np.random.default_rng(3401)
        a,b = rng.integers(-255,256,(2,18,6,7,3),dtype=np.int16)
        u = s.measure(a,b)
        self.assertEqual(u,s.measure(a,b,audit=True))
        for i in range(len(a)):
            def direct(t):
                z = t.astype(np.int64)
                return (np.abs(z[i]).sum(-1),
                        ((z[i,...,[0,2]]-z[i,...,1])**2).sum(0),
                        ((z[i]-z[i-1])**2).sum(-1) if i else None)
            for key,x,y in zip(s.METRICS,direct(a),direct(b),strict=True):
                if x is None:
                    self.assertIsNone(u["local"][key]["peak"][i])
                    continue
                for kind,data in (("peak",x),("delta",x-y)):
                    row = u["local"][key][kind][i]
                    r,c = map(int,np.unravel_index(data.argmax(),data.shape))
                    self.assertEqual(row[:4],[5+c,5+r,x[r,c],y[r,c]])
                    val,rr,cc = max((data[k:k+5,l:l+5].sum(),-k,-l)
                                     for k in range(2) for l in range(3))
                    self.assertEqual(row[4:6],[7-cc,7-rr])
                    self.assertEqual(row[6]-(row[7] if kind=="delta" else 0),val)

    def test_ties_and_signed_loss(self):
        a = np.zeros((3,6,7,3),np.int16)
        b = np.full_like(a,2)
        p = s.measure(a,b)["worst"]
        self.assertEqual(p["trail"]["delta"]["patch"],
                         dict(frame=0,x=7,y=7,method=0,V3=150,value=-150))
        self.assertEqual(p["step"]["peak"]["frame"]["frame"],1)
        a[1,2,[5,3]] = 1
        a[2,1,1] = 1
        best = s.measure(a,b)["worst"]["trail"]["peak"]["pixel"]
        self.assertEqual((best["frame"],best["x"],best["y"]),(1,8,7))
        self.assertIsNone(s.measure(a[:1],b[:1])["worst"]["step"]["peak"])

    def test_timing_and_levels(self):
        a = np.zeros((128,5,6,3),np.int16)
        a[0,0,0:3,0] = [1,2,3]
        a[95,1,1] = [255,-255,255]
        a[96,1,1] = [-255,255,-255]
        z = s.measure(a,np.zeros_like(a))
        first = z["periods"]["0-0"]
        self.assertIsNone(first["temporal"])
        self.assertEqual((first["changed"],first["over1"],first["over2"]),(3,2,1))
        self.assertEqual(z["periods"]["1-5"]["step_sq"],14)
        self.assertEqual(z["periods"]["entry"]["step_sq"],3*510**2)
        self.assertEqual(z["periods"]["still"]["step_sq"],3*255**2)
        self.assertEqual(z["periods"]["stop"]["transitions"],32*30)
        self.assertEqual(z["periods"]["all"]["transitions"],127*30)
        self.assertEqual(z["frames"][95][6],2*510**2)
        self.assertEqual(z["frames"][95][5],2*510)
        self.assertEqual(z["worst"]["step"]["peak"]["frame"]["frame"],96)
        self.assertEqual(z["worst"]["step"]["peak"]["frame"]["mean"],3*510**2/30)

    def test_stop_return(self):
        z = np.zeros((128,5,5,3),np.int16)
        z[96:,0,0,0] = 1
        z[[96,98,105],0,1,0] = 1
        z[[94,96],0,2,0] = 1
        z[100:,0,3,0] = 1
        d = s.decay(z)
        self.assertEqual((d["last"],d["stop_last"]),(127,127))
        self.assertEqual(d["never_extinguished"]["n"],1)
        self.assertEqual(d["returns_in_stop"]["n"],1)
        self.assertEqual(d["returns_including_travel"]["n"],2)
        self.assertEqual(d["returns_in_stop"]["bits"][:2],"02")
        self.assertEqual(sum(d["returns_per_frame"]),3)
        self.assertEqual(sum(d["stop_last_histogram"]),4)
        self.assertIsNone(s.decay(z*0)["last"])

    def test_colour(self):
        v = np.zeros((128,5,5,3),np.uint8)
        a = v.copy()
        v[96:,0,1,1] = 1
        a[96:,0,0] = [2,1,2]
        a[96:,0,1] = [2,0,2]
        a[96:,0,2] = [2,0,0]
        a[96:,0,3] = [3,3,3]
        rec = s.colour_jumps(a,v)
        self.assertEqual(rec["periods"]["entry"],dict(stable=24,added=1))
        self.assertEqual(rec["periods"]["still"]["added"],0)
        self.assertEqual(rec["periods"]["all"]["added"],1)
        self.assertIsNone(rec["frames"][0])

    def test_cycles(self):
        x = np.zeros((128,5,5,3),np.uint8)
        x[16:32] = 10
        x[32:48] = 15
        p,f = (s.cycles(x,first) for first in (False,True))
        self.assertEqual(p[16,0,0,0],5)
        self.assertEqual(f[16,0,0,0],15)
        self.assertEqual(p[32,0,0,0],-15)
        z = s.measure(p,p,offset=16,cycle=True)
        self.assertIsNone(z["frames"][0][10])
        self.assertEqual(z["phases"][7]["n"],5*25)
        self.assertEqual(z["periods"]["16-31"]["step_sq"],0)
        self.assertEqual(z["worst"]["step"]["peak"]["frame"]["frame"],48)

    def test_game_hashes(self):
        pins = {k:[[s.digest(z) for z in fake_planes(k,i)] for i in range(len(a))]
                for k,a in tiny().items()}
        with patch.object(B,"planes",side_effect=fake_planes):
            game = s.game_pixels(pins)
            self.assertEqual(game["cold"].shape,(128,H,W,3))
            for k in B.ARMS:
                for i in range(len(pins[k])):
                    if B.key(k,i)==(0,2):
                        pins[k][i][1] = "forged"
            B.check_matches(pins)
            with self.assertRaises(ValueError):
                s.game_pixels(pins)

    def test_controls(self):
        x = tiny()
        game = tiny()
        signs = hashes(x)
        x["repeat_a"][31,0,1,2] = 1
        with self.assertRaisesRegex(ValueError,"A ve A′"):
            s.verify_method(x,game,hashes(x),"tiny")
        with self.assertRaisesRegex(ValueError,"ham çıktı"):
            s.verify_method(x,game,signs,"tiny")
        x["repeat_a"][31,0,1,2] = 0
        x["repeat_a"][159,0,1,2] = 1
        with self.assertRaisesRegex(ValueError,"A ve A′"):
            s.verify_method(x,game,hashes(x),"tiny")
        with self.assertRaises(ValueError):
            s.network([("other",x)],"tiny",["V3","other"],game,{},False)

    def test_capture_gate(self):
        # Ortamdan hiçbir kayıt açmadan sahte koşucuyla olumsuz kontroller.
        runner = SimpleNamespace(NETS=("base","alt"),verify_capture=lambda *_:"r",
                                 digest=lambda *_:"r",read=lambda *_:cfg)
        cfg = dict(methods=[dict(name="V3"),dict(name="demo")],candidate="demo",strength=3.,
                   version=3,prepared_sha256="p",sources={"source":"s"},files={"base":{},"alt":{}},
                   frames_per_method=768,calls_per_method=773,frames=3072,calls=3092)
        with patch.dict(sys.modules,cutrun34=runner), patch.object(s,"sources",return_value={"source":"s"}):
            with self.assertRaises(ValueError):
                s.score("fake","p","wrong")
            with self.assertRaises(ValueError):
                s.score("fake","wrong","r")
            for key,bad in (("strength",2.),("version",4),("sources",{"source":"changed"}),
                            ("candidate","V3"),("calls",3091),("files",{"base":{}})):
                with patch.dict(cfg,{key:bad}), self.assertRaises(ValueError):
                    s.score("fake","p","r")

    def test_two_methods(self):
        v,a,game = tiny(),tiny(),tiny()
        v["b"][32,5,5,0] = 1
        a["b"][32,5,5,0] = 3
        a["b"][32,0,0] = 255
        a["join"][32,5,5,0] = 4
        a["a"][:32,5,5] = 250
        a["repeat_a"][:] = a["a"]
        data = {"V3":v,"demo":a}
        files = {"arms":{k:hashes(u) for k,u in data.items()}}
        out = s.network(data.items(),"tiny",list(data),game,files,False)
        other = s.network(data.items(),"tiny",list(data),game,files,True)
        self.assertEqual(s.encode(out),s.encode(other))
        item = out["demo"]
        self.assertEqual(item["pairs"]["b-a"]["frames"][0][:4],[3,0,0,3])
        self.assertEqual(item["pairs"]["b-join"]["frames"][0][:4],[-1,0,0,1])
        self.assertEqual(item["pairs"]["b-a"]["worst"]["trail"]["delta"]["pixel"]["value"],2)
        self.assertEqual(item["effect"]["a"]["prefix"]["periods"]["all"]["absolute"],32*750)
        self.assertIsNone(item["effect"]["a"]["common"]["frames"][0][10])
        self.assertEqual(item["new_colour"]["a"]["common"]["periods"]["all"]["added"],0)


if __name__=="__main__":
    unittest.main()
