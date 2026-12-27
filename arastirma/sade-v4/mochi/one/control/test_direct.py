"""Pure CPU controls. Never call the graph, legacy host or Vulkan."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

if __package__:
    from . import direct as d
else:
    import direct as d


def synthetic(model="small", scene="stripe", output=None):
    label, layers = d.MODELS[model]
    steps = layers+1
    lines = [
        "llvmpipe (LLVM 20.1.2, 1024 bits)",
        "CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings",
        "subgroup=32..32 compute32=1 explicitLayout=1/1/1 FP16=1 storage8/16=1/1 BDA=1",
        "measured subgroup=32 subgroups=1 shuffle-mask=ffffffff",
        f"[nr] network {label} (caller)",
        f"{layers} of {layers} layers have a kernel",
        f"model={model.title()} steps={steps} extent=320x320",
        "[nr] RenoDX stage: 320x320 (network 320x320), SDR (legacy codec), frame format 37",
        f"DIRECT mode=0 passes=1 sade=0 reuse=0 strength=1 scene={scene} frames=8 live=0",
    ]
    for t in range(8):
        if output:
            rgba, _ = d.planes(scene,t)
            rgba[0,0,1] += 1
            output.write(rgba.tobytes())
        lines.extend([f"call frame={t} slot=0 reset={int(t==0)} history={int(t>0)} dispatches={steps}",
                      f"frame={t} calls=1 dispatches={steps} cumulative_history={t} changed=1 "
                      f"R=32..{240 if scene=='stripe' else 63}"])
    return "\n".join(lines+["DIRECT_PASS calls=8 resets=1 history=7 live=0"])+"\n"


class TestDirect(unittest.TestCase):
    def test_controls(self):
        for model in d.MODELS:
            for scene in d.SCENES:
                rows = d.validate_log(synthetic(model,scene),0,model,scene)
                self.assertEqual([r[1] for r in rows],[1]*8)
                self.assertEqual([r[3] for r in rows],list(range(8)))
                self.assertEqual(sum(r[2] for r in rows),616 if model=="small" else 1224)

    def test_reject_different_methods(self):
        text = synthetic()
        for old,new in (("slot=0","slot=1"), ("history=1","history=0"), ("calls=1","calls=2"),
                        ("reset=0","reset=1"), ("reset=1","reset=0"), ("history=7 live=0","history=7 live=1"),
                        ("strength=1","strength=2"), ("passes=1","passes=2"), ("dispatches=77","dispatches=153"),
                        ("sade=0","sade=3"), ("mode=0","mode=1"), ("frame=5 calls","frame=6 calls"),
                        ("frame=7 calls","frame=7 c"), ("SDR","HDR"), ("ffffffff","00000000")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                d.validate_log(text.replace(old,new,1),0,"small","stripe")
        for msg in ("Validation Warning","VUID-","fallback","Interleaved","Sade slot=3","frame=0",
                    "call extra","[nr] network OTHER","Fast 2","SYNC-HAZARD"):
            with self.subTest(msg=msg), self.assertRaises(ValueError):
                d.validate_log(msg+"\n"+text,0,"small","stripe")
        for args in ((1,"small","stripe"),(77,"small","stripe"),(0,"silver","stripe"),(0,"small","bare")):
            with self.assertRaises(ValueError):
                d.validate_log(text,*args)

    def test_input(self):
        for t in range(8):
            x = 32+8*t
            rgba,mv = d.planes("stripe",t)
            bare,zero = d.planes("bare",t)
            self.assertTrue(np.all(bare[:,:,3] == 255))
            self.assertEqual(bare[18,42].tolist(),[42,50,56,255])
            self.assertEqual(rgba[21,x].tolist(),[240,190,100,255])
            for i,j in ((20,x),(299,x-1),(300,x),(21,x+24)):
                np.testing.assert_array_equal(rgba[i,j],bare[i,j])
            self.assertEqual(int(np.count_nonzero((rgba!=bare).any(axis=2))),24*279)
            self.assertEqual(int(np.count_nonzero(mv)),24*279 if t else 0)
            self.assertEqual(mv[21,x].tobytes(),b"\x00\xc8\x00\x00" if t else bytes(4))
            self.assertFalse(zero.any())

    def test_raw(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)/"out"
            with raw.open("xb") as output:
                text = synthetic(output=output)
            rows = d.validate_log(text,0,"small","stripe")
            result = d.frame_info(raw,rows,"stripe")
            self.assertEqual(len(set(result["frame_sha256"])),8)
            self.assertEqual(hashlib.sha256(raw.read_bytes()).hexdigest(),result["rgba_sha256"])
            with self.assertRaises(ValueError):
                d.frame_info(raw,rows,"bare")
            with raw.open("r+b") as f:
                f.seek(1)
                f.write(bytes([32]))
            with self.assertRaisesRegex(ValueError,"disagree"):
                d.frame_info(raw,rows,"stripe")
            with raw.open("r+b") as f:
                f.seek(3)
                f.write(bytes([0]))
            with self.assertRaisesRegex(ValueError,"alpha"):
                d.frame_info(raw,rows,"stripe")
            with raw.open("ab") as f:
                f.write(bytes(1))
            with self.assertRaisesRegex(ValueError,"length"):
                d.frame_info(raw,rows,"stripe")

    def test_verify_is_read_only_and_checks_record(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            raw = out/"colour.rgba"
            info = {"model":"small","scene":"stripe","argv":[str(raw)]}
            with raw.open("xb") as output:
                text = synthetic(output=output)
            (out/"run.log").write_text(text)
            (out/"status").write_text("0\n")
            d.w.save(out/"launch.json",info)
            rows = d.validate_log(text,0,"small","stripe")
            expected = dict(**info,size=[320,320],columns=d.COLUMNS,measurements=rows,
                            log_sha256=d.sha(out/"run.log"),launch_sha256=d.sha(out/"launch.json"),
                            status_sha256=d.sha(out/"status"),**d.frame_info(raw,rows,"stripe"))
            with patch.object(d,"preflight",return_value=(out,{},info)), patch.object(d.subprocess,"run") as call:
                with self.assertRaises(ValueError):
                    d.run("small","stripe","a")
                self.assertFalse((out/"record.json").exists())
                d.w.save(out/"record.json",expected)
                with patch("builtins.print"):
                    self.assertEqual(d.run("small","stripe","a"),expected)
                (out/"record.json").write_text(json.dumps({**expected,"rgba_sha256":"wrong"}))
                with self.assertRaises(ValueError):
                    d.run("small","stripe","a")
                call.assert_not_called()

    def test_repeat_and_path(self):
        info = dict.fromkeys("model scene method strength frames driver env files build launcher "
                             "private_assets_sha256 measurements rgba_sha256 reconstructed_rgba_mv_sha256 "
                             "frame_sha256".split(),0)
        a,c = dict(info,argv=["A"]),dict(info,argv=["C"])
        d.compare(a,c)
        for key in info:
            with self.assertRaises(ValueError):
                d.compare(a,{**c,key:1})
        with self.assertRaises(ValueError):
            d.compare(a,a)
        for trial in ("",".","../x","A","x/"):
            with self.assertRaises(ValueError):
                d.destination("small","stripe",trial)

    def test_source_and_identity(self):
        src = d.b
        with self.assertRaises(ValueError):
            src.generate("unverified host")
        self.assertEqual(d.sha(src.HERE/"build.json"),d.BUILD)
        if src.OUT.exists():
            info = src.checked()
            self.assertEqual(info["products"]["direct"],
                             "27a19625dc5df7bb57f4edaf466846ce8cd8c0989e34caba4f5c5d9b1824e741")
            text = (src.OUT/"direct.cpp").read_text()
            self.assertEqual(text.count("stage.record("),1)
            self.assertEqual(text.count("rt.record_engine("),1)
            for forbidden in ("SADE_STRENGTH","MOCHI_BARE","s.fast_sade=3","s.passes_mode=true","TRAINED_SMOKE_PASS"):
                self.assertNotIn(forbidden,text)


if __name__=="__main__":
    unittest.main()
