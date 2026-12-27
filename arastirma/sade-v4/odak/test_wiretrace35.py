"""Pinion sıcak çizgi izi. Kalıcı kanıt ve CPU denetimleri."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest

import numpy as np

D=Path(__file__).resolve().parent
before=list(sys.path)
W=SimpleNamespace(**runpy.run_path(str(D/"wiretrace35.py")))
after=list(sys.path)


class Wire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=W.r.R.read(W.OUT)
        cls.rows=cls.doc["records"]
        cls.xyz=W.B.coordinates(W.CASE)
        cls.g=W.B.groups(W.CASE)
        cls.main=cls.rows[0]

    def test_hashes(self):
        self.assertEqual(before,after)
        for key in (*W.PINS,"wiretrace35.py"):
            self.assertEqual(self.doc["pins"][key],W.P.digest(D/key))
        rec=W.r.R.read(D/"evidence/drift31_record.json")
        for k in ("v.comp","renodx_il_sade.spv","renodx_il_sade_ga.spv"):
            self.assertEqual(self.doc["pins"]["pinion/"+k],rec["generated"]["methods/pinion/"+k])
        self.assertEqual(self.doc["captured"],rec["files"]["alt"]["cases"][W.CASE]["pinion"])
        self.assertEqual(self.doc["equal_bytes"],16402*36)
        self.assertEqual(self.doc["device"],rec["device"])
        self.assertEqual(self.doc["frames"],48)

    def test_addresses(self):
        self.assertEqual([self.main[k]for k in ("index","x","y","start","screen_x")],[11966,221,159,11,197])
        self.assertEqual(self.main["previous"]["event"]["rgb"],[28,162,194])
        self.assertEqual(self.main["previous"]["control"]["rgb"],[252,203,164])
        self.assertEqual(len({r["index"] for r in self.rows}),42)
        self.assertEqual({r["index"] for r in self.rows[:14]},
                         set(np.flatnonzero(self.g["line"]&(self.xyz[:,2]==11))))
        for r in self.rows:
            i=r["index"]
            self.assertTrue(self.g["after"][i] and self.g["line"][i])
            self.assertEqual(self.xyz[i].tolist(),[r["x"],r["y"],r["start"]])
            for u,f in enumerate(r["frames"]):
                self.assertEqual(f["frame"],r["start"]+u)
                self.assertEqual(W.B.screen_x(W.PATH,r["x"],f["frame"]),r["screen_x"])
                for side in ("event","control"):
                    d=f[side]
                    self.assertEqual(W.A.as_rgb8(d["output"]),r["counts"]["pinion"][side][u])
                    self.assertEqual(W.A.as_rgb8(d["x"]),[252,203,164])
                    self.assertEqual(d["slot"],f["frame"]%2)

    def test_neighbours(self):
        # Yalnız geometrik örnek. Görünürlük güven ve yaş sınamalarını garanti etmez.
        b=W.B
        x,y,t=self.xyz.T
        line=self.g["line"]&self.g["after"]
        hit=np.zeros((3,len(x)),bool)
        z=b.layers(W.PATH)
        wall=b.wall()
        for dx in (-2,-1,1,2):
            for dy in (-2,-1,1,2):
                if abs(dx)+abs(dy)!=3:
                    continue
                tx,ty=x+dx,y+dy
                ok=np.all(wall[ty,tx]==wall[y,x],1)
                for k in range(3):
                    ok&=z[t-k,ty,tx]==0
                    hit[k]|=ok
        self.assertEqual(hit[:,line&(t==11)].sum(1).tolist(),[14,5,0])
        self.assertEqual(hit[:,line].sum(1).tolist(),[244,61,4])

    def test_threshold(self):
        a=W.carry([0.,1.,.5],[.2,.6,.1],[0.,0.,.03])
        self.assertEqual(a["keep"],[False,False,True])
        b=W.carry([.5,.5,.1],[.6,.6,.6],[.12,.1,-.12])
        self.assertTrue(b["disabled"])
        self.assertEqual(b["keep"],[False,False,False])

    def test_cause(self):
        for r in self.rows:
            e=r["frames"][0]["event"]
            self.assertEqual([e[k] for k in ("goT","crest","flat","trust","paired","searched")],
                             [1,1,0,0,0,True])
            self.assertEqual(e["match_count"],[0,0,0])
            self.assertIsNone(e["best_info"])
            self.assertEqual(e["guard_mask"],[e["slot"],0,0])
        f,g,h=self.main["frames"]
        d=f["event"]
        np.testing.assert_allclose([d["first_transport"]["factor"][0],d["second_transport"]["factor"][0]],
                                   [.175675,.278403],atol=1e-6)
        np.testing.assert_allclose([255*d[k][0] for k in ("x","input","g_fresh","dT","first","nextT","o","output")],
                                   [251.887,236.074,-10.583,-1.859,250.028,-2.946,247.081,246.071],atol=.001)
        self.assertEqual(g["event"]["g_fresh"],g["control"]["g_fresh"])
        self.assertEqual(g["event"]["g_shown1"],d["g_fresh"])
        self.assertEqual(h["event"]["rgb8"],h["control"]["rgb8"])
        self.assertEqual(h["event"]["g_first"],h["control"]["g_first"])
        self.assertEqual(h["event"]["g_both"],h["control"]["g_both"])

    def test_change(self):
        self.assertEqual(self.main["counts"]["pinion"]["movement"],[273,11,0,0,0])
        self.assertEqual(self.main["counts"]["V3"]["movement"],[1,13,0,0,0])
        self.assertEqual([self.main["local"][k]["movement"][0] for k in
                          ("guard_first","guard_second","guard")],[26,98,41])
        for r in self.rows:
            for group in ("counts","local"):
                for v in r[group].values():
                    self.assertEqual(v,W.S.measure([v["event"],v["control"]]))
        for key,subset in (("frame11",self.rows[:14]),("high_odd",self.rows[14:26]),("high_even",self.rows[26:])):
            self.assertEqual(W.summary(subset),self.doc["summary"][key])
        a=self.doc["summary"]["frame11"]
        self.assertEqual([a[k]["step"] for k in ("V3","pinion","guard_first")],[68,2899,1103])
        self.assertEqual(a["guard_first"]["better"],14)
        self.assertEqual(a["guard_first"]["first_clean_changed"],0)


if __name__=="__main__":
    unittest.main()
