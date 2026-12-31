"""Synthetic protocol tests only. None of these records is genuine Silver."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
import paired as p


class Routing(unittest.TestCase):
    def test_exam_requires_lock(self):
        with self.assertRaises(ValueError):
            p.evaluate([],Path("missing"),"exam",None)

    def test_forward(self):
        with patch.object(p,"evaluate",return_value={}) as call:
            p.cli(["compare","--model","M","--input","A","--split","exam","--lock","L"])
            call.assert_called_once_with([Path("A")],Path("M"),"exam",Path("L"))

    def test_no_measurement_from_empty(self):
        result=p.evaluate([],None,"dev",None)
        self.assertEqual((result["closer"],result["appearance"]),("ÖLÇÜLMEDİ",)*2)

from copy import deepcopy
import tempfile
import time
import numpy as np
from paired import look,r
from game import proof


def synthetic(folder):
    shape=(4,16,16)
    x=np.full(shape+(3,),40,"u1")
    x[:,:,8:]=68
    x=proof.floats(x)
    valid=np.ones(shape,"f")
    mv=np.zeros(shape+(2,),"f")
    mv[:,:,8:,0]=.5
    data=dict(x=x,valid=valid,skin=valid*0,hud=valid*0,mv=mv)
    for name,a in data.items():
        np.save(folder/(name+".npy"),a)
    checks=r.hashes(folder,r.BASE)
    settings=dict(r.FIXED,tone=0,person=0,skin=0,exposure=1,sharpness=0,protection=0,boiling=False,
                  filter503=False,frame_reuse=False,scale=1,other={})
    jitter=[[.25,-.25] for _ in range(shape[0])]
    pair=dict(scene="synthetic",frames=4,width=16,height=16,first_id=11,model_size=[16,16],
              settings=settings,warmup=2,stage="pre_sr",color="linear709-full",fg=False,
              hud_included=False,jitter_xy=jitter,mv_direction="current_to_previous_px",
              mv_scale=[1,1],x_sha256=checks["x.npy"])
    timeline=[dict(id=11+i,time_us=i*16667,jitter_xy=jitter[i],phase=phase,exposure=1)
              for i,phase in enumerate(("startup","warmup","steady","steady"))]
    meta=dict(format="LNR-R1",synthetic=True,authorized=True,provenance="synthetic test",
              mask_source="fixture",scene_family="schema_only",split="dev",pair=pair,timeline=timeline,
              recipe_sha256="a"*64,runtime_sha256="b"*64,recorder_sha256="c"*64,sha256=checks)
    r.write_once(folder/"source.json",meta)
    ref=light(x)
    data.update(r=ref,repeat=ref.copy())
    return meta,data


def light(x):
    out=x.copy()
    out[:,:8]+=.03
    return out


def emit(meta,role,request,sha):
    rows=[dict(row,info_size=376,pass_path=7 if i>=2 else 2,depth_path=0,frame_calls=1,
               optimized=1,aco=True,fallback=False,history=i>0,model_size=[16,16])
          for i,row in enumerate(meta["timeline"])]
    now=request["issued_ns"]
    return dict(session="synthetic-"+role,synthetic=True,clean_start=True,started_ns=now+1,finished_ns=now+2,
                request_sha256=r.digest(request),rgb_sha256=sha,pair=meta["pair"],rows=rows,
                effective_family=r.FIXED["family"],runtime_sha256=meta["runtime_sha256"],
                recorder_sha256=meta["recorder_sha256"])


class Private(unittest.TestCase):
    def setUp(self):
        work=HERE/"work" if HERE.is_relative_to(r.WORK) else r.WORK/"lumen"/"silver-test"
        work.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=work)
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.src=self.path/"source"
        self.src.mkdir()
        self.meta,self.data=synthetic(self.src)
        self.req=dict(r.request_data(self.meta,"r"),issued_ns=time.time_ns(),nonce="d"*64)
        self.log=emit(self.meta,"r",self.req,"e"*64)


class Protocol(Private):
    def test_profile_and_origin(self):
        r.plan(self.meta,"dev")
        r.input_data(self.src,self.meta)
        with self.assertRaises(ValueError):
            r.prepare(self.src,self.path/"staged","dev")
        for key,value in (("profile","Small"),("optimized_layers",1),("power",1),
                          ("family","CC_SILVER_AARDWOLD"),("reno_fast_sade",4)):
            bad=deepcopy(self.meta)
            bad["pair"]["settings"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.plan(bad,"dev")

    def test_session_integrity(self):
        r.session(self.meta,self.log,self.req,"e"*64)
        for key,value in (("pass_path",6),("frame_calls",0),("id",15),("jitter_xy",[.5,0]),
                          ("time_us",55),("history",False),("info_size",375),("phase","reset"),
                          ("fallback",True),("aco",False),("optimized",2),("model_size",[16,15]),
                          ("depth_path",-1),("exposure",.75)):
            bad=deepcopy(self.log)
            bad["rows"][-1][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.session(self.meta,bad,self.req,"e"*64)
        for rows in ([],self.log["rows"][::-1],self.log["rows"][:-1]):
            with self.assertRaises(ValueError):
                r.session(self.meta,dict(self.log,rows=rows),self.req,"e"*64)
        with self.assertRaises(ValueError):
            r.separate(self.log,self.log)
        with self.assertRaises(ValueError):
            r.separate(self.log,dict(self.log,session="copy",started_ns=self.log["finished_ns"]+1))
        with self.assertRaises(ValueError):
            r.session(self.meta,self.log,dict(self.req,role="repeat"),"e"*64)

    def test_missing_duplicate_and_order(self):
        with self.assertRaises(ValueError):
            r.validate(self.src,"dev")
        with self.assertRaises(ValueError):
            r.read(self.path/"absent.json")
        path=self.path/"duplicate.json"
        path.write_text('{"id":123,"id":99}')
        with self.assertRaises(ValueError):
            r.read(path)
        reordered=deepcopy(self.meta)
        reordered["timeline"].reverse()
        with self.assertRaises(ValueError):
            r.plan(reordered,"dev")

    def test_staged_identical_pixels_need_separate_logs(self):
        out=self.path/"capture"
        # Isolate the private file protocol on synthetic data only. The public
        # evaluator below still rejects this record. No real origin is asserted.
        with patch.object(r,"nonfake"):
            for role in ("r","repeat"):
                self.assertEqual(r.collect(self.src,out,"dev",0),role)
                req=r.read(out/role/"request.json")
                self.assertEqual(req["role"],role)
                file=out/role/(role+".npy")
                np.save(file,self.data[role])
                log=emit(self.meta,role,req,r.sha(file))
                r.write_once(out/role/(role+".json"),log)
            with self.assertRaisesRegex(ValueError,"sentetik"):
                r.collect(self.src,out,"dev",0)
        meta=r.read(out/"capture.json")
        self.assertNotEqual(meta["requests"]["r"]["nonce"],meta["requests"]["repeat"]["nonce"])
        self.assertEqual(meta["sha256"]["r.npy"],meta["sha256"]["repeat.npy"])
        self.assertFalse((out/"report.json").exists())
        with self.assertRaisesRegex(ValueError,"authorized"):
            r.validate(out,"dev")
        import measure2
        self.assertTrue(measure2.reference_inventory(out)["structural_check"])

    def test_lock_lifecycle(self):
        lock=self.path/"test.lock"
        with patch.object(p,"identity",return_value={"model":"synthetic"}),patch.object(r,"nonfake"):
            q=dict(self.meta,split="exam")
            (self.src/"source.json").write_bytes(r.encoded(q))
            p.freeze([self.src],"synthetic",lock,source=True)
            seal=p.check_lock([self.src],"synthetic","exam",lock,source=True)
            with self.assertRaises(ValueError):
                p.check_lock([self.src],"synthetic","exam",lock)
            with self.assertRaises(ValueError):
                p.check_lock([self.src],"synthetic","dev",lock,source=True)
            with patch.object(p,"identity",return_value={"model":"different"}),self.assertRaises(ValueError):
                p.check_lock([self.src],"synthetic","exam",lock,source=True)
            with self.assertRaises(ValueError):
                p.freeze([self.src,self.src],"synthetic",self.path/"dupe",source=True)
            (self.src/"source.json").write_bytes(r.encoded(dict(q,mask_source="changed")))
            with self.assertRaises(ValueError):
                p.check_lock([self.src],"synthetic","exam",lock,source=True)
            p.consume(lock,seal)
            with self.assertRaises(ValueError):
                p.consume(lock,seal)

    def test_unchanged_x_and_no_links(self):
        (self.src/"x.npy").write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            r.input_data(self.src,self.meta)
        with self.assertRaises(ValueError):
            r.private(r.ROOT/"outside")
        with self.assertRaises(ValueError):
            r.write_once(self.src/"source.json",{})


class Statistics(Private):
    def test_a1_matching_and_noise(self):
        self.data["mv"][:,:,:8,0]=np.float32(.05)
        y=dict(S32=lambda x:x,G32=lambda x:x,Y=light)
        for signal in look.SIGNALS:
            row=look.measure(self.data,self.meta,y,signal)
            areas=row["groups"]["Y"]
            self.assertEqual(areas["static"]["n"],256)
            self.assertEqual(areas["moving"]["n"],256)
            self.assertEqual(areas["all"]["mae"],0)
            self.assertAlmostEqual(areas["all"]["gain"],1)
            summary=look.summarize([row]*8,True) # pure arithmetic only
            self.assertEqual(summary["appearance"],look.PASS)
            self.assertEqual(summary["closer"],look.PASS)
            self.assertEqual(look.summarize([row]*8,False)["appearance"],look.UNKNOWN)
            self.assertEqual(look.summarize([row]*7,True)["closer"],look.UNKNOWN)
            row["groups"]["R2"]["static"]["mae"]=.02
            self.assertEqual(look.summarize([row]*8,True)["appearance"],look.UNKNOWN)
            row["groups"]["Y"]["moving"]["gain"]=.89
            self.assertEqual(look.summarize([row]*8,True)["appearance"],look.FAIL)

    def test_controls_and_separation(self):
        # Exactly one legacy control is beaten.
        y=dict(S32=light,G32=lambda x:x,Y=light)
        row=look.measure(self.data,self.meta,y,"fp32")
        a=look.summarize([row]*8,True)
        self.assertEqual(a["paired"]["G32"]["all"]["status"],look.PASS)
        self.assertEqual(a["paired"]["S32"]["all"]["status"],look.UNKNOWN)
        self.assertNotEqual(a["closer"],look.PASS)
        self.assertIsNone(row["defect_protection"])
        self.assertIsNone(row["groups"]["G32"]["static"]["cos"])

    def test_masks_and_artifact_proxies(self):
        self.meta["inspection"]=dict(independent=True,source="synthetic",defect_boxes=[
            [2,0,0,8,16],[3,0,0,8,16]])
        self.data["hud"][:,0]=1
        self.data["valid"][:,1]=0
        y={k:lambda x:x for k in ("S32","G32","Y")}
        row=look.measure(self.data,self.meta,y,"fp32")
        self.assertEqual(row["groups"]["Y"]["clean"]["n"],2*14*8)
        self.assertEqual(row["groups"]["Y"]["defect"]["n"],2*14*8)
        self.assertEqual(row["defect_protection"]["temporal"],0)
        self.assertGreater(row["defect_protection"]["matches"],0)
        self.assertEqual(row["defect_protection"]["gradient"],0)

    def test_export_and_old_controls(self):
        import torch
        import radiance
        import spatial
        torch.set_num_threads(1)
        torch.manual_seed(391)
        model=self.path/"test.lnr"
        model.write_bytes(radiance.encode(radiance.Dual()))
        handlers=look.inference(model)
        x=np.random.default_rng(391).random((1,7,261,3),dtype="f")
        for key,loc in (("S32","models/s32.g2"),("G32","s32/models/g32.g2")):
            net=spatial.decode((r.ROOT/loc).read_bytes())
            np.testing.assert_allclose(handlers[key](x),spatial.predict(net,x),atol=1e-6,rtol=0)
        np.testing.assert_array_equal(handlers["Y"](x),radiance.infer(radiance.load(model),x))
        with self.assertRaises(ValueError):
            look.inference(r.ROOT/"models/s32.g2")

if __name__=="__main__":
    unittest.main()
