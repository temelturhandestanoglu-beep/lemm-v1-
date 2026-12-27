"""Scalar integer-centre reference for the predicate, and isolated file-selection tests."""
from pathlib import Path
from math import inf, nan, isfinite
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import overlay as pt
else:
    import overlay as pt


def add(u,v):
    return tuple(a+b for a,b in zip(u,v))


def diff(u,v):
    return tuple(a-b for a,b in zip(u,v))


def norm(v):
    return max(abs(a) for a in v) if all(map(isfinite,v)) else inf


def recipient(p,motion,src,history,w=80,h=72):
    # Coordinates are integer pixel indices. Motion is backward in pixels.
    inside = lambda xy: 0<=xy[0]<w and 0<=xy[1]<h
    v = motion(p)
    q = add(p,v)
    if not inside(q):
        return None
    x,y = src(p),history(q)
    gap = norm(diff(y,x))
    if not isfinite(gap) or gap<=4/2048:
        return None
    for r in (1,8):
        for d0 in ((r,0),(-r,0),(0,r),(0,-r)):
            probe = add(p,d0)
            if not inside(probe):
                continue
            u = motion(probe)
            if not all(map(isfinite,u)):
                continue
            d = tuple(round(k) for k in diff(v,u))
            c,a = add(p,d),diff(p,d)
            b = diff(a,d)
            if d==(0,0) or not inside(c) or not inside(b):
                continue
            if norm(diff(add(c,motion(c)),q))>=.5:
                continue
            if max(norm(diff(motion(a),v)),norm(diff(motion(b),v)))>=.5:
                continue
            qa,qb = add(a,motion(a)),add(b,motion(b))
            if not inside(qa) or not inside(qb):
                continue
            ea,eb = diff(history(qa),src(a)),diff(history(qb),src(b))
            da,db = norm(diff(src(a),x)),norm(diff(src(b),x))
            radius = max(1/2048,norm(diff(src(c),y)),da,db,norm(ea),norm(eb),norm(diff(ea,eb)))
            if gap<=4*radius or sum(i*j for i,j in zip(ea,eb))<0:
                continue
            z = add(x,ea if da<=db else eb)
            if all(0<=f<=1 for f in z):
                return z
    return None


def grid(start=32):
    wall = lambda p: tuple((32+k%32)/256 for k in (*p,p[0]^p[1]))
    stripe = lambda p,i: start+i<=p[0]<start+i+24 and 20<p[1]<60
    bright = (240/256,190/256,100/256)
    edit = (3/256,-2/256,1/256)
    x = lambda p: bright if stripe(p,8) else wall(p)
    mv = lambda p: (-8,0) if stripe(p,8) else (0,0)
    h = lambda p: add(bright if stripe(p,0) else wall(p),edit)
    return mv,x,h,edit


class TestTap(unittest.TestCase):
    def test_shared_texel(self):
        mv,x,h,e = grid()
        for i in range(32,40):
            a = i,45
            c = i+8,45
            self.assertEqual(add(a,mv(a)),add(c,mv(c)))
            self.assertEqual(recipient(a,mv,x,h),add(x(a),e))
            self.assertIsNone(recipient(c,mv,x,h))

    def test_separated_motion_and_invalid_commands(self):
        mv,x,h,e = grid()
        p = 34,45
        for vector in ((0,0),(999,0),(-999,0),(nan,0),(0,-inf)):
            self.assertIsNone(recipient(p,lambda z: vector if z[0]>=40 else mv(z),x,h))
            self.assertIsNone(recipient(p,lambda z: vector if z==p else (0,0),x,h))
        # A nearby vector alone cannot certify a second owner.
        self.assertIsNone(recipient(p,lambda z: (-7,0) if z==(42,45) else (0,0),x,h))
        self.assertIsNone(recipient(p,lambda z: (1,0) if z==(26,45) else mv(z),x,h))

    def test_boundary_and_witness(self):
        mv,x,h,e = grid(3)
        self.assertIsNone(recipient((4,25),mv,x,h))
        mv,x,h,e = grid()
        self.assertIsNone(recipient((34,45),mv,x,lambda z: diff(x(z),e) if z==(26,45) else h(z)))
        self.assertIsNone(recipient((34,45),mv,x,lambda z: (1,1,1) if z==(26,45) else h(z)))
        self.assertIsNone(recipient((34,45),mv,x,lambda z: (nan,0,0) if z==(26,45) else h(z)))
        self.assertIsNone(recipient((34,45),mv,x,x))

    def test_no_desaturation_or_clip(self):
        mv,_,_,_ = grid()
        x = lambda z: (0.9,)*3 if z[0]>=40 else ((.02,)*3 if z[0]<32 else (0.,)*3)
        h = lambda z: (0.9,)*3 if z[0]>=32 else (.01,)*3
        self.assertIsNone(recipient((34,45),mv,x,h))

    def test_contract(self):
        for pair in (("chime",1),("aralik","2"),("spar",3)):
            pt.check_job(*pair)
        for pair in (("v3",1),("spar",2),("Chime",1),("direct",1)):
            with self.assertRaises(ValueError):
                pt.check_job(*pair)
        with self.assertRaises(ValueError):
            pt.destination(pt.LAB/"assets/small")
        stock = (dict(x="A",z="C"),{"dir"})
        allowed = dict(x="B")
        self.assertEqual(pt.check_sets(stock,(dict(x="B",z="C"),{"dir"}),allowed),allowed)
        for new in (dict(x="A",z="C"),dict(x="B",z="Q"),dict(x="B"),dict(x="B",z="C",extra="E")):
            with self.assertRaises(ValueError):
                pt.check_sets(stock,(new,{"dir"}),allowed)

    def test_monitor(self):
        with tempfile.TemporaryDirectory(dir=pt.OUT) as folder,patch.object(pt,"bindings",return_value={
                name:"test_"+name for name in pt.b.NAMES}):
            root=Path(folder)
            (root/pt.BASE).mkdir(parents=True)
            weight = root/"dlssnr-amd/dlssnr-small.bin"
            paths = [weight,*(root/pt.BASE/n for n in (pt.b.NAMES[0],pt.POST,pt.GRADE))]
            for p in paths:
                p.write_text("dummy")
            with pt.watch(root) as seen:
                for p in paths:
                    p.read_bytes()
            got = pt.selection(seen,{},"small")
            self.assertTrue(got["grade_file_opened"])
            self.assertEqual(got["pre"],pt.b.NAMES[0])
            for events,env,network in ((seen[1:],{},"small"),(seen,{},"silver"),
                    (seen+[pt.b.NAMES[2]],{},"small"),(seen,{"NR_HPASS":"1"},"small"),
                    (seen+["temporal_post_fp32.spv"],{},"small")):
                with self.assertRaises(ValueError):
                    pt.selection(events,env,network)
            with self.assertRaises(ValueError):
                with pt.watch(root):
                    paths[1].write_text("dummy replacement")

    def test_build_and_only_two_call_sites(self):
        for filename,pic in (("image_input.glsl","nr_tex"),("fswin_imgout.glsl","nr_src")):
            src=(pt.b.SH/"include"/filename).read_text()
            mod=pt.b.patched(filename,src)
            self.assertEqual(mod.count("pt42recipient("+pic+","),1)
            self.assertEqual(src.count("nr_history_5tap("),mod.count("nr_history_5tap("))
            self.assertIn("nr_temporal[0].x",mod)
            self.assertEqual([line for line in mod.splitlines() if "layout(" in line],
                             [line for line in src.splitlines() if "layout(" in line])
        if (pt.b.HERE/"build.json").exists():
            self.assertEqual(set(pt.bindings()),set(pt.b.NAMES))


if __name__=="__main__":
    unittest.main()
