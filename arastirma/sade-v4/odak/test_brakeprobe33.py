"""Açık Harbor tanısının Vulkan veya geçici dosya gerektirmeyen testleri."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest

import numpy as np

D = Path(__file__).resolve().parent
before = list(sys.path)
T = SimpleNamespace(**runpy.run_path(str(D/"brakeprobe33.py")))
after = list(sys.path)


class BrakeProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(T.OUT.read_text())
        cls.rows = cls.doc["records"]
        cls.main = cls.rows[0]

    def test_sources(self):
        self.assertEqual(before,after)
        for k in (*T.PINS,"brakeprobe33.py"):
            self.assertEqual(T.P.digest(D/k),self.doc["pins"][k])
        for key,tag in [("pinion","harbor31a"),("shuttle","harbor28")]:
            rec=json.loads((D/f"evidence/{tag}_record.json").read_text())
            self.assertEqual(rec["files"]["alt"]["cases"][T.CASE][key],self.doc["captured"][key])
            self.assertEqual(rec["device"],self.doc["device"])
            for k in ("v.comp","renodx_il_sade.spv","renodx_il_sade_ga.spv"):
                self.assertEqual(rec["generated"][f"methods/{key}/{k}"],self.doc["pins"][f"original/{key}/{k}"])
        self.assertEqual(self.doc["equal_bytes_each"],16890*36)
        self.assertEqual(self.doc["frames"],112)

    def test_world(self):
        self.assertEqual(self.main["index"],8205)
        self.assertEqual(len(self.rows),9)
        self.assertEqual(len(T.SCREENS),3*T.ROWS)
        xyz=T.B.coordinates(T.CASE)
        for r in self.rows:
            self.assertEqual(xyz[r["index"]].tolist(),[r["x"],r["y"],3])
            for f in r["frames"]:
                self.assertEqual(f["screen_x"]+f["view"],r["x"])
                self.assertEqual(f["screen_y"],r["y"])
                if f["age"]:
                    self.assertIn((f["screen_x"],f["screen_y"]),T.SCREENS)
                    self.assertEqual(f["event"]["mv"],[f["shift"],0])
                    for side in ("event","control"):
                        for method in T.SRC:
                            q=f[side][method]
                            self.assertEqual(T.A.as_rgb8(q["x"]),f[side]["x"])
                            rgb=r["counts"][method][side][f["age"]-1]
                            self.assertEqual(T.A.as_rgb8(q["output"]),rgb)
        self.assertEqual([f["screen_x"] for f in self.main["frames"]],[62,56,51,50,50])
        self.assertEqual([f["shift"] for f in self.main["frames"]],[6,6,5,1,0])
        self.assertEqual([f["event"]["x"] for f in self.main["frames"]],
                         [[251,49,89]]+[[6,7,9]]*3+[[12,14,18]])

    def test_scale(self):
        # 0, 1 ve iç bölge. F sınırdaysa vektör koşulu açık, aşınca tüm kanallar kapanır.
        i=[0,1,.2]
        den=1/255**2
        for m,expect in [("shuttle",[True]*3),("pinion",[False,False,True])]:
            self.assertEqual(T.carry(m,i,[.2]*3,[den,-den,.01])["scale"],expect)
            self.assertEqual(T.carry(m,i,[.2]*3,[2*den,-den,.01])["scale"],[False]*3)
        first=self.main["frames"][1]["event"]
        for m in T.SRC:
            d=first[m]
            self.assertEqual([d[k] for k in ("goT","slot","flat","trust","available")],[1,1,1,0,0])
            self.assertEqual(d["input"][0],0.)
            self.assertAlmostEqual(d["gainL"][0],.988326967,places=7)
            self.assertEqual(d["guard_mask"],[1,0,0])
            for phase in ("first_transport","second_transport"):
                self.assertEqual(d[phase]["scale"][0],m=="shuttle")
        np.testing.assert_allclose([255*first["shuttle"][k][0] for k in ("dT","nextT")],
                                   [5.79422,11.12121],atol=1.e-5)
        for k in ("dT","nextT"):
            self.assertEqual(first["pinion"][k][0],first["pinion"]["g_fresh"][0])
        self.assertEqual(T.A.as_rgb8(first["shuttle"]["guard"]),first["pinion"]["rgb8"])

    def test_wall(self):
        for u in (2,3):
            frame=self.main["frames"][u]
            for m in T.SRC:
                e=frame["event"][m]
                c=frame["control"][m]
                self.assertEqual([e[k] for k in ("confidence","g_used","v4_valid","goT","corrected")],
                                 [1,1,1,0,0])
                self.assertEqual(c["g_new"],0.)
                self.assertEqual(e["g_fresh"],c["g_fresh"])
                self.assertEqual(T.A.as_rgb8(e["v4_before"]),c["rgb8"])
                self.assertNotEqual(e["rgb8"],c["rgb8"])
                if u==3:
                    for k in ("g_first","g_both"):
                        self.assertEqual(e[k],c[k])
                for a in e["split_code"]:
                    np.testing.assert_allclose((1-e["blend"])*np.array(a["pre_mix"])+e["blend"]*np.array(a["wall"]),
                                               a["final"],atol=1.e-10)
                    np.testing.assert_allclose(np.array(a["source"])+a["delta_pre"]+np.array(a["delta_mix"]),
                                               a["final"],atol=1.e-10)
        split=self.main["frames"][2]["event"]["pinion"]["split_code"]
        np.testing.assert_allclose([p["delta_mix"][0] for p in split],[-2.367749,-2.353197],atol=1.e-6)

    def test_energy_and_risk(self):
        for r in self.rows:
            for group in ("local","counts"):
                for data in r[group].values():
                    self.assertEqual(data,T.S.measure([data["event"],data["control"]]))
        self.assertEqual([self.main["counts"][k]["movement"][0] for k in ("V3","shuttle","pinion")],[10,329,9])
        self.assertEqual([self.main["local"][k]["movement"][0] for k in ("guard_first","guard_second","guard")],
                         [38,105,9])
        actual=np.array([r["counts"]["pinion"]["movement"][:3] for r in self.rows])
        local=np.array([r["local"]["pinion_centres45"]["movement"] for r in self.rows])
        self.assertEqual(actual.sum(0).tolist(),[92,30,18])
        self.assertEqual(local.sum(0).tolist(),[31,1,0])
        worse=[(r["x"],r["y"],a[0],b[0]) for r,a,b in zip(self.rows,actual,local) if b[0]>a[0]]
        self.assertEqual(worse,[(69,108,11,26)])
        group=self.doc["cohort"]
        self.assertEqual([group[k] for k in ("n","better","worse","equal")],[1214,11,0,1203])
        self.assertEqual(group["diff_pixels"],[[11]+[0]*5,[0]*6])
        self.assertEqual([group["stats"][k]["energy"] for k in ("V3","shuttle","pinion")],[9061,12561,11148])
        for row in group["stats"].values():
            self.assertEqual(row["energy"],sum(row["channels"]))


if __name__=="__main__":
    unittest.main()
