"""A native test kit must identify the Git bytes it actually executes."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest

EXPORTER = Path(__file__).resolve().parents[1] / "export_depth_submission25.py"
INPUTS = [
    f"OptiScaler/dlssnr/amd/{name}.h"
    for name in ("DepthSubmission", "DepthGuideLease", "DepthProvenance", "Dx12SceneDepth")
] + [
    "OptiScaler/dlssnr/submission/SubmissionTls.h",
    "tests/depth_submission25/depth_warp.cpp",
    "OptiScaler/include/detours/detours.h",
    "OptiScaler/library/detours/detours.lib",
    "tests/depth_submission25/ownership_helpers.h",
    "tests/depth_submission25/verify_native.py",
    "tests/depth_submission25/run.ps1",
    "tests/export_depth_submission25.py",
]


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        for i, name in enumerate(INPUTS):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(f"frozen input {i}\n".encode())
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args])

    def export(self):
        return subprocess.run(
            [sys.executable, str(EXPORTER), "--repo", str(self.repo), "--out", str(self.root / "kit")],
            capture_output=True, text=True,
        )

    def test_modified_runtime_cannot_claim_head_revision(self):
        (self.repo / INPUTS[0]).write_bytes(b"new behavior not in HEAD\n")
        result = self.export()
        self.assertNotEqual(result.returncode, 0, "dirty runtime was labelled as frozen HEAD")
        self.assertIn("differs from HEAD", result.stderr)
        self.assertFalse((self.root / "kit" / "manifest.json").exists())

    def test_uncommitted_harness_cannot_claim_head_revision(self):
        self.git("rm", "--cached", INPUTS[5])
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "remove harness")
        result = self.export()
        self.assertNotEqual(result.returncode, 0, "untracked harness was labelled as frozen HEAD")
        self.assertIn("not committed", result.stderr)

    def test_clean_kit_binds_every_input_to_git_blob(self):
        result = self.export()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.root / "kit" / "manifest.json").read_text())
        self.assertEqual(manifest["revision"], self.git("rev-parse", "HEAD").decode().strip())
        self.assertTrue(manifest["source_matches_revision"])
        self.assertEqual({row["source"] for row in manifest["inputs"]}, set(INPUTS))
        for row in manifest["inputs"]:
            data = self.git("show", f"HEAD:{row['source']}")
            self.assertEqual((self.root / "kit" / row["path"]).read_bytes(), data)
            self.assertEqual(row["size"], len(data))
            self.assertEqual(row["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(row["git_blob"], self.git("rev-parse", f"HEAD:{row['source']}").decode().strip())


if __name__ == "__main__":
    unittest.main()
