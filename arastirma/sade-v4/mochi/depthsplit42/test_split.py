"""CPU-only checks for flag isolation, input identity and signed comparisons."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
import numpy as np

if __package__:
    from . import split as s
else:
    import split as s

sys.path.insert(0,str(s.bs.MOCHI))
try:
    from depth42 import test_depth as fixture
finally:
    sys.path.pop(0)


def trace(plan,rows):
    blocks=[]
    prefix=[]
    mask=None
    for line in fixture.trace("small",plan).splitlines():
        if line.startswith("BLOCK_BEGIN"):
            mask=int(plan[len(blocks)][-1][-3:],2)
            blocks.append([])
        if line.startswith("input "):
            t=int(line.split()[1][2:])
            first=rows[mask,t]
            line+="\n"+(s.SADE+"\n" if not t else "")+"\n".join(first[:2 if not t else 3])
        elif line.startswith("call "):
            if t:
                line+="\n"+"\n".join(first[3:])
            elif " slot=0 " in line:
                line+="\n"+"\n".join(first[2:4])
            else:
                line+="\n"+first[-1]
        if blocks:
            blocks[-1].append(line)
        else:
            prefix.append(line)
    return "\n".join(prefix+sum(blocks,[]))+"\n"


class TestSplit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s.ROOT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=s.ROOT) as root:
            exe=Path(root)/"dry"
            subprocess.run(["g++","-std=c++20",s.bs.HERE/"dry.cpp","-o",exe],check=True,
                           cwd=root,env=dict(os.environ,TMPDIR=root))
            t=subprocess.check_output([exe],text=True).splitlines()
        cls.rows={}
        if len(t)!=640:raise ValueError("trace count")
        for obs,line in zip(t[::2],t[1::2],strict=True):
            m=s.TRACE.fullmatch(line)
            if obs!=f"OBS t={m[1]} i={m[2]} mode={m[4]} slot={m[5]} flags={m[6]}":raise ValueError("raw flags")
            cls.rows.setdefault((int(m[3]),int(m[1])),[]).append(line)

    def test_routes(self):
        self.assertEqual(len(self.rows),64)
        for case,n in (("drop",8),("cube",16),("full",2)):
            plan=s.jobs(case)
            self.assertEqual(len(plan),n)
            text=trace(plan,self.rows)
            self.assertEqual(len(s.d.validate_log(text,0,"small",plan)),n)
            r=s.routes(text,plan)
            self.assertTrue(all(len(v)==40 for v in r.values()))
            for key,v in r.items():
                self.assertEqual(sum((before^after).bit_count() for *_,before,after in v),7*key[-3:].count("0"))

    def test_reject_trace_mutation(self):
        plan=s.jobs("drop")
        text=trace(plan,self.rows)
        for old,new in (("mask=7","mask=6"),("mode=4","mode=2"),("slot=0 before=","slot=1 before="),
                        ("ROUTE ","ERASE "),("after=","after=1"),(s.SADE,""),("t=3 i=1","t=3 i=2")):
            with self.assertRaises(ValueError):
                s.routes(text.replace(old,new,1),plan)
        with self.assertRaises(ValueError):
            s.d.validate_log(text.replace("cumulative_history=1","cumulative_history=0",1),0,"small",plan)

    def test_reset_guide_only_at_store(self):
        for i in range(5):
            m=s.TRACE.fullmatch(self.rows[7,0][i])
            bits=int(m[6],16)
            self.assertEqual(bool(bits&131072),i==0)
            with self.assertRaises(ValueError):
                s.filtered("111",0,int(m[4]),bits^131072)

    def test_require_depth_and_motion(self):
        for index in (0,1,2,3):
            m=s.TRACE.fullmatch(self.rows[7,1][index])
            for bit in (131072,1024,4096,64,256,512,1<<30,1<<31,1<<26):
                with self.assertRaises(ValueError):
                    s.filtered("111",1,int(m[4]),int(m[6],16)^bit)

    def test_contrasts(self):
        cube={mask:{"test":int(mask,2)} for mask in s.CASES["cube"]}
        for key,k in zip(s.NAMES,(4,2,1)):
            values=s.contrasts(cube)[key]
            self.assertEqual(len(values),4)
            self.assertTrue(all(row["on_minus_off"]["test"]==k for row in values))
        with self.assertRaises(ValueError):
            s.jobs("v3")

    def test_synthetic_pair(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as temp:
            trials=[]
            for trial in ("a","b"):
                root=Path(temp)/trial
                root.mkdir()
                for job in s.jobs("full"):
                    fixture.fake_bytes(root,job)
                (root/"record.json").write_text("{}")
                trials.append((root,dict(model="small",blocks={})))
            measurements=s.score("small","full",trials)
            row=measurements["methods"]["111"]
            self.assertEqual(row["summary"]["n"],58104)
            self.assertEqual(row["summary"]["steps"],43040)
            self.assertEqual(row["summary"]["trail"],0.)
            self.assertEqual(row["changed_pixels_vs_111"],dict(stripe=0,bare=0))
            with (root/"stripe111.rgba.r32").open("ab") as f:
                f.write(b"!")
            with self.assertRaises(ValueError):
                s.score("small","full",trials)

    def test_geometry(self):
        # Raw pre-trust effects for t=1..7. This is not an estimate of displayed RGB.
        for scene in ("stripe","bare"):
            _,old=s.d.planes(0,scene,"normal")
            for t in range(1,8):
                _,z=s.d.planes(t,scene,"normal")
                nearest=np.lib.stride_tricks.sliding_window_view(np.pad(z,1,mode="edge"),(3,3)).min((-1,-2))
                altered=(nearest<z)
                self.assertEqual(int(altered.sum()),610 if scene=="stripe" else 0)
                y,x=np.indices(z.shape)
                for wide in (False,True):
                    q=x-8*((nearest if wide else z)==.25)
                    prev=np.lib.stride_tricks.sliding_window_view(np.pad(old,((0,1),(0,1)),mode="edge"),
                                                                  (2,2)).min((-1,-2))[y,q]
                    # Previous 2x2 support includes one extra left column and one top row.
                    # 9 x 280 + 16 without expansion, 9 x 280 + 24 with expansion.
                    self.assertEqual(int((prev<z).sum()),(2544 if wide else 2536) if scene=="stripe" else 0)
                old=z

    @unittest.skipUnless((s.bs.OUT/"split").is_file(),"external host")
    def test_build(self):
        info=s.bs.checked()
        self.assertEqual(info["link"],"-Wl,--wrap=vkCmdPushConstants")
        self.assertIn(" T __wrap_vkCmdPushConstants",subprocess.check_output(["nm",s.bs.OUT/"split"],text=True))

    @unittest.skipUnless((s.d.bd.ROOT/"small-surveya"/"record.json").exists(),"optional prior log")
    def test_baseline(self):
        folder=s.d.bd.ROOT/"small-surveya"
        self.assertEqual(s.sha(folder/"record.json"),"dac0c095ed1207522e5d426ea39df65d04ed897e9aea207d1dcfdd030bd7e4f1")
        self.assertEqual(s.sha(folder/"run.log"),"25b3ba82e5e3779777b375f933ee6a82b98fad67b4d2a7714d3c03ddf1366f08")
        import json
        plan=json.loads((folder/"launch.json").read_text())["jobs"]
        results=s.d.validate_log((folder/"run.log").read_text(),int((folder/"status").read_text()),"small",plan)
        self.assertEqual(len(results),4)
        for rec in results.values():
            self.assertEqual([r["path"] for r in rec["guide"]],[1]+[2]*7)


if __name__=="__main__":
    unittest.main()
