"""Contract tests with hand-authored synthetic observations; no native evidence."""
import copy
import json
from pathlib import Path, PureWindowsPath
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent
SOURCE = "6746634143d6690866a6d5a352a854d1686fe65a"
CI_HEAD = "c" * 40
BINARY = "a" * 64
UNIT = "b" * 64
KIND = "synthetic-oracle-self-test"
ORIGIN = PureWindowsPath(r"D:\a\_temp\w1\build\good")
GOOD_CASE = r'''{"type":"case","case":"blocked_host_queue","variant":"good",
"source":"6746634143d6690866a6d5a352a854d1686fe65a","failure":"",
"warp":true,"debugLayer":true,"unfilteredCallback":true,"adapterVendor":5140,"adapterDevice":140,
"q1":1024,"q2":2048,"runtimeKnownQueues":1,"trackedQueues":2,"trackedQ2":true,
"gateInitial":0,"completionInitial":0,"gateDecision":0,"completionBefore":0,"completionDecision":0,
"gateFinal":1,"completionFinal":2,"producerExecuted":true,"consumerExecuted":true,"enqueueAccepted":false,
"enqueueCalls":1,"retireCalls":1,"consumerThrew":false,"idleUntracked":false,
"mutexAccessibleAtExportBoundary":true,"elapsedMs":2001,"earlyDelete":false,"readbackHex":"1122334455667788",
"cleanupScope":"fixture_guard_after_native_completion",
"first":{"state":6,"reason":3,"hostQueues":0,"retainedQueues":2,"liveSession":false,
"retainedSession":true,"retainedModule":true,"quarantined":true,"cacheCleared":true,
"releases":0,"deletes":0,"exports":1},
"final":{"state":6,"reason":3,"hostQueues":0,"retainedQueues":2,"liveSession":false,
"retainedSession":true,"retainedModule":true,"quarantined":true,"cacheCleared":true,
"releases":0,"deletes":0,"exports":1}}'''
GOOD_SUMMARY = r'''{"type":"summary","case":"blocked_host_queue","variant":"good",
"source":"6746634143d6690866a6d5a352a854d1686fe65a","passed":true,"failure":"",
"afterCleanup":true,"seriousStored":0,"discarded":0,"callbackSerious":0,"deviceRemovedReason":0}'''

try:
    import check_results
except ModuleNotFoundError as exc:
    if exc.name != "check_results":
        raise
    check_results = None


def synthetic(case="blocked_host_queue", variant="good"):
    observation = json.loads(GOOD_CASE)
    summary = json.loads(GOOD_SUMMARY)
    observation.update(case=case, variant=variant)
    summary.update(case=case, variant=variant)
    released = {
        "state": 4, "reason": 0, "hostQueues": 0, "retainedQueues": 0,
        "liveSession": False, "retainedSession": False, "retainedModule": False,
        "quarantined": False, "cacheCleared": True, "releases": 1, "deletes": 1, "exports": 1,
    }
    if case == "completed_host_queue":
        observation.update(gateDecision=1, completionBefore=2, completionDecision=2,
                           mutexAccessibleAtExportBoundary=False, elapsedMs=0, first=released, final=released)
    elif case == "producer_escape_throw":
        throwing = dict(observation["first"], reason=6, exports=0)
        observation.update(consumerExecuted=False, consumerThrew=True, idleUntracked=True,
                           mutexAccessibleAtExportBoundary=False, elapsedMs=0, readbackHex="11223344a5a5a5a5",
                           first=throwing, final=throwing)
    elif case == "builder_busy_retry":
        busy = {
            "state": 3, "reason": 2, "hostQueues": 2, "retainedQueues": 0, "liveSession": True,
            "retainedSession": False, "retainedModule": False, "quarantined": False,
            "cacheCleared": False, "releases": 0, "deletes": 0, "exports": 1,
        }
        observation.update(mutexAccessibleAtExportBoundary=False, elapsedMs=0, first=busy,
                           final=dict(released, exports=2))
    origin = ORIGIN.parent / variant
    receipt = {
        "kind": KIND, "ciHead": CI_HEAD, "source": SOURCE, "variant": variant, "case": case,
        "command": [str(origin / "native.exe"), "--case", case], "cwd": str(origin),
        "exitCode": 0, "timedOut": False, "elapsedMs": 2400, "limitMs": 45000,
        "binarySha256": BINARY, "nativeSha256": UNIT, "scope": {
            "windowsNative": True, "warp": True, "physicalGpu": False, "actualGame": False,
            "privateHost": False, "realVulkan": False, "neuralInference": False,
        },
    }
    if variant != "good":
        observation.update(earlyDelete=True, first=released, final=released, elapsedMs=2,
                           failure="pending_q2_deleted")
        if variant == "omit-host-queue":
            observation.update(trackedQueues=1, trackedQ2=False)
        summary.update(passed=False, failure="pending_q2_deleted")
        receipt.update(exitCode=17)
    return observation, summary, receipt


def jsonl(*rows):
    return ("\n".join(json.dumps(row) for row in rows) + "\n").encode()


class OracleTests(unittest.TestCase):
    def verify(self, case, variant, stdout, receipt, stderr=b"", kind=KIND):
        self.assertIsNotNone(check_results, "independent case oracle is missing")
        check_results.verify_case(
            stdout, stderr, receipt, case=case, variant=variant, kind=kind,
            ci_head=CI_HEAD, origin=ORIGIN.parent / variant, binary_hash=BINARY, unit_hash=UNIT,
        )

    def test_accepts_four_good_and_two_specific_negatives(self):
        pairs = (
            ("blocked_host_queue", "good"), ("completed_host_queue", "good"),
            ("producer_escape_throw", "good"), ("builder_busy_retry", "good"),
            ("blocked_host_queue", "omit-host-queue"), ("blocked_host_queue", "skip-secondary-proof"),
        )
        for case, variant in pairs:
            with self.subTest(case=case, variant=variant):
                observation, summary, receipt = synthetic(case, variant)
                self.verify(case, variant, jsonl(observation, summary), receipt)

    def test_rejects_incomplete_and_duplicate_rows_or_keys(self):
        observation, summary, receipt = synthetic()
        valid = jsonl(observation, summary)
        fixtures = (
            ("missing summary", jsonl(observation), "two JSON"),
            ("extra summary", jsonl(observation, summary, summary), "two JSON"),
            ("duplicate case", jsonl(observation, observation), "summary"),
            ("truncation", valid[:-2], "newline"),
            ("duplicate key", valid.replace(b'"warp": true', b'"warp": false, "warp": true'), "duplicate JSON"),
        )
        for label, stdout, error in fixtures:
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, error):
                self.verify("blocked_host_queue", "good", stdout, receipt)

    def test_rejects_false_native_facts_and_wrong_behavior(self):
        for key, value in (
            ("source", "0" * 40), ("variant", "skip-secondary-proof"), ("case", "completed_host_queue"),
            ("warp", False), ("warp", 1), ("debugLayer", False), ("unfilteredCallback", False),
            ("q2", 1024), ("trackedQueues", 1), ("gateDecision", 1), ("completionFinal", 0),
            ("mutexAccessibleAtExportBoundary", False), ("elapsedMs", 1999), ("readbackHex", "11223344"),
        ):
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                observation, summary, receipt = synthetic()
                observation[key] = value
                self.verify("blocked_host_queue", "good", jsonl(observation, summary), receipt)
        for key, value in (("state", 4), ("reason", 0), ("deletes", 1), ("retainedModule", False)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                observation, summary, receipt = synthetic()
                observation["first"][key] = value
                self.verify("blocked_host_queue", "good", jsonl(observation, summary), receipt)

    def test_throw_requires_all_eight_readback_bytes_and_untouched_consumer_region(self):
        case = "producer_escape_throw"
        for damaged in ("11223344", "1122334455667788", "11223344a5a5a500", "00223344a5a5a5a5"):
            with self.subTest(readbackHex=damaged), self.assertRaisesRegex(ValueError, "readbackHex"):
                observation, summary, receipt = synthetic(case)
                observation["readbackHex"] = damaged
                self.verify(case, "good", jsonl(observation, summary), receipt)

    def test_blocked_mutants_require_the_same_export_boundary_observation(self):
        for variant in ("omit-host-queue", "skip-secondary-proof"):
            with self.subTest(variant=variant), self.assertRaisesRegex(ValueError, "mutexAccessibleAtExportBoundary"):
                observation, summary, receipt = synthetic(variant=variant)
                observation["mutexAccessibleAtExportBoundary"] = False
                self.verify("blocked_host_queue", variant, jsonl(observation, summary), receipt)

    def test_rejects_missing_cleanup_and_debug_audit(self):
        for key, value in (("afterCleanup", False), ("seriousStored", 1), ("discarded", 1),
                           ("callbackSerious", 1), ("deviceRemovedReason", -1)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                observation, summary, receipt = synthetic()
                summary[key] = value
                self.verify("blocked_host_queue", "good", jsonl(observation, summary), receipt)
        observation, summary, receipt = synthetic()
        with self.assertRaisesRegex(ValueError, "stderr"):
            self.verify("blocked_host_queue", "good", jsonl(observation, summary), receipt, b"D3D12 serious\n")

    def test_negative_requires_pending_delete_and_actual_exit_17(self):
        for key, value in (("failure", "setup_failed"), ("earlyDelete", False), ("completionDecision", 2)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                observation, summary, receipt = synthetic(variant="omit-host-queue")
                observation[key] = value
                self.verify("blocked_host_queue", "omit-host-queue", jsonl(observation, summary), receipt)
        for key, value in (("exitCode", 0), ("exitCode", 2), ("timedOut", True), ("elapsedMs", 45001)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                observation, summary, receipt = synthetic(variant="skip-secondary-proof")
                receipt[key] = value
                self.verify("blocked_host_queue", "skip-secondary-proof", jsonl(observation, summary), receipt)

    def test_rejects_wrong_receipt_identity_and_synthetic_in_native_mode(self):
        observation, summary, receipt = synthetic()
        report = jsonl(observation, summary)
        for key, value in (("ciHead", SOURCE), ("binarySha256", "f" * 64), ("nativeSha256", "f" * 64),
                           ("limitMs", 30000), ("command", ["cmd.exe"])):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                self.verify("blocked_host_queue", "good", report, dict(receipt, **{key: value}))
        wrong_scope = copy.deepcopy(receipt)
        wrong_scope["scope"]["actualGame"] = True
        with self.assertRaisesRegex(ValueError, "actualGame"):
            self.verify("blocked_host_queue", "good", report, wrong_scope)
        with self.assertRaisesRegex(ValueError, "kind"):
            self.verify("blocked_host_queue", "good", report, receipt, kind="windows-native")


class EvidenceTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", str(ROOT / "evidence.py"), *map(str, args)],
                              capture_output=True, check=False)

    def archive(self, root):
        original = root / "input"
        (original / "nested").mkdir(parents=True)
        (original / "nested" / "compile.stderr").write_bytes(random.Random(520).randbytes(12000) + b"\r\n")
        (original / "pending.failure").write_bytes(b"pending_q2_deleted\n")
        (original / "empty").write_bytes(b"")
        emitted = self.cli("emit", original)
        self.assertEqual(emitted.returncode, 0, emitted.stderr.decode())
        self.assertEqual(emitted.stdout, self.cli("emit", original).stdout)
        return emitted.stdout

    def test_restores_exact_original_bytes_from_timestamped_job_log(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = self.archive(root)
            log = root / "job.log"
            prefix = b"2026-11-21T01:23:45.1234567Z "
            log.write_bytes(b"unrelated log\r\n" + b"".join(prefix + line + b"\r\n"
                            for line in archive.splitlines()) + b"another unrelated line\r\n")
            restored = self.cli("restore", log, root / "restored")
            self.assertEqual(restored.returncode, 0, restored.stderr.decode())
            for name in ("empty", "nested/compile.stderr", "pending.failure"):
                self.assertEqual((root / "input" / name).read_bytes(), (root / "restored" / name).read_bytes())

    def test_rejects_corruption_duplicates_missing_end_and_path_escape_without_writes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            lines = self.archive(root).splitlines()
            file_index = next(i for i, line in enumerate(lines) if line.startswith(b"W1_EVIDENCE_FILE "))
            chunk_index = next(i for i, line in enumerate(lines) if line.startswith(b"W1_EVIDENCE_CHUNK ") and len(line) > 3000)
            chunk = lines[chunk_index]
            payload = chunk.rsplit(b" ", 1)[-1]
            corrupt = chunk[:-len(payload)] + (b"A" if payload[:1] != b"A" else b"B") + payload[1:]
            cases = {
                "corrupt": (lines[:chunk_index] + [corrupt] + lines[chunk_index + 1:], b"compressed SHA-256"),
                "duplicate chunk": (lines[:chunk_index] + [chunk] + lines[chunk_index:], b"chunk order"),
                "missing chunk": (lines[:chunk_index] + lines[chunk_index + 1:], b"chunk order"),
                "duplicate set": (lines + lines, b"after archive end"),
                "missing end": (lines[:-1], b"incomplete archive"),
                "unsafe path": ([line.replace(b" empty ", b" ../escaped ") for line in lines], b"unsafe path"),
                "duplicate file": (lines[:file_index] + [lines[file_index]] + lines[file_index:], b"chunk order"),
                "Windows path alias": ([line.replace(b" empty ", b" NUL.txt ") for line in lines], b"unsafe path"),
            }
            for label, (modified, expected) in cases.items():
                with self.subTest(label=label):
                    log = root / "job.log"
                    out = root / "restore"
                    log.write_bytes(b"\n".join(modified) + b"\n")
                    restored = self.cli("restore", log, out)
                    self.assertNotEqual(restored.returncode, 0)
                    self.assertIn(expected, restored.stderr)
                    self.assertFalse(out.exists())
                    self.assertFalse((root / "escaped").exists())


if __name__ == "__main__":
    print("Provenance: synthetic-oracle-self-test (no native execution)", flush=True)
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
