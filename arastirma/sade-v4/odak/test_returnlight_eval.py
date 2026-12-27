"""Arithmetic-only tests. Do not import a real display, network or score record."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

D = Path(__file__).resolve().parent
c = SimpleNamespace(**runpy.run_path(str(D/"returnlight_eval.py")))
G,V = c.G,c.V


def fake_data():
    """Independent 16×16 constant image. Masks are artificial arithmetic fixtures."""
    t,y,x = np.indices((26,16,16))
    core = (t>=4)&(x>=5)&(x<11)&(y>=5)&(y<11)
    stage = np.zeros(len(t),int)
    stage[4:8] = stage[12:17] = 1
    d = dict(refs=np.array([3,11]),cuts=np.array([8,17]),stage=stage,
             phase_ref=2+np.arange(len(t))%2,trust=np.ones(t.shape))
    z = {k:core for k in ("all","valid","wall","clear",*c.CONTRAST,*c.DETAIL)}
    z.update(short=core&(t>8)&(t<=11),long=core&(t>17),last=core&(t==25))
    z["final"] = z["long"]
    for k in c.RELEASE:
        select = (t==8) if k.startswith("odd") else ((t==17) if k.startswith("even") else ((t==8)|(t==17)))
        z[k] = core&select
    for k in c.OPEN:
        z[k] = core&(t==int(k[-1])+(8 if k.startswith("odd") else 17))
    for k in c.STILL:
        if k not in z:
            start = 8 if k.startswith("short") else 17
            z[k] = core&(t==start+int(k[-1])) if k[-1].isdigit() else z[k.split("_")[0]]
    images = {k:np.full((*t.shape,3),.25) for k in G.STREAMS}
    mv = {k:{g:np.zeros((*t.shape,2)) for g in G.GUIDES} for k in G.STREAMS}
    by = {g:dict(matched_guide=z["matched5"]) for g in G.GUIDES}
    return G.freeze((images,mv,z,by,d))


def fixture():
    return SimpleNamespace(model=lambda x,op:x,sat=lambda x:x,boost=lambda *v:0.)


def fake_tuple():
    x = np.full((2,2,3),.25)
    t = (x,x,x,None,0,np.zeros_like(x),np.zeros_like(x),np.ones((2,2)),np.zeros((2,2)),np.zeros((2,2,2)))
    G.freeze(t[:3]+t[5:])
    return t


class ReturnlightEval(unittest.TestCase):
    def test_source_pins(self):
        self.assertEqual(G.PIN,c.SCENE)
        self.assertEqual(V.sha(D/"returnlight_scene.py"),"d77d3b87cce8896afc8c224d9012029e4c905a252ae10c14e859c2a029fb724e")
        self.assertEqual(V.sha(D/"evidence/returnlight_scene.json"),"b7b7b7c2808a65311a7b438a55e8bd47fb4cbf9e96d13e45637c84b5b4b52342")
        self.assertTrue(all((D/p).is_file() for p in c.FILES))

    def test_adapters(self):
        one = SimpleNamespace(NAMES=["first"],apply=lambda t:dict(first=t[0]))
        two = SimpleNamespace(PLAN={"second":0},batch=lambda t:dict(second=t[2]))
        with patch.object(V,"load_path",side_effect=[one,two]):
            fn,names = c.adapters(["left","right"])
        self.assertEqual(names,("first","second"))
        self.assertEqual(tuple(fn(fake_tuple())),names)
        with patch.object(V,"load_path",return_value=two):
            with self.assertRaises(ValueError):
                c.adapters(["a","b"])
        with self.assertRaises(ValueError):
            c.methods(["v3"])
        with self.assertRaises(ValueError):
            c.methods([])
        one.apply = lambda t:dict(wrong=t[0])
        with patch.object(V,"load_path",return_value=one):
            changed,_ = c.adapters(["left"])
        with self.assertRaises(ValueError):
            changed(fake_tuple())

    def test_display(self):
        t = fake_tuple()
        m = SimpleNamespace(q=fixture(),apply=lambda u:dict(ok=u[0]),names=("ok",),memo={})
        k,vals = c.display(t,m,True)
        self.assertEqual(k,V.digest(t))
        self.assertTrue((vals==.25).all())
        self.assertIs(vals,c.display(t,m,False)[1])
        m.apply = lambda v:dict(ok=v[0] if v[3] is None else v[3])
        with self.assertRaises(AssertionError):
            c.display(t,m,True)
        m.apply = lambda v:dict(ok=np.full_like(v[0],1.01))
        with self.assertRaises(AssertionError):
            c.display(t,m,True)

    def test_zero_error(self):
        data = fake_data()
        calls = []
        def fake_apply(t):
            calls.append(t[3] is None)
            return dict(exact=t[0])
        run = c.runner(fake_apply,("exact",))
        model = SimpleNamespace(q=fixture(),apply=fake_apply,names=("exact",),contrast=run.contrast)
        peaks = c.empty_peaks()
        with patch.object(V,"load_path",side_effect=AssertionError("real model")):
            result = c.case(data,"wide",1,"broken",model,2,peaks)
        self.assertTrue(any(calls) and not all(calls))
        for code in c.CODES:
            for name,row in result.items():
                zones = row[code]
                for key in ("mae","temporal","detail","chroma_loss","chroma_gain"):
                    self.assertEqual(zones["all"][key],[0.,0.])
                self.assertEqual(zones["long"]["step_colour"],[0.,0.])
                self.assertEqual(zones["last"]["new_step"],[0,0])
                self.assertEqual(zones["even"]["between_rgb"],[0.,0.])
                self.assertEqual(zones["odd"]["cycle_colour"],[0.,0.])
                self.assertEqual("trail" in zones["matched5"],name!="wall")
                if name=="event":
                    self.assertEqual(zones["matched5"]["cause_rgb"],[0.,0.])
                    self.assertEqual(row["contrast"][code]["all"]["mae"]["worse"],[0])

    def test_phase_and_patch(self):
        _,_,z,_,d = fake_data()
        y = np.zeros((*z["all"].shape,2,3))
        y[2,:,:,1] = 1.
        y[8,:,:,1] = 3.
        y[11,:,:,1] = 4.
        y[17,:,:,1] = 5.
        top = {k:{} for k in z}
        rows = {k:dict(patches=int(mask[:,7:-7,7:-7].sum())) for k,mask in z.items()}
        c.returns(y,d,z,rows,top,6)
        self.assertEqual(rows["odd"]["cycle_rgb"],[0.,2.])
        self.assertEqual(rows["odd"]["localref_rgb"],[0.,3.])
        self.assertEqual(rows["even"]["cycle_rgb"],[0.,5.])
        self.assertEqual(rows["even"]["localref_rgb"],[0.,1.])
        self.assertEqual(rows["even"]["new_localref_rgb"],[0,0])
        self.assertEqual(rows["even"]["between_rgb"],[0.,2.])
        self.assertEqual(rows["even"]["new_between_rgb"],[0,36])
        self.assertEqual(top["even"]["between_patch_growth"][1].tolist(),[2.,0.,2.,6.,17.,7.,7.])
        self.assertEqual(top["odd"]["cycle_frame"][1].tolist(),[2.,0.,2.,6.,8.,-1.,-1.])

    def test_rgb_and_colour_steps(self):
        y = np.zeros((2,1,3,2,3))
        y[1,0,0,1] = [1.,-1.,0.]
        y[1,0,1,1] = 2.
        y[1,0,2,0] = [0.,2.,0.]
        y[1,0,2,1] = [0.,3.,0.]
        m = np.zeros(y.shape[:3],bool)
        m[1] = True
        row,top = {},{}
        c.steps(y,m,row,top,3)
        self.assertEqual(row["steps"],3)
        self.assertEqual(row["stable_step"],2)
        self.assertEqual(row["new_step"],[0,1])
        self.assertEqual(row["new_colour"],[0,1])
        self.assertEqual(top["new_colour_growth"][1].tolist(),[2.,0.,2.,3.,1.,0.,0.])
        self.assertAlmostEqual(row["step_rgb"][1],11./9.)

    def test_local_guard(self):
        images,_,_,_,d = data = fake_data()
        goals = {k:a.copy() for k,a in images.items()}
        sets = {k:c.masks(data,k,"exact") for k in G.STREAMS}
        c.check_inputs(images,goals,d,sets)
        goals["event"][8,8,8] += 1.e-12
        with self.assertRaises(AssertionError):
            c.check_inputs(images,goals,d,sets)
        changed = {**images,"event":images["event"].copy()}
        changed["event"][7,3,3,1] += 1.e-12
        with self.assertRaises(AssertionError):
            c.check_inputs(changed,images,d,sets)


if __name__=="__main__":
    unittest.main()
