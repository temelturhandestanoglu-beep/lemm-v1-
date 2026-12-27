"""Static source checks and fabricated logs/RGBA only. No runtime invocation."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import batch as z
import build_batch as h

JOBS = [["v3","3","stripe","first"], ["spar","3","bare","second"], ["v3","1","stripe","third"]]


def sample(model="small"):
    lines = list(z.g.load(z.g.EVIDENCE/"wave40b.json")["probe1"])
    label, layers = z.g.MODELS[model]
    steps = layers+1
    lines += [f"[nr] network {label} (caller)", f"{layers} of {layers} layers have a kernel",
              f"model={model.title()} steps={steps} extent=320x320"]
    single = list(lines)
    for index,(_,power,scene,_) in enumerate(JOBS):
        lines.append(f"BLOCK_BEGIN index={index} strength={power} scene={scene} frames=8 live=0")
        rows = [f"Sade slot=3 strength={power}", "scene="+scene]
        lines += rows
        for t in range(8):
            c = 1 + int(t==0)
            for slot in ((0,1) if not t else (t%2,)):
                lines.append(f"call frame={t} slot={slot} reset={int(t==0)} history={int(t!=0)} dispatches={steps}")
            row = f"frame={t} calls={c} dispatches={c*steps} cumulative_history={t} changed=12 R=0..255"
            lines.append(row)
            rows.append(row)
        lines.append(f"BLOCK_END index={index} calls=9 history=7 live=0")
        if not index:
            single.extend(rows)
    single.append("TRAINED_SMOKE_PASS")
    lines.append("TRAINED_BATCH_PASS blocks=3")
    return "\n".join(lines)+"\n", "\n".join(single)+"\n"


class TestBatch(unittest.TestCase):
    def test_parse(self):
        for model in z.g.MODELS:
            text, _ = sample(model)
            blocks = z.validate_log(text,0,model,JOBS)
            self.assertEqual(len(blocks),3)
            for rows,raw in blocks:
                self.assertEqual(sum(r[1] for r in rows),9)
                self.assertEqual([r[3] for r in rows],list(range(8)))
                self.assertEqual(raw.count("call frame="),9)

    def test_reject_log(self):
        text, _ = sample()
        for a,b in (("live=0","live=2"), ("calls=9","calls=8"), ("reset=1","reset=0"),
                    ("slot=1 reset=1","slot=0 reset=1"), ("history=0","history=1"),
                    ("cumulative_history=7","cumulative_history=5"), ("R=0..255","R=0..0"),
                    ("calls=2","calls=1"), ("dispatches=77","dispatches=76"),
                    ("changed=12","changed=0"), ("blocks=3","blocks=1"), ("BLOCK_END","BLOCK_BEGIN"),
                    ("scene=bare","scene=stripe"), ("76 of 76","75 of 76"), ("model=Small","model=Silver"),
                    ("strength=3","strength=1"), ("BLOCK_BEGIN index=1","BLOCK_BEGIN index=2")):
            with self.subTest(key=a), self.assertRaises(ValueError):
                z.validate_log(text.replace(a,b,1),0,"small",JOBS)
        for extra in ("VUID-test","SYNC-HAZARD","Validation Warning","fallback","frame=bad",
                      "call frame=0","TRAINED_SMOKE_PASS","[nr] network CC_SMALL_FP8 (caller)"):
            with self.assertRaises(ValueError):
                z.validate_log(extra+"\n"+text,0,"small",JOBS)
        with self.assertRaises(ValueError):
            z.validate_log(text,77,"small",JOBS)

    def test_unknown_or_duplicate(self):
        self.assertEqual(len(z.jobs_checked(JOBS)),3)
        for jobs in ([],JOBS+JOBS, [["v3","1.5","stripe","a"]], [["v3","1","S0","a"]],
                     [["v3","1","bare","../a"]],[["typo","2","bare","x"]]):
            with self.assertRaises(ValueError):
                z.jobs_checked(jobs)

    def test_byte_identity(self):
        text, base = sample()
        rows = z.validate_log(text,0,"small",JOBS)[0][0]
        with tempfile.TemporaryDirectory() as name:
            p = Path(name)
            (p/"run.log").write_text(base)
            (p/"status").write_text("0\n")
            raw, out = p/"colour.rgba", p/"batch.rgba"
            block = bytes([0,3,1,255,255,0,2,255])*(320*320//2)
            raw.write_bytes(block*8)
            out.write_bytes(block*8)
            record = dict(model="small",method="v3",scene="stripe",strength=3,driver="fake",env={},
                          frames=8,size=[320,320],columns=z.COLUMNS,files={"trained":"isolated"},
                          log_sha256=z.b.sha(p/"run.log"),**z.raw_info(raw, rows))
            (p/"record.json").write_text(json.dumps(record))
            row = {**record,"expected_isolated_files":record["files"]}
            self.assertTrue(z.compare(row,p,out)["same"])
            with out.open("r+b") as f:
                f.seek(6*len(block)+1)
                f.write(bytes([7]))
            row.update(z.raw_info(out, rows))
            report = z.compare(row,p,out)
            self.assertEqual(report["changed_frames"],[6])
            self.assertFalse(report["same"])
            with self.assertRaises(ValueError):
                z.compare({**row,"method":"spar"},p,out)
            with self.assertRaises(ValueError):
                z.compare({**row,"expected_isolated_files":{}},p,out)
            with raw.open("r+b") as f:
                f.seek(3)
                f.write(bytes([0]))
            with self.assertRaises(ValueError):
                z.compare(row,p,out)

    def test_private_cache_and_hashes(self):
        # Simulated model root, tiny files and no invocation of the C++ executable.
        with tempfile.TemporaryDirectory() as name:
            lab = Path(name)
            known = z.g.load(z.g.EVIDENCE/"wave40b.json")
            wd = lab/"large"/("wave-"+known["driver_sha256"][:16])
            wd.mkdir(parents=True)
            home = lab/"batch"
            home.mkdir()
            exe = home/"trained_batch"
            exe.write_bytes(b"fake host")
            (home/"build.json").write_text((z.HERE/"build.json").read_text())
            (wd/"verified.json").write_text(json.dumps(known))
            for n in (1,2):
                (wd/f"range{n}.log").write_bytes((z.g.EVIDENCE/"range40.txt").read_bytes())
            (wd/"icd.json").write_bytes(b"test")
            known["icd_sha256"] = z.b.sha(wd/"icd.json")
            (wd/"verified.json").write_text(json.dumps(known))
            for root in (lab/"assets"/"small"/"dlssnr-amd/shaders/renodx",lab/"build/renodx/v3"):
                root.mkdir(parents=True)
                for path in z.b.PAIR:
                    (root/path).write_text(path)
            pair = ("v3", *(z.b.sha(root/path) for path in z.b.PAIR))
            def fake_environment(large,driver,out):
                (out/"icd.json").write_bytes(b"test")
                return dict(VK_INSTANCE_LAYERS="VK_LAYER_KHRONOS_validation",
                            VK_LAYER_ENABLES="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT",
                            MESA_SHADER_CACHE_DIR=str(out/"cache"))
            load = z.g.load
            def pick(path):
                return known if path.name=="wave40b.json" else load(path)
            with patch.object(z, "BINARY", z.b.sha(exe)), patch.object(z.assets, "check_tree"), \
                 patch.object(z.w,"driver",return_value={"driver_sha256":known["driver_sha256"]}), \
                 patch.object(z.w,"environment",fake_environment), patch.object(z.g,"load",pick), \
                 patch.dict(z.b.PAIRS,{"v3":pair}):
                with self.assertRaisesRegex(ValueError,"warmed private cache"):
                    z.preflight(lab,"empty","small",JOBS[:1],True)
                (wd/"cache").mkdir()
                (wd/"cache"/"cache_data").write_bytes(b"mock")
                out, env, info = z.preflight(lab,"ok","small",JOBS[:1],True)
                self.assertEqual(env["MESA_SHADER_CACHE_DIR"],str(wd/"cache"))
                self.assertEqual(info["cache"],env["MESA_SHADER_CACHE_DIR"])
                self.assertEqual(info,z.preflight(lab,"ok","small",JOBS[:1],False)[2])
                (out/"shaders"/"v3"/z.b.PAIR[0]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError,"wrong shader tree"):
                    z.preflight(lab,"ok","small",JOBS[:1],False)

    def test_derived_program(self):
        with self.assertRaises(ValueError):
            h.generate("wrong")
        pinned = z.g.load(z.HERE/"build.json")
        self.assertEqual(pinned["products"]["trained_batch"],z.BINARY)
        self.assertEqual(pinned["program"],z.b.sha(Path(h.__file__)))
        lab = z.b.DEFAULT
        src = lab / "large/build"
        if not src.is_dir():
            self.skipTest("private host not present")
        h.verify_inputs(src)
        code = h.generate((src/"trained.cpp").read_text())
        self.assertEqual(code.count("nr::Runtime rt("),1)
        self.assertLess(code.index("nr::Runtime rt("),code.index("for(size_t index="))
        self.assertLess(code.index("for(size_t index="),code.index("Frame colour{gpu}"))
        self.assertLess(code.index("Frame colour{gpu}"),code.index("Stage stage(gpu,cfg);"))
        for token in ("rt.release_feature(1)", "rt.release_feature(2)", "rt.forget_history()",
                      "f.reset=t==0", "result.history_consumed==(t!=0)", "rt.live_features()==0"):
            self.assertIn(token,code)
        for token in ("SADE_RGBA","MOCHI_BARE",'std::getenv("SADE_STRENGTH")'):
            self.assertNotIn(token,code)
        self.assertEqual(h.hashlib.sha256(code.encode()).hexdigest(),pinned["products"]["trained_batch.cpp"])
        for name,digest in pinned["products"].items():
            self.assertEqual(z.b.sha(lab/"batch"/name),digest)


if __name__=="__main__":
    unittest.main()
