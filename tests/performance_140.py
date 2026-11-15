"""Build native production-control and ABI-transfer regression fixtures."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
CORE = ROOT / "third_party/mochizuki/windows/src/core"
BRIDGE = ROOT / "OptiScaler/dlssnr/backend"


def between(source, begin, end, offset=0):
    start = source.index(begin, offset)
    return source[start:source.index(end, start)]


def definition(source, name):
    return re.search(rf"(?ms)^struct {name} \{{.*?\}};", source)[0]


def extract_sources(out):
    graph = (CORE / "nr_graph.cpp").read_text()
    graph_types = ["PushFSwin", "PushUps", "PushImgIn", "PushImgOut",
                   "PushImageTail", "PushPreImage", "Disp"]
    (out / "graph_push_types.inc").write_text(
        "\n".join(definition(graph, name) for name in graph_types))

    core_runtime = (CORE / "nr_runtime.cpp").read_text()
    recording = between(core_runtime, "            // This frame's noise seed,",
                        "            if (impl_->kcap.on && pass == 0)")
    (out / "record_seed.inc").write_text(recording)
    constants = between(core_runtime, "constexpr uint32_t kPrePushBytes", "\n\n")
    (out / "record_seed_constants.inc").write_text(constants)

    bridge = (BRIDGE / "mochizuki_runtime/MochizukiNrRuntime.cpp").read_text()
    preflight = bridge.index("int32_t PrepareFrame(")
    job_controls = bridge.index("            Job next;", preflight)
    (out / "bridge_job.inc").write_text(
        between(bridge, "struct Job\n{", "\n\n// Everything sized by the frame;"))
    # Timing-window preparation follows the depth block and has its own fixture.
    timing_begin = ("            {std::lock_guard stats(s->statsMutex);\n"
                    "                s->timingWindow.Prepare(")
    (out / "bridge_prepare.inc").write_text(
        between(bridge, "            if (mf.vk)\n", timing_begin, job_controls))
    (out / "bridge_probe.inc").write_text(
        between(bridge, "            ID3D12Resource* depth = nullptr;", "            // Neither a network",
                preflight) + "\nreturn depth;\n")
    (out / "bridge_record_inputs.inc").write_text(
        between(bridge, "int32_t RecordInputs(", "\n// Runs the job"))
    (out / "bridge_upload.inc").write_text(
        between(bridge, "        const bool depth = motion && job.depth", "\n        if (call =="))
    (out / "bridge_bind.inc").write_text(
        between(bridge, "            if (depth)\n", "\n        }\n        uint32_t observedPasses = 0;",
                bridge.index("const bool depth = motion && job.depth")))
    (out / "bridge_fallback.inc").write_text(
        between(bridge, "    void RecordFallback(", "\n\n    // The frame's buffers"))


def compile_fixture(out, name, sanitize=False):
    exe = out / name
    flags = ["-O1", "-g", "-fno-omit-frame-pointer", "-fsanitize=address,undefined",
             "-no-pie"] if sanitize else ["-O2"]
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", *flags,
                    "-I", str(out), "-I", str(CORE),
                    "-I", str(ROOT / "external/vulkan/include"),
                    "-I", str(BRIDGE / "lmxxf_runtime"),
                    str(TESTS / f"{name}.cpp"), "-o", str(exe)], check=True)
    return exe


class Performance140(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.out = Path(temp.name)
        extract_sources(cls.out)
        cls.controls = compile_fixture(cls.out, "performance_140_controls")
        cls.depth = compile_fixture(cls.out, "performance_140_depth")

    def test_control_bytes(self):
        self.assertEqual(subprocess.run([self.controls, "equivalence"]).returncode, 0)

    def test_stable_allocations(self):
        self.assertEqual(subprocess.run([self.controls, "allocations"]).returncode, 0)

    def test_failed_rebuild_keeps_valid_topology(self):
        self.assertEqual(subprocess.run([self.controls, "failed-rebuild"]).returncode, 0)

    def test_selected_depth_admission_and_transfers(self):
        self.assertEqual(subprocess.run([self.depth]).returncode, 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sanitize", action="store_true")
    mode.add_argument("--benchmark", action="store_true")
    options = parser.parse_args()
    if options.sanitize or options.benchmark:
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            extract_sources(out)
            controls = compile_fixture(out, "performance_140_controls", options.sanitize)
            subprocess.run([controls, "benchmark" if options.benchmark else "all"], check=True)
            if options.sanitize:
                depth = compile_fixture(out, "performance_140_depth", True)
                subprocess.run([depth], check=True)
    else:
        unittest.main(argv=[__file__])
