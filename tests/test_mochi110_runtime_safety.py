"""Exercise the actual 0.1.0 completion header under the custom owner contract."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class RuntimeSafety(unittest.TestCase):
    def test_optional_fast_cannot_hide_fatal_build_errors(self):
        with tempfile.TemporaryDirectory(prefix="mochi110-fast-") as temp:
            binary = Path(temp) / "fast-errors"
            build = subprocess.run(["c++", "-std=c++20", "-O1", "-g", "-pthread",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DNR_EMBEDDED_OWNER=1",
                "-I" + str(ROOT / "external/vulkan/include"),
                "-I" + str(ROOT / "third_party/mochizuki/windows/src/core"),
                str(ROOT / "tests/mochi110_optional_fast.cpp"), "-o", str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_actual_wilsjo2_flow(self):
        with tempfile.TemporaryDirectory(prefix="mochi110-flow-") as temp:
            binary = Path(temp) / "flow"
            core = ROOT / "third_party/mochizuki/windows/src/core"
            build = subprocess.run(["c++", "-std=c++20", "-O1", "-g", "-pthread",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DNR_EMBEDDED_OWNER=1",
                "-I" + str(ROOT / "external/vulkan/include"), "-I" + str(core),
                str(ROOT / "tests/mochi110_wilsjo2_flow.cpp"), str(core / "nr_wilsjo2.cpp"),
                "-l:libvulkan.so.1", "-o", str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_legacy_model_selection(self):
        with tempfile.TemporaryDirectory(prefix="mochi110-legacy-") as temp:
            binary = Path(temp) / "legacy"
            build = subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-pthread",
                str(ROOT / "tests/mochi110_legacy_model.cpp"), "-o", str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary), str(Path(temp) / "data")], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_owned_completion(self):
        with tempfile.TemporaryDirectory(prefix="mochi110-safety-") as temp:
            binary = Path(temp) / "completion"
            build = subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-pthread",
                str(ROOT / "tests/mochi110_completion.cpp"), "-o", str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

if __name__ == "__main__":
    unittest.main(verbosity=2)
