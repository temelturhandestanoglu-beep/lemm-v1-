"""Synthetic acceptance plumbing only. No GPU, game, Windows or performance claim."""
import csv
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("analysis103", ROOT / "tools/analyze-stability103.py")
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class Acceptance(unittest.TestCase):
    def capture(self, types=("Application", "Intel XeFG"), display=("8.1", "7.9"), pid=42):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        with (root / "presentmon.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow("ProcessID SwapChainAddress CPUStartQPC FrameType DisplayedTime VidPnSourceId LayerIndex PresentId PresentMode".split())
            for n, (kind, duration) in enumerate(zip(types, display)):
                writer.writerow([pid, "0xab", 1001+n, kind, duration, 0, 2, n+5, "Composed: Flip"])
        def record(name):
            data = (root/name).read_bytes()
            return dict(file=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        meta = dict(schema=103, capture_completed=True, os="Windows", presentmon_exit_code=0,
                    timed_out=False, process_id=42, process_start_utc="2026-01-01T00:00:00Z",
                    qpc_frequency=1000, qpc_start=1000, qpc_end=2000, duration_seconds=1,
                    csv=record("presentmon.csv"), logs=[], log_errors=[], diagnostics=[])
        (root/"capture.json").write_text(json.dumps(meta))
        (root/"capture.sha256").write_text(record("capture.json")["sha256"])
        return root

    def test_displayed_is_not_requested(self):
        result = analysis.analyze(self.capture(), 2)
        chain = result["swapchains"][0]
        self.assertEqual(chain["csv_displayed"], {"real": 1, "generated": 1, "repeated": 0})
        self.assertIsNone(chain["generated_requested"])
        self.assertIsNone(chain["generated_completed"])
        self.assertEqual(result["decision"], "INCONCLUSIVE")

    def test_unknown_na_wrong_pid_and_seal(self):
        for kinds, times in [(("Unknown", "Intel XeFG"), ("8", "8")),
                             (("Application", "Intel XeFG"), ("NA", "NA"))]:
            result = analysis.analyze(self.capture(kinds, times), 2)
            self.assertIsNone(result["swapchains"][0]["displayed_verified"])
        with self.assertRaises(ValueError):
            analysis.analyze(self.capture(pid=18), 2)
        root = self.capture()
        with (root/"presentmon.csv").open("a") as out:
            out.write("\n")
        with self.assertRaises(ValueError):
            analysis.analyze(root, 2)

    def test_strict_denominator(self):
        rows = [(None, 1)] * 99 + [("producer-pending", 0), ("scene-cut", 0), ("user-bypass", 0)]
        result = analysis.one_frame(rows)
        self.assertEqual((result["all_rendered"],result["eligible"],result["unexpected_single"]), (102,100,1))
        self.assertFalse(result["below_one_percent"])
        for reason in ("deadline", "missing-resource", "low-confidence", "provider-error"):
            self.assertFalse(analysis.one_frame([(reason, 0)])["below_one_percent"])
        self.assertIsNone(analysis.one_frame([("scene-cut", 0)])["below_one_percent"])


    def add_events(self,root,mutate=lambda events:None):
        meta=json.loads((root/"capture.json").read_text())
        meta["process_continuous"]=True
        base=dict(schema=1,pid=42,swapchain="0xab",qpcStart=1001)
        key=[5,2,0,321,29]
        events=[
            ("FRAME",dict(base,qpcEnd=1003,sessionGeneration=5,swapchainGeneration=2,viewportId=0,renderFrameId=321,
                          presentId=29,generatedRequested=3,generatedCompleted=2,groupClosed=True,fallbackReason=None)),
            ("DISPLAY",dict(base,cpuStartQpc=1001,vidPnSourceId=0,layerIndex=2,osPresentId=5,kind="real",displayed=True,renderKey=key)),
            ("DISPLAY",dict(base,cpuStartQpc=1002,vidPnSourceId=0,layerIndex=2,osPresentId=6,kind="generated",displayed=True,renderKey=key)),
            ("SCOPE",dict(base,source="raw-etw",processStartUtc=meta["process_start_utc"],lostEvents=0,lostBuffers=0,
                          rawOutputs=2,groupClosure="explicit",renderedGroups=1))]
        mutate(events)
        log=root/"internal.log"
        log.write_text("".join("LEMMYLEVNI_"+kind+"103 "+json.dumps(event)+"\n" for kind,event in events))
        meta["logs"]=[dict(file=log.name,bytes=log.stat().st_size,sha256=hashlib.sha256(log.read_bytes()).hexdigest())]
        manifest=root/"capture.json"
        manifest.write_text(json.dumps(meta))
        (root/"capture.sha256").write_text(hashlib.sha256(manifest.read_bytes()).hexdigest())

    def test_actual_identity_and_complete_groups(self):
        root=self.capture()
        self.add_events(root)
        chain=analysis.analyze(root,2)["swapchains"][0]
        self.assertEqual((chain["generated_requested"],chain["generated_completed"],chain["displayed_verified"]["generated"]),(3,2,1))
        self.assertTrue(chain["unexpected_one_frame"]["below_one_percent"])

    def stage(self,span=1,**change):
        row=dict(schema=1,pid=42,threadId=7,spanId=span,metric="providerDestroyMs",site="XeFG.Destroy",
                 owner="0x55",phase="running",qpcStart=1005,qpcEnd=None,durationMs=None,
                 resultDomain="XeFG",nativeResult=None,success=None)
        row.update(change)
        return ("STAGE",row)

    def test_stage_scope_does_not_invent_frame_or_result(self):
        root=self.capture()
        self.add_events(root,lambda events:events.extend([
            self.stage(),self.stage(phase="returned",qpcEnd=1015,durationMs=10,nativeResult=9,success=False),
            self.stage(2,qpcStart=1020),self.stage(3,qpcStart=1030),
            self.stage(3,qpcStart=1030,phase="exception",qpcEnd=1032,durationMs=2),
            self.stage(4,qpcStart=1040,phase="returned",qpcEnd=1041,durationMs=1,nativeResult=0,success=True),
            self.stage(5,pid=43),self.stage(6,qpcStart=999)]))
        result=analysis.analyze(root,2)
        stage=result["stage_timings"][0]
        self.assertEqual((stage["spans"],stage["open_at_capture_end"],stage["missing_begin"],stage["returned_failures"]),(4,1,1,1))
        self.assertEqual(stage["phases"],{"returned":2,"running":1,"exception":1})
        self.assertEqual((stage["duration_ms"]["samples"],stage["duration_ms"]["max"]),(3,10))
        self.assertIsNone(result["swapchains"][0]["durations_ms"]["providerDestroyMs"])

    def test_stage_rejects_fabricated_completion_and_conflicting_span(self):
        for changes in ([self.stage(nativeResult=0,success=True)],
                        [self.stage(),self.stage(phase="returned",qpcEnd=1004,durationMs=0,nativeResult=0,success=True)],
                        [self.stage(),self.stage(phase="exception",qpcEnd=1006,durationMs=1,nativeResult=0,success=True)],
                        [self.stage(),self.stage(site="different",phase="returned",qpcEnd=1010,durationMs=5,nativeResult=0,success=True)]):
            root=self.capture();self.add_events(root,lambda events:events.extend(changes))
            with self.assertRaises(ValueError):analysis.analyze(root,2)

    def test_explicit_first_use_is_separate_from_unknown_capture_start(self):
        root=self.capture()
        self.add_events(root,lambda events:events.extend([
            self.stage(firstUse=True),self.stage(firstUse=True,phase="returned",qpcEnd=1015,durationMs=10,nativeResult=0,success=True),
            self.stage(2,qpcStart=1020,firstUse=False),
            self.stage(2,qpcStart=1020,firstUse=False,phase="returned",qpcEnd=1021,durationMs=1,nativeResult=0,success=True),
            self.stage(3,qpcStart=1030),self.stage(3,qpcStart=1030,phase="exception",qpcEnd=1032,durationMs=2)]))
        stage=analysis.analyze(root,2)["stage_timings"][0]
        self.assertEqual(stage["first_use_duration_ms"]["max"],10)
        self.assertEqual(stage["subsequent_use_duration_ms"]["max"],1)
        self.assertEqual(stage["use_unknown_spans"],1)
        for changes in ([self.stage(firstUse="true")],
                        [self.stage(firstUse=True),self.stage(firstUse=False,phase="returned",qpcEnd=1015,
                                                            durationMs=10,nativeResult=0,success=True)]):
            root=self.capture();self.add_events(root,lambda events:events.extend(changes))
            with self.assertRaises(ValueError):analysis.analyze(root,2)

    def test_copy_high_water_and_churn_keep_their_observed_scope(self):
        root=self.capture();self.assertIsNone(analysis.analyze(root,2)["copy_memory"])
        memory=dict(scope="process-owned-copies",bytes=300,activeBytes=100,retiredBytes=200,
                    peakBytes=500,peakRetiredBytes=250,resourcesObserved=8,replacementsPublished=6,refusals=2)
        self.add_events(root,lambda events:events[0][1].update(copyMemory=memory))
        result=analysis.analyze(root,2)["copy_memory"]
        self.assertEqual((result["samples"],result["max_observed_bytes"],result["lifetime_peak_bytes"]),(1,300,500))
        self.assertEqual(result["counters"]["replacementsPublished"],dict(min=6,max=6))
        self.assertIn("excludes vendor caches",result["scope"])
        for change in (dict(peakBytes=299),dict(bytes=0),dict(replacementsPublished=9),dict(scope="total-vram")):
            root=self.capture();bad=dict(memory,**change)
            self.add_events(root,lambda events:events[0][1].update(copyMemory=bad))
            with self.assertRaises(ValueError):analysis.analyze(root,2)

    def test_unobserved_runtime_identity_remains_unknown(self):
        root=self.capture()
        self.add_events(root,lambda e:e[0][1].update(exact=False,renderFrameId=0,
            generatedCompleted=None,groupClosed=False))
        chain=analysis.analyze(root,2)["swapchains"][0]
        self.assertEqual(chain["lifecycle_observed_counts"]["exact"],0)
        self.assertIsNone(chain["generated_completed"])
        self.assertIsNone(chain["unexpected_one_frame"])

    def test_no_inferred_join_from_equal_ids_or_close_qpc(self):
        for change,metric in [
            (lambda x:x[2][1].update(renderKey=[5,2,0,322,29]),"unexpected_one_frame"),
            (lambda x:x[2][1].update(cpuStartQpc=1003),"displayed_verified"),
            (lambda x:x[3][1].update(lostEvents=1),"displayed_verified"),
            (lambda x:x[3][1].update(processStartUtc="another-process"),"displayed_verified"),
            (lambda x:x[1][1].update(kind="unknown"),"displayed_verified"),
            (lambda x:x[1][1].update(displayed=False),"displayed_verified"),
            (lambda x:x[0][1].update(groupClosed=False),"unexpected_one_frame"),
            (lambda x:x[3][1].update(rawOutputs=3),"displayed_verified")]:
            with self.subTest(metric=metric):
                root=self.capture();self.add_events(root,change)
                self.assertIsNone(analysis.analyze(root,2)["swapchains"][0][metric])

    def test_unmeasured_matrix_never_go(self):
        spec=importlib.util.spec_from_file_location("matrix103",ROOT/"tools/stability103/run-matrix.py")
        runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
        rows=[dict(row,status="NOT_RUN",parts=[]) for row in analysis.matrix_plan()]
        result=runner.judge(Path("."),rows)
        self.assertEqual(result["decision"],"NO_GO")
        self.assertEqual(set(result["gates"].values()),{"UNMEASURED"})
        self.assertEqual(len(result["gates"]),14)

    def test_lifecycle_requires_fifty_observed_cycles(self):
        spec=importlib.util.spec_from_file_location("matrix104_cycles",ROOT/"tools/stability103/run-matrix.py")
        runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
        actions=["resize","format-only-resize","alt-tab","fullscreen"]
        self.assertIsNone(runner.lifecycle_cycles(dict(completedActions=actions)))
        for count in (0,1,49):
            self.assertFalse(runner.lifecycle_cycles(dict(completedActions=actions,
                completedActionCounts=dict.fromkeys(actions,count))))
        self.assertTrue(runner.lifecycle_cycles(dict(completedActions=actions,
            completedActionCounts=dict.fromkeys(actions,50))))
        with self.assertRaises(ValueError):runner.lifecycle_cycles(dict(completedActions=actions,
            completedActionCounts=dict.fromkeys(actions,True)))
        self.assertEqual(runner.CURRENT_VERSION,"1.04")

    def test_matrix(self):
        plan = analysis.matrix_plan()
        self.assertEqual(len(plan), 102)
        for version in ("1.0", "1.03", "1.04"):
            rows = [x for x in plan if x["version"] == version]
            self.assertEqual({x["case"] for x in rows}, {"G%02d"%i for i in range(1,14)})
            self.assertEqual(sum(x["case"]=="G13" and x["seconds"]>=3600 for x in rows), 6)
        self.assertEqual({x["mode"] for x in plan},{"benchmark","stability"})

if __name__ == "__main__":
    unittest.main()
