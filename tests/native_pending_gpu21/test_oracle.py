"""Synthetic verifier tests. These fixtures are never native evidence."""
import copy
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


def fixture():
    rows = [{"event": "begin", "schema": 1, "windows": True, "warp": True,
             "privateHost": False, "actualGame": False, "physicalGpu": False,
             "debugLayer": True, "softwareAdapter": True,
             "resetSizeMode": "fail-fast-unreached", "eventMode": "real-win32-controlled-wake",
             "leaseMode": "real-com-observed-reset", "revision": "a" * 40,
             "sourceSha256": "b" * 64, "manifestSha256": "c" * 64}]

    def submission(case, context, queue, fence, post=0, gate=0):
        rows.append(dict(event="submission", case=case, context=context, queue=queue,
                         mainFence=fence, postFence=post, gate=gate, copies=4 if case == "post" else 1,
                         target=1, completed=0, gateValue=0))

    def state(case, step, method, result, *, complete=False, released=False,
              stopped=False, post_released=False, timed=False, wake=False, other=False):
        post = case == "post"
        context = {"main": 1, "independent": 2, "post": 3}[case]
        row = dict(event="state", case=case, step=step, context=context, method=method,
                   result=result, mainTarget=1, mainCompleted=1 if post or complete else 0,
                   postTarget=1 if post else 0, postCompleted=1 if post and complete else 0,
                   gateValue=1 if complete and case != "independent" else 0,
                   held=not released, heldReleases=int(released), postHeld=0 if not post or post_released else 4,
                   postReleases=4 if post_released else 0, stopped=stopped, timedOut=stopped,
                   resetSizeCalls=0, waitMs=20 if timed or wake else 0,
                   created=int(timed or wake), waited=int(timed or wake), closed=int(timed or wake),
                   waitResult=0 if wake else 258 if timed else -1,
                   injected=wake, elapsedUs=20000 if timed else 20)
        if other:
            row.update(otherContext=1, otherMainTarget=1, otherMainCompleted=0,
                       otherHeld=True, otherHeldReleases=0)
        rows.append(row)

    def readback(case):
        base = {"main": 0x13570000, "independent": 0x24680000, "post": 0x35790000}[case]
        words = [base + i for i in range(64)] if case != "post" else [base + block * 0x100 + i for block in range(4) for i in range(16)]
        rows.append(dict(event="readback", case=case, words=words))

    submission("main", 1, 101, 201, gate=301)
    state("main", "ready", "setup", None)
    state("main", "wait0", "WaitForFrame", False)
    state("main", "release0", "ReleaseBackBuffer", None, stopped=True)
    state("main", "resume_pending", "Resume", False, stopped=True)
    state("main", "timeout", "WaitForFrame", False, stopped=True, timed=True)
    state("main", "spurious", "WaitForFrame", False, stopped=True, wake=True)
    submission("independent", 2, 102, 202)
    state("independent", "release_done", "ReleaseBackBuffer", None, complete=True, released=True, other=True)
    readback("independent")
    rows.append(dict(event="gate_open", case="main", before=0, after=1, completedBefore=0, target=1))
    state("main", "resume_done", "Resume", True, complete=True, released=True)
    state("main", "wait_done", "WaitForFrame", True, complete=True, released=True)
    state("main", "resume_again", "Resume", True, complete=True, released=True)
    readback("main")
    submission("post", 3, 103, 203, post=204, gate=303)
    state("post", "ready", "setup", None)
    state("post", "wait_post0", "WaitForPost", False)
    state("post", "wait_frame0", "WaitForFrame", False)
    state("post", "release0", "ReleaseBackBuffer", None, stopped=True)
    state("post", "resume_pending", "Resume", False, stopped=True)
    state("post", "timeout", "WaitForFrame", False, stopped=True, timed=True)
    state("post", "spurious", "WaitForPost", False, stopped=True, wake=True)
    rows.append(dict(event="gate_open", case="post", before=0, after=1, completedBefore=0, target=1))
    state("post", "wait_post_done", "WaitForPost", True, complete=True, stopped=True, post_released=True)
    state("post", "resume_done", "Resume", True, complete=True, released=True, post_released=True)
    state("post", "wait_done", "WaitForFrame", True, complete=True, released=True, post_released=True)
    state("post", "resume_again", "Resume", True, complete=True, released=True, post_released=True)
    readback("post")
    rows.append(dict(event="diagnostics", seriousStored=0, discarded=0, callbackSerious=0,
                     filterVerified=True, afterContextsDestroyed=True, deviceRemovedReason=0))
    rows.append(dict(event="end", completedCases=3))
    timestamp = 0
    for seq, row in enumerate(rows):
        timestamp += max(1000, row.get("elapsedUs", 0) + 50)
        row.update(seq=seq, qpcUs=timestamp)
    return rows


def load_verifier():
    path = HERE / "verify.py"
    if not path.exists():
        raise AssertionError("semantic verifier is not implemented")
    spec = importlib.util.spec_from_file_location("pending_gpu_verifier", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class OracleTests(unittest.TestCase):
    def test_accepts_hand_constructed_complete_trace(self):
        result = load_verifier().verify_rows(fixture())
        self.assertEqual(result["cases"], ["main", "independent", "post"])

    def test_receipt_is_bound_to_source_and_trace_duration(self):
        check = getattr(load_verifier(), "verify_receipt", None)
        self.assertTrue(callable(check), "source-bound process receipt validator is not implemented")
        receipt = dict(exit=0, timeout=False, realWindows=True, warp=True,
                       privateHost=False, actualGame=False, physicalGpu=False,
                       elapsedMs=100, limitMs=60000, sourceManifestSha256="c" * 64)
        check(receipt, "c" * 64, 50000)
        for update, duration in [({"sourceManifestSha256": "d" * 64}, 50000),
                                 ({"exit": 1}, 50000), ({"timeout": True}, 50000),
                                 ({"elapsedMs": 10}, 50000), ({"limitMs": 90}, 50000)]:
            with self.subTest(update=update):
                with self.assertRaises(ValueError):
                    check({**receipt, **update}, "c" * 64, duration)

    def test_rejects_semantic_corruptions(self):
        verify = load_verifier().verify_rows

        def change(case, step, **updates):
            def mutate(rows):
                row = next(x for x in rows if x.get("case") == case and x.get("step") == step)
                row.update(updates)
            return mutate

        mutations = {
            "no-real-pending-main": change("main", "ready", mainCompleted=1),
            "premature-release": change("main", "release0", held=False, heldReleases=1),
            "resume-before-fence": change("main", "resume_pending", result=True),
            "completed-post-while-gate-closed": change("post", "ready", postCompleted=1),
            "main-is-not-post-completion": change("post", "wait_frame0", result=True),
            "post-resources-released-early": change("post", "release0", postHeld=0, postReleases=4),
            "zero-ms-spurious-blind-spot": change("main", "spurious", waitMs=0, waited=0),
            "fake-wake-without-real-event": change("main", "spurious", created=0, closed=0),
            "unobserved-timeout": change("post", "timeout", waitResult=-1),
            "independent-case-drained-a": change("independent", "release_done", otherMainCompleted=1),
            "independent-case-released-a": change("independent", "release_done", otherHeld=False),
            "double-lease-release": change("main", "resume_again", heldReleases=2),
            "no-real-completion": change("main", "resume_done", mainCompleted=0),
            "reset-size-stub-entered": change("main", "resume_done", resetSizeCalls=1),
            "diagnostic-loss": lambda r: r[-2].update(discarded=1),
            "diagnostic-error": lambda r: r[-2].update(callbackSerious=1),
            "missing-post-lifetime": lambda r: r.pop(19),
            "reordered-observation": lambda r: r.__setitem__(slice(3, 5), list(reversed(r[3:5]))),
            "wrong-gpu-readback": lambda r: next(x for x in r if x.get("event") == "readback")["words"].__setitem__(0, 0),
            "no-gpu-readback": lambda r: r.pop(next(i for i, x in enumerate(r) if x["event"] == "readback")),
            "same-independent-queue": lambda r: next(x for x in r if x.get("event") == "submission" and x["case"] == "independent").update(queue=101),
            "claim-private-model": lambda r: r[0].update(privateHost=True),
            "bool-used-as-fence-number": change("main", "ready", mainCompleted=False),
            "method-duration-exceeds-timeline": change("main", "timeout", elapsedUs=1000000),
        }
        for name, mutation in mutations.items():
            with self.subTest(name=name):
                rows = copy.deepcopy(fixture())
                mutation(rows)
                with self.assertRaises(ValueError):
                    verify(rows)


if __name__ == "__main__":
    unittest.main()
