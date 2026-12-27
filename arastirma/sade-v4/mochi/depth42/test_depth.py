"""CPU-only tests. No Vulkan loader or model invocation."""
import tempfile
from pathlib import Path
import unittest
import numpy as np

if __package__:
    from . import depth as d
else:
    import depth as d


def trace(model,jobs):
    """Hand-built log fixture. The expected paths are independent of schedule()."""
    layers = 76 if model=="small" else 152
    label = "CC_SMALL_FP8" if model=="small" else "CC_SILVER_AARDWOLD"
    rows = [
        "Vulkan 1.4 llvmpipe (LLVM 20.1.2, 1024 bits) type=4 maxPushConstantsSize=256",
        "CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings",
        "subgroup=32..32 compute32=1 explicitLayout=1/1/1 FP16=1 storage8/16=1/1 BDA=1",
        "measured subgroup=32 subgroups=1 shuffle-mask=ffffffff",
        f"[nr] network {label} (caller)",
        f"{layers} of {layers} layers have a kernel",
        f"model={model.title()} steps={layers+1} extent=320x320"
    ]
    for i,(_,strength,scene,kind,policy,key) in enumerate(jobs):
        off = kind=="none" or (policy=="gain" and strength in ("1","2"))
        paths = "00000000" if off else ("12201222" if kind=="gap" else "12222222")
        rows.extend([f"BLOCK_BEGIN index={i} strength={strength} scene={scene} frames=8 live=0",
                     f"Sade slot=3 strength={strength}",
                     "[nr] RenoDX stage: 320x320 (network 320x320), SDR (legacy codec), frame format 37",
                     f"scene={scene}",f"GUIDE map={kind} policy={policy} inverted={int(kind=='inverted')}"])
        for t,state in enumerate(paths):
            present = int(kind!="none" and (kind!="gap" or t!=3))
            rows.append(f"input t={t} depth={present}")
            if not t:
                rows.append("[nr] RenoDX stage: Interleaved depth preference on (depth mode 1)")
                if not off:
                    rows.append("[nr] RenoDX stage: Interleaved reads the game's depth (VkFormat 100, 320x320, layout 1 -> 1)")
            for k in ((0,1) if not t else (t%2,)):
                rows.append(f"call frame={t} slot={k} reset={int(t==0)} history={int(t>0)} dispatches={layers+1}")
            calls = 2 if not t else 1
            rows.extend([f"guide t={t} readback={present} bound={int(state!='0')} used={int(state=='2')} path={state}",
                         f"frame={t} calls={calls} dispatches={calls*(layers+1)} cumulative_history={t} "
                         f"changed=1 R=32..{240 if scene=='stripe' else 63}"])
        rows.append(f"BLOCK_END index={i} calls=9 history=7 live=0")
    return "\n".join(rows+[f"TRAINED_DEPTH_PASS blocks={len(jobs)}"])+"\n"


def fake_bytes(directory,job):
    label = job[-1]
    with (directory/(label+".rgba")).open("xb") as f,(directory/(label+".rgba.r32")).open("xb") as z:
        for t in range(8):
            source,depth = d.planes(t,job[2],job[3])
            rgba = np.full((320,320,4),255,dtype=np.uint8)
            rgba[...,:3] = source
            rgba[0,0,2]+=1
            f.write(rgba.tobytes())
            if depth is not None:
                z.write(depth.tobytes())


class DepthTests(unittest.TestCase):
    def test_schedule_full_gain(self):
        for strength in "123":
            for policy in ("gain","full"):
                path = lambda kind:[s["path"] for s in d.schedule(strength,kind,policy)]
                self.assertEqual(path("none"),[0]*8)
                if policy=="gain" and strength!="3":
                    self.assertEqual(path("normal"),[0]*8)
                    self.assertEqual(path("gap"),[0]*8)
                else:
                    self.assertEqual(path("gap"),[1,2,2,0,1,2,2,2])
                    for kind in ("normal","inverted","wrong"):
                        self.assertEqual(path(kind),[1,2,2,2,2,2,2,2])

    def test_planes(self):
        rgb,n = d.planes(0,"stripe","normal")
        self.assertEqual(n.dtype,np.dtype("<f4"))
        self.assertEqual(np.count_nonzero(n==.25),24*279)
        self.assertEqual(n[20,32],.75)
        self.assertEqual(n[21,32],.25)
        self.assertEqual(n[299,55],.25)
        self.assertEqual(n[299,56],.75)
        self.assertEqual(n[300,32],.75)
        self.assertEqual(rgb[21,32].tolist(),[240,190,100])
        self.assertEqual(rgb[20,40].tolist(),[40,52,60])
        for t in (0,3,7):
            rgb,n = d.planes(t,"stripe","normal")
            for kind in d.MAPS:
                other,z = d.planes(t,"stripe",kind)
                np.testing.assert_array_equal(other,rgb)
                if kind=="none" or kind=="gap" and t==3:
                    self.assertIsNone(z)
                elif kind=="inverted":
                    np.testing.assert_array_equal(n+z,1)
                elif kind=="wrong":
                    np.testing.assert_array_equal(d.planes(7-t,"stripe","normal")[1],z)
                else:
                    np.testing.assert_array_equal(n,z)
            self.assertTrue((d.planes(t,"bare","wrong")[1]==.75).all())
            self.assertTrue((d.planes(t,"bare","inverted")[1]==.25).all())

    def test_logs(self):
        jobs = [("v3",power,scene,kind,policy,"_".join((power,scene,kind,policy)))
                for power in "123" for scene in ("stripe","bare")
                for policy in ("gain","full") for kind in d.MAPS]
        for model in ("small","silver"):
            records = d.validate_log(trace(model,jobs),0,model,jobs)
            self.assertEqual(len(records),60)
            self.assertEqual(sum(r["used"] for r in records["1_bare_gap_full"]["guide"]),5)
            self.assertEqual(sum(r["used"] for r in records["2_stripe_normal_gain"]["guide"]),0)
            self.assertEqual(sum(r["used"] for r in records["3_stripe_normal_gain"]["guide"]),7)

    def test_reject_path_or_guide_failures(self):
        jobs = [("v3","3","stripe","gap","gain","a"),("v3","1","bare","normal","full","b")]
        text = trace("small",jobs)
        for key,value in (("t=3 depth=0","t=3 depth=1"),("readback=1","readback=0"),
                          ("t=4 readback=1 bound=1 used=0 path=1","t=4 readback=1 bound=1 used=1 path=2"),
                          ("path=2","path=1"),("used=1","used=0"),("policy=full","policy=gain"),
                          ("frame=2 slot=0","frame=2 slot=1"),("slot=0","slot=1"),("calls=2","calls=1"),
                          ("bound=1","bound=0"),("BLOCK_END","END"),("scene=bare","scene=stripe"),
                          ("VkFormat 100","VkFormat 98"),("reset=0","reset=1"),(d.DEPTH_LOG,""),
                          (d.MODE_LOG,""),("dispatches=77","dispatches=76"),("history=1","history=0")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                d.validate_log(text.replace(key,value,1),0,"small",jobs)
        for line in ("fallback","SYNC-HAZARD","VUID-","Validation Warning","NR_IL_DEPTH","input t=0"):
            with self.assertRaises(ValueError):
                d.validate_log(line+"\n"+text,0,"small",jobs)
        for rc in (1,77,-9):
            with self.assertRaises(ValueError):
                d.validate_log(text,rc,"small",jobs)

    def test_raw_integrity(self):
        jobs = [("v3","3","stripe","gap","gain","g"),("v3","2","bare","none","full","b")]
        records = d.validate_log(trace("silver",jobs),0,"silver",jobs)
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            for job in jobs:
                fake_bytes(directory,job)
                key = job[-1]
                rows = records[key]["measurements"]
                result = d.verify_raw(directory,job,rows)
                self.assertEqual(sum(h is not None for h in result["depth_frame_sha256"]),7 if key=="g" else 0)
                with (directory/(key+".rgba.r32")).open("r+b") as output:
                    output.write(b"\xff")
                with self.assertRaises(ValueError):
                    d.verify_raw(directory,job,rows)
                with (directory/(key+".rgba")).open("r+b") as output:
                    output.seek(3)
                    output.write(b"\x00")
                with self.assertRaisesRegex(ValueError,"RGBA"):
                    d.verify_raw(directory,job,rows)

    def test_bindings(self):
        for name in ("gauss42","spline42","expand42"):
            d.jobs_checked([(name,"3","stripe","normal","gain","z")])
            self.assertNotIn(name,d.g.EXTRA)
            for strength in "12":
                with self.assertRaises(ValueError):
                    d.jobs_checked([(name,strength,"stripe","normal","gain","z")])
        job = ["v3","3","stripe","normal","full","f"]
        with self.assertRaises(ValueError):
            d.jobs_checked([job,job])
        for k in range(len(job)):
            altered = job.copy()
            altered[k] = "../invalid"
            with self.assertRaises(ValueError):
                d.jobs_checked([altered])

    def test_repeat(self):
        a = {"model":"small","blocks":{"f":{"rgba_sha256":"a","block_sha256":"1"}}}
        b = {"model":"small","blocks":{"f":{"rgba_sha256":"a","block_sha256":"2"}}}
        d.compare(a,b)
        b["blocks"]["f"]["rgba_sha256"] = "changed"
        with self.assertRaises(ValueError):
            d.compare(a,b)

    def test_build(self):
        self.assertEqual(d.sha(d.bd.HERE/"build.json"),d.BUILD)
        if d.bd.OUT.exists():
            record = d.bd.checked()
            self.assertEqual(record["products"]["depth"],
                             "2cf95f461abf0c98c7b9c44c4bc0b0d273baeaa06a1d824c4d31bb39017e172b")
            src = (d.bd.OUT/"depth.cpp").read_text()
            for item in ("stage.depth_path()","facts.il_depth_bound==bound","facts.il_depth_used==paired",
                         "readGuide(guide)","f.depth_gain_only=gain","f.depth=upload(guide)",
                         "rt.record_engine(gpu.cmd,e,controls)"):
                self.assertEqual(src.count(item),1)
            self.assertNotIn("e.depth=",src)


if __name__=="__main__":
    unittest.main()
