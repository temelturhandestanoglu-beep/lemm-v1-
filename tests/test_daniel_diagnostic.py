#!/usr/bin/env python3
"""Portable tests of the real PowerShell diagnostic controller.

PE byte fixtures and child-process protocol fixtures are not Daniel runtime,
Windows, GPU, or game tests.  No vendor DLL is loaded by this suite.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile


REPO = Path(__file__).resolve().parents[1]
MODULE = REPO / "tools/daniel-host-diagnostic/DanielDiagnostic.psm1"
ARTIFACT_ROOT = Path(os.environ.get("DANIEL_DIAGNOSTIC_TEST_ROOT", REPO.parent / "daniel-controller-tests"))
PWSH = os.environ.get("DANIEL_DIAGNOSTIC_PWSH") or shutil.which("pwsh") or str(REPO.parent / "tools/pwsh-7.4.6/pwsh")
HOST_SHA = "5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b"
PROBE_SOURCE = Path(os.environ.get("DANIEL_PROBE_SOURCE", REPO / "tools/daniel-host-diagnostic/probe.cpp"))
FORMATTER_LOG = Path(os.environ.get("DANIEL_PROBE_FORMATTER_LOG", REPO / "docs/superpowers/evidence/2026-11-16-neuralhub-host-pre3/v2-json-test.stdout.log"))


def pe_fixture(machine=0x8664, dll=True, magic=0x20B):
    """A minimal, non-executable PE-shaped file for the identity gate only."""
    data = bytearray(512)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", data, 0x84, machine)
    struct.pack_into("<H", data, 0x94, 0xF0)
    struct.pack_into("<H", data, 0x96, 0x2022 if dll else 0x22)
    struct.pack_into("<H", data, 0x98, magic)
    return bytes(data)


def scope_event(**changes):
    value = dict(event="scope", version=2, private_host_calls=False,
                 game_injection=False, writes_game_or_global_settings=False,
                 explicit_FreeLibrary=False, application_id=0x0F71CA1E,
                 application_id_is_assigned=False, pointer_roundtrip_scope="null_only",
                 feature_create_called=False, feature_evaluate_called=False,
                 present_called=False, gpu_feature_work_exercised=False)
    value.update(changes)
    return value


def final_event(**changes):
    value = dict(event="final", outcome="cpu_abi_pass", exit_code=0,
                 init_success=True, device_created=True, roundtrip_executed=True,
                 feature_create_called=False, feature_evaluate_called=False,
                 present_called=False, gpu_feature_work_exercised=False,
                 pointer_roundtrip_scope="null_only")
    value.update(changes)
    return value


def adapter_event(**changes):
    value = dict(event="adapter", phase="selected", index=1, vendor_id=4098,
                 device_id=1234, dedicated_video_memory=17179869184, luid_high=-1,
                 luid_low=22, description="AMD portable-test fixture", pre_host_load=True,
                 selection_rule="highest_dedicated_video_memory_amd_hardware")
    value.update(changes)
    return value


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Path(PWSH).is_file():
            raise RuntimeError("PowerShell missing; set DANIEL_DIAGNOSTIC_PWSH. This suite was not executed.")
        ARTIFACT_ROOT.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(prefix="controller-", dir=ARTIFACT_ROOT))
        cls.serial = 0

    def call_ps(self, body, payload=None, timeout=25):
        type(self).serial += 1
        call = self.root / f"call-{self.serial:03d}"
        call.mkdir()
        source = call / "invoke.ps1"
        source.write_text("$ErrorActionPreference = 'Stop'\n"
                          "Import-Module -Name $env:DANIEL_DIAGNOSTIC_MODULE -Force\n"
                          "$record = Get-Content -LiteralPath $env:DANIEL_DIAGNOSTIC_INPUT -Raw -Encoding UTF8 | ConvertFrom-Json\n"
                          + body + "\n", encoding="utf-8-sig")
        inp = call / "input.json"
        inp.write_text(json.dumps(payload or {}, ensure_ascii=False), encoding="utf-8")
        env = dict(os.environ, DANIEL_DIAGNOSTIC_MODULE=str(MODULE), DANIEL_DIAGNOSTIC_INPUT=str(inp))
        result = subprocess.run([PWSH, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(source)],
                                capture_output=True, text=True, env=env, timeout=timeout)
        (call / "stdout.txt").write_text(result.stdout, encoding="utf-8")
        (call / "stderr.txt").write_text(result.stderr, encoding="utf-8")
        self.assertEqual(result.returncode, 0, f"Controller invocation failed: {result.stderr}")
        return json.loads(result.stdout.strip())

    def assessment(self, events, exit_code=0, timed_out=False, start_error="", os_supported=True, raw_suffix="", with_adapter=True):
        folder = Path(tempfile.mkdtemp(prefix="protocol-", dir=self.root))
        events = list(events)
        if with_adapter and events and events[0].get("event") == "scope":
            events.insert(1, adapter_event())
        output = "host informational text outside the protocol\n" + "".join(
            "LEMMYLEVNI_PROBE " + json.dumps(event, ensure_ascii=False) + "\n" for event in events) + raw_suffix
        (folder / "stdout.txt").write_text(output, encoding="utf-8")
        (folder / "stderr.txt").write_text("", encoding="utf-8")
        return self.call_ps("Get-DanielProbeAssessment -StdoutPath $record.stdout -StderrPath $record.stderr "
                            "-ExitCode $record.exit_code -TimedOut $record.timed_out -StartError $record.start_error "
                            "-OsSupported $record.os_supported | ConvertTo-Json -Depth 16 -Compress",
                            dict(stdout=str(folder / "stdout.txt"), stderr=str(folder / "stderr.txt"),
                                 exit_code=exit_code, timed_out=timed_out, start_error=start_error,
                                 os_supported=os_supported))

    def test_cpu_protocol_acceptance_never_claims_fg_or_game_success(self):
        # Catches promotion of init/capability acceptance to GPU/game success.
        got = self.assessment([scope_event(), final_event()])
        self.assertTrue(got["accepted"])
        self.assertEqual(got["status"], "initialization_accepted")
        self.assertEqual(got["measurements"]["present"], "not_tested")
        self.assertEqual(got["measurements"]["game"], "not_tested")
        self.assertEqual(got["measurements"]["mfg_working"], "unknown")
        self.assertEqual(got["measurements"]["hook_isolation"], "unknown")
        self.assertEqual(got["measurements"]["actual_configuration"], "unknown")

    def test_exit_zero_without_final_is_rejected(self):
        # Catches treating an empty or crashed producer's exit zero as success.
        got = self.assessment([scope_event()])
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "protocol_error")

    def test_duplicate_final_is_rejected(self):
        got = self.assessment([scope_event(), final_event(), final_event()])
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "protocol_error")

    def test_inconsistent_success_flags_are_rejected(self):
        # Catches truthy strings and absent/false required evidence.
        for patch in (dict(init_success=False), dict(device_created=False),
                      dict(roundtrip_executed=False), dict(init_success="true"),
                      dict(feature_evaluate_called=True), dict(gpu_feature_work_exercised=True)):
            with self.subTest(patch=patch):
                got = self.assessment([scope_event(), final_event(**patch)])
                self.assertFalse(got["accepted"])
                self.assertEqual(got["status"], "protocol_error")

    def test_private_or_injected_scope_is_rejected(self):
        for patch in (dict(private_host_calls=True), dict(game_injection=True), dict(version=1)):
            with self.subTest(patch=patch):
                self.assertFalse(self.assessment([scope_event(**patch), final_event()])["accepted"])

    def test_scope_cannot_claim_work_that_final_denies(self):
        for name in ("feature_create_called", "feature_evaluate_called", "present_called", "gpu_feature_work_exercised"):
            with self.subTest(name=name):
                got = self.assessment([scope_event(**{name: True}), final_event()])
                self.assertFalse(got["accepted"])
                self.assertEqual(got["status"], "protocol_error")

    def test_real_producer_event_set_and_scope_match_controller_contract(self):
        # Cross-component compatibility test.  The source and formatter log are
        # the real producer's files, but these are serialization/CPU fixtures,
        # not a Windows run and not a claim that Daniel initialized successfully.
        source = PROBE_SOURCE.read_text(encoding="utf-8-sig")
        emitted_names = set(re.findall(r'\\"event\\":\\"([a-z_]+)\\"', source))
        actual = [json.loads(line[len("LEMMYLEVNI_PROBE "):])
                  for line in FORMATTER_LOG.read_text(encoding="utf-8-sig").splitlines()
                  if line.startswith("LEMMYLEVNI_PROBE ")]
        actual_scope = next(event for event in actual if event["event"] == "scope")
        actual_final = next(event for event in actual if event["event"] == "final")
        application_id = int(re.search(r'applicationId\s*=\s*(0x[0-9a-fA-F]+)ull', source).group(1), 16)
        self.assertEqual(application_id, actual_scope["application_id"])
        for key, value in scope_event().items():
            self.assertEqual(actual_scope[key], value, key)
        # Include the new pre-virtual flush records and every event name the
        # producer can emit.  The exception case intentionally cannot pass.
        diagnostic_events = [
            dict(event="module", phase="modules_before_load", path="fixture.dll", base="0", size=1, is_probe_host=False),
            dict(event="export", name="NVSDK_NGX_D3D12_Init", present=True, address="1"),
            adapter_event(),
            dict(event="result", operation="Init", result_hex="0x00000001", success=True),
            dict(event="capability_read", key="FrameGeneration.Available", face="C", requested_type="unsigned_int",
                 status="not_reported", result_hex="0xbad00005", value=0),
            dict(event="capability_read", key="FrameGeneration.Available", face="virtual", requested_type="unsigned_int",
                 status="not_reported", result_hex="0xbad00005", value=0),
            dict(event="capability", key="FrameGeneration.Available", c_status="not_reported",
                 virtual_status="not_reported", surfaces_match=True, before_first_present=True),
            dict(event="callback_read", key="DLSSG.GetCurrentSettingsCallback", face="C", status="not_reported",
                 result_hex="0xbad00005", address="0", nonnull=False, invoked=False),
            dict(event="callback_read", key="DLSSG.GetCurrentSettingsCallback", face="virtual", status="not_reported",
                 result_hex="0xbad00005", address="0", nonnull=False, invoked=False),
            dict(event="callback", key="DLSSG.GetCurrentSettingsCallback", c_status="not_reported",
                 virtual_status="not_reported", surfaces_match=True, invoked=False),
            dict(event="roundtrip", type="UI", c_set_virtual_get_pass=True, virtual_set_c_get_pass=True),
            dict(event="configuration", standalone_ini_present=True, standalone_ini_consumed_verified=False,
                 fg_only_isolation_verified=False, global_settings_isolation_verified=False),
        ]
        # Use actual serialized scope/stage/final records in the exception path.
        exception = dict(event="exception", stage="fixture", exception_code="0xc0000005", cleanup_completed=False)
        event_names = {event["event"] for event in actual + diagnostic_events + [exception]}
        self.assertEqual(emitted_names, event_names)
        got = self.assessment(actual[:-1] + [exception, actual_final], exit_code=actual_final["exit_code"], with_adapter=False)
        self.assertEqual(got["status"], "probe_exception")
        self.assertFalse(got["accepted"])
        # A synthetic pass exercises all nonexception event types.  The actual
        # host is not called; the purpose is rejecting producer/parser drift.
        passed = self.assessment([actual_scope] + diagnostic_events + [final_event()], with_adapter=False)
        self.assertTrue(passed["accepted"], passed["errors"])
        self.assertEqual(passed["measurements"]["mfg_working"], "unknown")

    def test_mismatched_capability_faces_cannot_be_overwritten_by_final_pass(self):
        for name in ("capability", "callback"):
            for value in (False, "false", None):
                with self.subTest(event=name, value=value):
                    event = dict(event=name, surfaces_match=value, invoked=False)
                    got = self.assessment([scope_event(), event, final_event()])
                    self.assertFalse(got["accepted"])
                    self.assertEqual(got["status"], "protocol_error")

    def test_callbacks_must_remain_uninvoked(self):
        for name in ("callback", "callback_read"):
            with self.subTest(name=name):
                got = self.assessment([scope_event(), dict(event=name, invoked=True, surfaces_match=True), final_event()])
                self.assertFalse(got["accepted"])

    def test_malformed_protocol_line_is_not_ignored(self):
        got = self.assessment([scope_event(), final_event()], raw_suffix="LEMMYLEVNI_PROBE {not-json}\n")
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "protocol_error")

    def test_crash_after_success_line_overrides_success(self):
        got = self.assessment([scope_event(), final_event()], exit_code=-1073741819)
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "process_crash")

    def test_timeout_overrides_any_output(self):
        got = self.assessment([scope_event(), final_event()], timed_out=True)
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "timeout")

    def test_failed_init_is_separate_from_protocol_or_environment_failure(self):
        got = self.assessment([scope_event(), final_event(outcome="failed", exit_code=20,
                                                        init_success=False, roundtrip_executed=False)], exit_code=20)
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "probe_failed")
        self.assertEqual(got["failure_stage"], "ngx_init")
        unsupported = self.assessment([], os_supported=False)
        self.assertEqual(unsupported["status"], "unsupported_os")

    def test_final_exit_code_must_match_process(self):
        got = self.assessment([scope_event(), final_event(exit_code=20)], exit_code=0)
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "protocol_error")

    def test_failed_result_cannot_be_overwritten_by_a_passing_final(self):
        got = self.assessment([scope_event(), dict(event="result", operation="NGX_Init", result_hex="0xbad", success=False), final_event()])
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "protocol_error")

    def test_dependent_work_after_failed_init_is_rejected(self):
        got = self.assessment([scope_event(), final_event(outcome="failed", exit_code=20,
                                                        init_success=False, roundtrip_executed=True)], exit_code=20)
        self.assertFalse(got["accepted"])
        self.assertEqual(got["status"], "protocol_error")

    def test_selected_gpu_is_not_confused_with_other_listed_adapters(self):
        listing = dict(event="adapter", description="Other listed GPU", vendor_id=4318)
        selected = adapter_event(description="Selected AMD fixture", dedicated_video_memory=8589934592)
        got = self.assessment([scope_event(), listing, selected, final_event()], with_adapter=False)
        self.assertTrue(got["accepted"])
        self.assertEqual((got.get("selected_adapter") or {}).get("description"), "Selected AMD fixture")
        self.assertEqual((got.get("selected_adapter") or {}).get("dedicated_video_memory"), 8589934592)
        self.assertEqual(got["measurements"].get("resource_pointer_roundtrip"), "null_only")

    def test_unexpected_application_id_is_not_silently_accepted(self):
        got = self.assessment([scope_event(application_id=0), final_event()])
        self.assertFalse(got["accepted"])

    def test_success_without_unspoofed_amd_selection_is_rejected(self):
        for events in ([scope_event(), final_event()],
                       [scope_event(), adapter_event(pre_host_load=False), final_event()],
                       [scope_event(), adapter_event(vendor_id=4318), final_event()]):
            with self.subTest(events=events):
                self.assertFalse(self.assessment(events, with_adapter=False)["accepted"])

    def test_pointer_roundtrip_scope_must_not_be_overstated(self):
        got = self.assessment([scope_event(), final_event(pointer_roundtrip_scope="real_resources")])
        self.assertFalse(got["accepted"])

    def test_stub_and_version_names_are_rejected_before_general_hash_admission(self):
        folder = Path(tempfile.mkdtemp(prefix="hostnames-", dir=self.root))
        paths = []
        for name in ("version.dll", "neuralhub_stub.dll"):
            path = folder / name
            path.write_bytes(pe_fixture())
            paths.append(str(path))
        got = self.call_ps("@($record.paths | ForEach-Object { Test-DanielHostInput -Path $_ }) "
                           "| ConvertTo-Json -Depth 12 -Compress", dict(paths=paths))
        self.assertEqual([entry["reason"] for entry in got], ["host_filename_disallowed", "host_filename_disallowed"])

    def test_pe_hash_gate_rejects_wrong_machine_kind_and_changed_bytes(self):
        # Catches bypassing either identity check even when the other succeeds.
        folder = Path(tempfile.mkdtemp(prefix="pe-", dir=self.root))
        cases = []
        for name, data, kind, expected in (
                ("valid.dll", pe_fixture(), "Dll", True),
                ("x86.dll", pe_fixture(machine=0x14C), "Dll", False),
                ("program.dll", pe_fixture(dll=False), "Dll", False),
                ("pe32.dll", pe_fixture(magic=0x10B), "Dll", False),
                ("truncated.dll", b"MZ", "Dll", False)):
            path = folder / name
            path.write_bytes(data)
            cases.append(dict(path=str(path), sha=hashlib.sha256(data).hexdigest(), kind=kind, want=expected))
        changed = folder / "changed.dll"
        changed.write_bytes(pe_fixture() + b"changed")
        cases.append(dict(path=str(changed), sha=hashlib.sha256(pe_fixture()).hexdigest(), kind="Dll", want=False))
        got = self.call_ps("@($record.cases | ForEach-Object { Test-DanielArtifact -Path $_.path "
                           "-ExpectedSha256 $_.sha -ImageKind $_.kind }) | ConvertTo-Json -Depth 12 -Compress",
                           dict(cases=cases))
        self.assertEqual([entry["valid"] for entry in got], [True, False, False, False, False, False])

    def test_windows_arguments_preserve_metacharacters_and_trailing_backslash(self):
        # Hand-derived CRT quoting; no shell expansion is wanted.
        cases = [
            ("", '""'),
            ("C:\\Çağrı & %TEMP%\\Ali'nin dosyası\\host.dll", '"C:\\Çağrı & %TEMP%\\Ali\'nin dosyası\\host.dll"'),
            ("C:\\folder with space\\", '"C:\\folder with space\\\\"'),
            ('a"b', '"a\\"b"'),
        ]
        got = self.call_ps("@($record.values | ForEach-Object { ConvertTo-DanielWindowsArgument -Value $_ }) "
                           "| ConvertTo-Json -Compress", dict(values=[value for value, _ in cases]))
        self.assertEqual(got, [want for _, want in cases])

    def test_metadata_is_required_and_cannot_redirect_to_another_executable(self):
        folder = Path(tempfile.mkdtemp(prefix="metadata-", dir=self.root))
        base = dict(schema_version=1, probe_filename="DanielHostProbe.exe", probe_sha256="a" * 64,
                    host_sha256=HOST_SHA, protocol="LEMMYLEVNI_PROBE_JSONL_V1")
        paths = [folder / "missing.json"]
        for index, patch in enumerate(({}, dict(probe_filename="..\\elsewhere.exe"),
                                       dict(probe_filename="other.exe"), dict(host_sha256="b" * 64),
                                       dict(probe_sha256=""))):
            path = folder / f"meta-{index}.json"
            path.write_text(json.dumps(dict(base, **patch)), encoding="utf-8")
            paths.append(path)
        got = self.call_ps("@($record.paths | ForEach-Object { try { $null = Read-DanielBuildMetadata "
                           "-Path $_; $true } catch { $false } }) | ConvertTo-Json -Compress",
                           dict(paths=list(map(str, paths))))
        self.assertEqual(got, [False, True, False, False, False, False])

    def test_report_zip_contains_only_explicit_safe_reports(self):
        # Catches accidental recursive archiving of DLLs, models, INIs or dumps.
        folder = Path(tempfile.mkdtemp(prefix="zip-", dir=self.root))
        allowed = ["SONUC.txt", "sonuc.json", "stdout.txt", "stderr.txt", "input-sha.json", "sistem.json"]
        for name in allowed + ["neuralhub_host.dll", "neuralhub.ini", "weights.bin", "crash.dmp", "secret.txt"]:
            (folder / name).write_text(name, encoding="utf-8")
        (folder / "nested").mkdir()
        (folder / "nested/sonuc.json").write_text("private", encoding="utf-8")
        target = folder.parent / (folder.name + ".zip")
        self.call_ps("$path = Export-DanielReportZip -RunDirectory $record.folder -Destination $record.target; "
                     "@{ path = $path } | ConvertTo-Json -Compress", dict(folder=str(folder), target=str(target)))
        with zipfile.ZipFile(target) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(allowed))

    def invoke_fixture_process(self, body, timeout=5, output_limit=8388608, expected_host_hash=None):
        """Run our real launcher with Python as the executable and a script as argv[0]."""
        folder = Path(tempfile.mkdtemp(prefix="iş & %DEĞİŞKEN% Ali'nin ", dir=self.root))
        fixture = folder / "fixture program.py"
        fixture.write_text(body, encoding="utf-8")
        logs = folder / "host logs & %NONE% O'Brien"
        logs.mkdir()
        payload = dict(probe=sys.executable, host=str(fixture), logs=str(logs), run=str(folder),
                       stdout=str(folder / "stdout.txt"), stderr=str(folder / "stderr.txt"),
                       probe_hash=hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
                       host_hash=expected_host_hash or hashlib.sha256(fixture.read_bytes()).hexdigest(),
                       timeout=timeout, limit=output_limit)
        got = self.call_ps("Invoke-DanielProbeProcess -ProbePath $record.probe -HostPath $record.host "
                           "-LogDirectory $record.logs -RunDirectory $record.run -StdoutPath $record.stdout "
                           "-StderrPath $record.stderr -ExpectedProbeSha256 $record.probe_hash "
                           "-ExpectedHostSha256 $record.host_hash -TimeoutSeconds $record.timeout "
                           "-MaxLogBytes $record.limit | ConvertTo-Json -Depth 12 -Compress", payload, timeout=20)
        return got, folder, logs

    def test_process_capture_drains_both_streams_and_preserves_literal_path(self):
        # Large stderr first would deadlock a launcher that reads stdout synchronously.
        body = "import sys,json\nsys.stderr.write('e'*200000);sys.stderr.flush()\nprint(json.dumps(sys.argv[1],ensure_ascii=False))\n"
        got, folder, logs = self.invoke_fixture_process(body)
        self.assertTrue(got["started"])
        self.assertFalse(got["timed_out"])
        self.assertTrue(got["logs_complete"])
        self.assertEqual(got["exit_code"], 0)
        self.assertEqual(json.loads((folder / "stdout.txt").read_text()), str(logs))
        self.assertEqual((folder / "stderr.txt").stat().st_size, 200000)

    def test_process_timeout_is_bounded_and_not_a_success(self):
        got, _, _ = self.invoke_fixture_process("import time\nprint('started',flush=True)\ntime.sleep(60)\n", timeout=1)
        self.assertTrue(got["started"])
        self.assertTrue(got["timed_out"])
        self.assertLess(got["elapsed_ms"], 10000)

    def test_changed_host_is_rejected_before_process_start(self):
        got, folder, _ = self.invoke_fixture_process("from pathlib import Path\nPath('unexpected-run').write_text('bad')\n",
                                                     expected_host_hash="0" * 64)
        self.assertFalse(got["started"])
        self.assertIn("hash", got["start_error"].lower())
        self.assertFalse((folder / "unexpected-run").exists())

    def test_capture_limit_keeps_draining_without_growing_log_files(self):
        got, folder, _ = self.invoke_fixture_process("import sys\nsys.stdout.write('o'*250000)\nsys.stderr.write('e'*250000)\n",
                                                     output_limit=4096)
        self.assertEqual(got["exit_code"], 0)
        self.assertTrue(got["logs_complete"])
        self.assertTrue(got["output_truncated"])
        self.assertEqual((folder / "stdout.txt").stat().st_size, 4096)
        self.assertEqual((folder / "stderr.txt").stat().st_size, 4096)

    @unittest.skipIf(os.name == "nt", "This case verifies the non-Windows refusal only.")
    def test_entrypoint_on_linux_makes_an_unsupported_report_without_loading_host(self):
        folder = Path(tempfile.mkdtemp(prefix="entrypoint-", dir=self.root))
        script = REPO / "tools/daniel-host-diagnostic/Invoke-DanielDiagnostic.ps1"
        run = subprocess.run([PWSH, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(script),
                              "-ResultRoot", str(folder), "-HostPath", str(folder / "missing.dll")],
                             capture_output=True, text=True, timeout=20)
        (folder / "wrapper-stdout.txt").write_text(run.stdout, encoding="utf-8")
        (folder / "wrapper-stderr.txt").write_text(run.stderr, encoding="utf-8")
        self.assertEqual(run.returncode, 5, run.stderr)
        reports = list(folder.glob("*/sonuc.json"))
        self.assertEqual(len(reports), 1)
        report = json.loads(reports[0].read_text(encoding="utf-8-sig"))
        self.assertFalse(report["probe_started"])
        self.assertEqual(report["assessment"]["status"], "unsupported_os")
        self.assertEqual(report["assessment"]["measurements"]["mfg_working"], "unknown")
        archives = list(folder.glob("*.zip"))
        self.assertEqual(len(archives), 1)
        with zipfile.ZipFile(archives[0]) as archive:
            self.assertNotIn("neuralhub.ini", archive.namelist())
            self.assertNotIn("DanielHostProbe.exe", archive.namelist())

    def test_result_directory_failure_has_a_distinct_controller_exit(self):
        folder = Path(tempfile.mkdtemp(prefix="unwritable-result-", dir=self.root))
        blocked = folder / "existing-file"
        blocked.write_text("This file must not be replaced by a results directory.", encoding="utf-8")
        script = REPO / "tools/daniel-host-diagnostic/Invoke-DanielDiagnostic.ps1"
        run = subprocess.run([PWSH, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(script),
                              "-ResultRoot", str(blocked), "-HostPath", str(folder / "missing.dll")],
                             capture_output=True, text=True, timeout=20)
        (folder / "wrapper-stdout.txt").write_text(run.stdout, encoding="utf-8")
        (folder / "wrapper-stderr.txt").write_text(run.stderr, encoding="utf-8")
        self.assertEqual(run.returncode, 6)
        self.assertTrue(blocked.is_file())
        self.assertFalse(list(folder.glob("*.zip")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
