#!/usr/bin/env python3
"""Build and exercise the actual portable observer calculation/adapter headers.

These tests do not impersonate a Windows build, an ETW capture, or GPU validation.
Use --out DIRECTORY to keep compiler/run logs and the exact tested source hashes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = None
CASES = ("six-times", "outcomes", "source", "loss", "invalid", "capacity", "wire", "wire-invalid", "streams", "adapter")


class PresentationObserverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = None if OUTPUT else tempfile.TemporaryDirectory(prefix="presentation-observer-")
        cls.out = OUTPUT or Path(cls.temp.name)
        cls.out.mkdir(parents=True, exist_ok=True)
        compiler = os.environ.get("CXX") or shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            raise unittest.SkipTest("A C++20 host compiler is required for the portable evidence tests")
        cls.binary = cls.out / ("observation.exe" if os.name == "nt" else "observation")
        command = [compiler, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                   "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                   "-I" + str(ROOT / "OptiScaler"), str(ROOT / "tests/presentation_observation.cpp"),
                   "-o", str(cls.binary)]
        run = subprocess.run(command, capture_output=True, text=True)
        (cls.out / "compile.log").write_text(run.stdout + run.stderr, encoding="utf-8")
        inputs = ["OptiScaler/telemetry/PresentationObservation.h",
                  "OptiScaler/telemetry/PresentationObserverClient.h",
                  "tools/presentation-observer/PresentDataAdapter.h",
                  "tools/presentation-observer/main.cpp", "tests/presentation_observation.cpp"]
        cls.report = {"compile_command": command, "compile_exit": run.returncode,
                      "windows_build_tested": False, "etw_gpu_tested": False, "cases": [],
                      "sha256": {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                                 for name in inputs if (ROOT/name).exists()}}
        cls.write_report()
        if run.returncode:
            raise AssertionError("Portable observer compilation failed:\n" + (run.stdout + run.stderr)[-6000:])
        cls.fast_binary = cls.out / ("observation-fast.exe" if os.name == "nt" else "observation-fast")
        fast_command = [*command[:-1], str(cls.fast_binary), "-ffast-math"]
        run = subprocess.run(fast_command, capture_output=True, text=True)
        (cls.out / "compile-fast.log").write_text(run.stdout + run.stderr, encoding="utf-8")
        cls.report["fast_compile_command"] = fast_command
        cls.report["fast_compile_exit"] = run.returncode
        cls.write_report()
        if run.returncode:
            raise AssertionError("Fast math observer compilation failed:\n" + (run.stdout + run.stderr)[-6000:])

    @classmethod
    def write_report(cls):
        (cls.out / "results.json").write_text(json.dumps(cls.report, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        if cls.temp:
            cls.temp.cleanup()

    def exercise(self, case, fast=False):
        run = subprocess.run([str(self.fast_binary if fast else self.binary), case], capture_output=True, text=True)
        label = case + ("-fast" if fast else "")
        (self.out / (label + ".log")).write_text(run.stdout + run.stderr, encoding="utf-8")
        self.report["cases"].append({"name": label, "exit_code": run.returncode})
        self.write_report()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_forged_wire_fast_math(self):
        self.exercise("wire-invalid", fast=True)


for _case in CASES:
    setattr(PresentationObserverTests, "test_" + _case.replace("-", "_"),
            lambda self, case=_case: self.exercise(case))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    arguments, extra = parser.parse_known_args()
    OUTPUT = arguments.out
    unittest.main(argv=[__file__, *extra], verbosity=2)
