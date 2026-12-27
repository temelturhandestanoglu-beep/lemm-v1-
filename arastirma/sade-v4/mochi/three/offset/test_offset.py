"""Run the standalone input loop only. No Vulkan tests."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import offset as o
import offset_inputs as gen

JOBS = [["v3","3","stripe","orig"],["spar","3","stripe","candidate"],
        ["v3","3","bare","oldbare"],["spar","3","bare","newbare"]]


def log(model):
    lines=list(o.g.load(o.g.EVIDENCE/"wave40b.json")["probe1"])
    label,layers=o.g.MODELS[model]
    steps=layers+1
    lines.extend([f"[nr] network {label} (caller)",f"{layers} of {layers} layers have a kernel",
                  f"model={model.title()} steps={steps} extent=320x320"])
    for index,(_,power,scene,_) in enumerate(JOBS):
        lines.extend([f"BLOCK_BEGIN index={index} strength={power} scene={scene} frames=9 live=0",
                      f"Sade slot=3 strength={power}","scene="+scene])
        for t in range(9):
            lines.append(f"source frame={t} original={max(0,t-1)} reset={int(t==0)}")
            for slot in ((0,1) if t==0 else (t%2,)):
                lines.append(f"call frame={t} slot={slot} reset={int(t==0)} history={int(t!=0)} dispatches={steps}")
            n=2 if t==0 else 1
            lines.append(f"frame={t} calls={n} dispatches={n*steps} cumulative_history={t} changed=252 R=0..255")
        lines.append(f"BLOCK_END index={index} calls=10 history=8 live=0")
    lines.append("TRAINED_OFFSET_PASS blocks=4")
    return "\n".join(lines)+"\n"


class OffsetTests(unittest.TestCase):
    def test_clock_and_movement(self):
        self.assertEqual(o.CLOCK,(0,0,1,2,3,4,5,6,7))
        for t,k in enumerate(o.CLOCK):
            event,mv=gen.planes("stripe",k)
            bare,empty=gen.planes("bare",k)
            self.assertEqual(len(event),320*320*4)
            self.assertEqual(empty,bytes(len(event)))
            self.assertEqual(event.count(bytes([240,190,100,255])),24*279)
            self.assertEqual(mv.count(bytes([0,200,0,0])),(24*279 if k else 0))
            if t>=2:
                left=32+8*(k-1)
                sel=slice(4*(26*320+left),4*(26*320+left+8))
                self.assertNotEqual(previous[sel],bare[sel])
                self.assertEqual(event[sel],bare[sel])
                self.assertEqual(mv[sel],empty[sel])
                self.assertNotEqual(t%2,k%2)
            previous=event

    def test_cpu_checker(self):
        lab=o.b.DEFAULT
        if not (lab/"offset41").is_dir():
            self.skipTest("requires offset build")
        o.host.proof.verify_inputs(lab/"large/build")
        src=o.host.proof.generate((lab/"large/build/trained.cpp").read_text())
        real,standalone=o.host.generate(src)
        self.assertNotIn("vulkan",standalone.lower())
        self.assertNotIn("nr::Runtime",standalone)
        self.assertEqual(real,(lab/"offset41/trained_offset.cpp").read_text())
        self.assertEqual(standalone,(lab/"offset41/check_inputs.cpp").read_text())
        for key,pin in o.BUILD["products"].items():
            self.assertEqual(o.b.sha(lab/"offset41"/key),pin)
        self.assertEqual(o.reference(lab),o.g.load(o.D/"inputs.json"))
        with self.assertRaises(ValueError):o.host.generate(src+" ")

    def test_bad_input(self):
        data=bytearray(b"".join(gen.planes("stripe",1)))
        for i in (40,gen.FRAME+40,gen.FRAME+4*(22*320+41)+1):
            data[i]^=1
            with self.assertRaises(ValueError):gen.consume(io.BytesIO(data),"stripe",[1])
            data[i]^=1
        with self.assertRaises(ValueError):gen.consume(io.BytesIO(data),"stripe",[0])
        with self.assertRaises(ValueError):gen.consume(io.BytesIO(data),"bare",[1])

    def test_raw_trace_and_shape(self):
        ref=o.g.load(o.D/"inputs.json")
        with tempfile.TemporaryDirectory() as temp:
            trace=Path(temp)/"trace"
            with trace.open("wb") as stream:
                for k in o.CLOCK:
                    for plane in gen.planes("stripe",k):
                        stream.write(plane)
            pin=o.validate(trace,"stripe",ref)
            self.assertEqual(pin,o.b.sha(trace))
            with self.assertRaises(ValueError):o.validate(trace,"bare",ref)
            with trace.open("ab") as stream:
                stream.write(b"!")
            with self.assertRaises(ValueError):o.validate(trace,"stripe",ref)
            rows=o.validate_log(log("small"),0,"small",JOBS)[0][0]
            raw=Path(temp)/"rgba"
            frame=bytes([0,0,0,255,255,2,3,255])*(320*320//2)
            raw.write_bytes(9*frame)
            self.assertEqual(len(o.proof.raw_info(raw,rows)["frame_sha256"]),9)
            with raw.open("r+b") as stream:
                stream.seek(8*gen.FRAME+3)
                stream.write(bytes([1]))
            with self.assertRaises(ValueError):o.proof.raw_info(raw,rows)

    def test_private_preflight(self):
        # No launching. Check against tiny synthetic asset and driver files.
        with tempfile.TemporaryDirectory() as temp:
            lab=Path(temp)
            known=o.g.load(o.g.EVIDENCE/"wave40b.json")
            wd=lab/"large"/("wave-"+known["driver_sha256"][:16])
            wd.mkdir(parents=True)
            home=lab/"offset41"
            home.mkdir()
            exe=home/"trained_offset"
            exe.write_bytes(b"mock-host")
            digest=o.b.sha(exe)
            (wd/"icd.json").write_bytes(b"fake")
            known["icd_sha256"]=o.b.sha(wd/"icd.json")
            for n in (1,2):
                (wd/f"range{n}.log").write_bytes((o.g.EVIDENCE/"range40.txt").read_bytes())
            (wd/"cache").mkdir()
            (wd/"cache/entry").write_bytes(b"mock")
            for root in (lab/"assets/small/dlssnr-amd/shaders/renodx",lab/"build/renodx/v3",lab/"build/renodx/spar"):
                root.mkdir(parents=True)
                for key in o.b.PAIR:
                    (root/key).write_text(key)
            pair=tuple(o.b.sha(root/key) for key in o.b.PAIR)
            load=o.g.load
            mock_build={**o.BUILD,"products":{"trained_offset":digest}}
            def pick(path):
                if path in (o.g.EVIDENCE/"wave40b.json",wd/"verified.json"):return known
                if path==home/"build.json":return mock_build
                return load(path)
            def env(large,driver,out):
                (out/"icd.json").write_bytes(b"fake")
                return dict(VK_INSTANCE_LAYERS="VK_LAYER_KHRONOS_validation",
                            VK_LAYER_ENABLES="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT")
            with patch.object(o,"BINARY",digest),patch.object(o,"BUILD",mock_build), \
                 patch.object(o.assets,"check_tree"),patch.object(o.w,"driver",return_value={}), \
                 patch.object(o,"reference",return_value=load(o.D/"inputs.json")), \
                 patch.object(o.g,"load",pick),patch.object(o.w,"environment",env), \
                 patch.dict(o.b.PAIRS,{k:(k,*pair) for k in ("v3","spar")}):
                out,settings,info=o.preflight(lab,"trial","small",JOBS,True)
                self.assertEqual(settings["MESA_SHADER_CACHE_DIR"],str(wd/"cache"))
                self.assertEqual(len(info["argv"]),3+4*len(JOBS))
                self.assertEqual(o.preflight(lab,"trial","small",JOBS,False)[2],info)
                (out/"shaders/spar"/o.b.PAIR[0]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError,"wrong shader tree"):
                    o.preflight(lab,"trial","small",JOBS,False)

    def test_strict_pairs(self):
        o.jobs_checked(JOBS)
        for jobs in (JOBS[:3],JOBS+JOBS,[*JOBS[:3],["spar","2","bare","newbare"]]):
            with self.assertRaises(ValueError):o.jobs_checked(jobs)

    def test_commands(self):
        for model in ("small","silver"):
            text=log(model)
            rows=o.validate_log(text,0,model,JOBS)
            for measures,_ in rows:
                self.assertEqual(sum(r[1] for r in measures),10)
                self.assertEqual([r[3] for r in measures],list(range(9)))
        for a,b in (("original=0 reset=0","original=1 reset=0"),("original=1 reset=0","original=1 reset=1"),
                    ("slot=0 reset=0","slot=1 reset=0"),("history=0","history=1"),
                    ("history=8 live=0","history=7 live=0"),("live=0","live=2"),("frame=8 calls","frame=7 calls"),
                    ("scene=bare","scene=stripe"),("calls=10","calls=9"),("frames=9","frames=8"),
                    ("dispatches=153","dispatches=77"),("TRAINED_OFFSET_PASS","TRAINED_BATCH_PASS")):
            with self.assertRaises(ValueError):o.validate_log(text.replace(a,b,1),0,"silver",JOBS)
        for error in ("VUID-","SYNC-HAZARD","validation warning","fallback"):
            with self.assertRaises(ValueError):o.validate_log(error+"\n"+text,0,"silver",JOBS)
        with self.assertRaises(ValueError):o.validate_log(text,77,"silver",JOBS)


if __name__=="__main__":
    unittest.main()
