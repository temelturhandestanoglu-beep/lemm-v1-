"""Synthetic, scalar tests. No data or outputs from trained models."""
from pathlib import Path
import unittest
from math import inf,nan

if __package__:
    from . import lowtap as m
else:
    import lowtap as m


X=(.125,.25,.25)
H=(.875,.75,.5)
E=(.03125,-.015625,.0078125)


def fixture(left=24,dx=8,x=X,h=H,v=(0,0)):
    return [m.Receiver((left+i,16),v,x,h) for i in range(4)]


def flow(p):
    return (-8,0) if 32<=p[0]<56 else (0,0)


def sample(rs=None,motion=flow,current=lambda p:X,history=lambda p:m.add(X,E),**kw):
    return m.group(rs or fixture(),(80,48),motion,current,history,**kw)


class Tests(unittest.TestCase):
    def test_untouched(self):
        for rs in (fixture(h=X),fixture(h=m.add(X,E)),fixture(h=(.375,.25,.25)),
                   fixture(v=(-8,0)),fixture(v=(1e-12,0)),fixture(v=(nan,0)),fixture(h=(nan,0,0))):
            out=sample(rs)
            self.assertEqual([r[1] for r in out],[0]*4)
            self.assertEqual([r[0] for r in out],[r.h for r in rs])

    def test_static_and_moving_owner(self):
        for base in range(0,32,4):
            first=sample(base=base)
            second=sample(fixture(left=32,v=(-8,0)),base=base)
            for i,(a,b) in enumerate(zip(first,second)):
                self.assertEqual(a[0],m.add(X,E))
                self.assertEqual(a[3],"transport")
                self.assertEqual(b[3],"quiet")
                self.assertEqual(b[1],0)
                self.assertEqual(a[1],4)
                self.assertEqual(a[2][1],("motion_owner",(32+i,16)))
                self.assertEqual(a[2][-1],("history_witness",(16+i,16)))
                self.assertEqual(m.add((32+i,16),flow((32+i,16))),(24+i,16))
        self.assertEqual([a[1]+b[1] for a,b in zip(sample(),sample())],[8]*4)

    def test_zero_flow_large_gap(self):
        # A static strong style change is not distinguishable before the initial probe.
        rows=sample(motion=lambda p:(0,0))
        self.assertTrue(all(r[1]==1 and r[0]==H for r in rows))

    def test_motion_magnitude_not_fixed(self):
        # The scout offset is 8, but the actual displacement is derived and verified.
        rows=sample(motion=lambda p:(-5,0) if p[0]>=29 else (0,0))
        self.assertTrue(all(r[3]=="transport" for r in rows))
        self.assertEqual(rows[0][2][1],("motion_owner",(29,16)))
        self.assertEqual(rows[0][2][2],("current_witness",(19,16)))

    def test_false_owner_and_offscreen(self):
        # Only a scout, no actual second owner at p + 5.
        for bad in ((0,0),(-4.5,0),(-5.5,0),(-5,1),(nan,0),(inf,0)):
            def mv(p):
                return (-5,0) if p==(32,16) else bad
            self.assertTrue(all(r[0]==H for r in sample(motion=mv)))
        self.assertTrue(all(r[0]==H for r in sample(fixture(left=0),lambda p:(-8,0))))
        self.assertTrue(all(r[0]==H for r in sample(fixture(left=76),lambda p:(8,0))))
        self.assertTrue(all(r[0]==H for r in sample(motion=lambda p:(-100000,0))))

    def test_incompatible_witness(self):
        self.assertTrue(all(r[0]==H for r in sample(current=lambda p:H)))
        self.assertTrue(all(r[0]==H for r in sample(history=lambda p:(nan,0,0))))
        self.assertTrue(all(r[0]==H for r in sample(history=lambda p:H)))
        opposite=lambda p:m.add(X,E) if p[0]%2 else m.sub(X,E)
        self.assertTrue(all(r[0]==H for r in sample(history=opposite)))
        black=fixture(x=(0.,.25,.25))
        self.assertTrue(all(r[0]==H for r in sample(black,history=lambda p:m.sub(X,E))))

    def test_subgroup_support(self):
        m.require_wave(32,0x19,True)
        for width in (4,8,16,64,128):
            with self.assertRaises(ValueError):
                m.require_wave(width,0x19,True)
            self.assertTrue(all(r[1]==0 and r[0]==H for r in sample(width=width)))
        for missing in (m.BASIC,m.BALLOT,m.SHUFFLE):
            with self.assertRaises(ValueError):
                m.require_wave(32,m.REQUIRED^missing,True)
        with self.assertRaises(ValueError):
            m.require_wave(32,m.REQUIRED,False)

    def test_inactive_and_diverged(self):
        for mask in range(15):
            self.assertTrue(all(r[0]==H for r in sample(active=mask)))
            self.assertTrue(all(r[0]==H for r in sample(after=mask)))
        for offset in range(0,32,4):
            for bits in range(16):
                for votes in range(16):
                    for i in range(4):
                        for second in (True,False):
                            addr=m.readers(offset+i,bits<<offset,votes<<offset,second)
                            if addr is None:
                                self.assertFalse(bits&(1<<i))
                            else:
                                source,valid=addr
                                self.assertTrue((bits<<offset)&(1<<source))
                                if valid:
                                    self.assertEqual(bits,15)
                                    self.assertTrue((votes<<offset)&(1<<source))
                                else:
                                    self.assertEqual(source,offset+i)

    def test_counterexample(self):
        # Two surfaces may project to the same centre but both have the current
        # dark colour after lighting changes. The rule does not read owner RGB.
        def lit(p):
            return X
        rows=sample(current=lit)
        self.assertEqual(lit((32,16)),X)
        self.assertTrue(all(r[3]=="transport" for r in rows))

    def test_shader_contract(self):
        code=Path(__file__).with_name("lowtap.glsl").read_text()
        self.assertEqual(code.count("lt42motion("),3) # definition and two reads
        self.assertEqual(code.count("textureLod("),1)
        self.assertEqual(code.count("texelFetch("),2)
        self.assertEqual(code.count("subgroupBallot("),4)
        self.assertEqual(code.count("subgroupShuffle("),3)
        self.assertNotIn("imageStore",code)
        self.assertNotIn("history_strength",code)


if __name__=="__main__":
    unittest.main()
