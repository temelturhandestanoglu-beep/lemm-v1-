import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
PAYLOAD = HERE.parents[1]
RELATIVE = Path("development/v236-log-probe")
FIXTURE = bytes.fromhex("ec0e78ba3e719c3524e066289312563a88a5e6566d7ca780dff1fa4a8b9be36bf00dfbc78653db5c6c86dce01111b1bd514462e70729fed9a27e676ba7710e5c")


class ProbeCliBoundaries(unittest.TestCase):
    def setUp(self):
        self.assertTrue((HERE/"probe.py").is_file(), "probe CLI implementation is not present")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/"payload"
        # Copy only reviewed controls, never the checkout's .git or other trees.
        self.root.mkdir()
        shutil.copytree(HERE, self.root/RELATIVE)
        workflow=self.root/".github/workflows/v236-log-probe.yml"
        workflow.parent.mkdir(parents=True)
        shutil.copyfile(PAYLOAD/".github/workflows/v236-log-probe.yml",workflow)
        self.code = self.root/RELATIVE
        spec = json.loads((self.code/"spec.json").read_text())
        spec.update(bytes=64,sha256=hashlib.sha256(FIXTURE).hexdigest(),chunk_bytes=24)
        (self.code/"spec.json").write_text(json.dumps(spec,indent=2)+"\n")
        self.seal()
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GITHUB_REPOSITORY=spec["repository"],
                        GITHUB_REF=spec["ref"], GITHUB_JOB=spec["job"], GITHUB_SHA="1"*40,
                        GITHUB_RUN_ID="12345", GITHUB_RUN_ATTEMPT="1")

    def seal(self):
        candidates = sorted([self.root/".github/workflows/v236-log-probe.yml", *self.code.rglob("*")])
        files = []
        for path in candidates:
            if path.is_file() and path.name != "source-manifest.json":
                data=path.read_bytes()
                files.append(dict(path=path.relative_to(self.root).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        (self.code/"source-manifest.json").write_text(json.dumps(dict(schema=1,files=files),indent=2)+"\n")

    def run_cli(self, *args, env=None):
        return subprocess.run([sys.executable,"-B",str(self.code/"probe.py"),*args],cwd=self.root,
                              env=env or self.env,capture_output=True,text=True,timeout=10)

    def log(self):
        result=self.run_cli("emit")
        self.assertEqual(result.returncode,0,result.stderr)
        path=Path(self.temp.name)/"job.log"
        path.write_text("\ufeff"+"".join("2026-11-23T01:02:03.0000000Z "+line for line in result.stdout.splitlines(keepends=True)))
        return path

    def decode(self, log, out, revision=None):
        return self.run_cli("decode","--log",str(log),"--out",str(out),
                            "--control-revision",revision or "1"*40,"--run-id","12345","--run-attempt","1")

    def test_cli_full_transfer_and_existing_output_preservation(self):
        log=self.log();out=Path(self.temp.name)/"probe.bin"
        result=self.decode(log,out)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(out.read_bytes(),FIXTURE)
        self.assertTrue(json.loads(result.stdout)["passed"])
        out.write_bytes(b"ORIGINAL")
        result=self.decode(log,out)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(out.read_bytes(),b"ORIGINAL")

    def test_corrupt_transfer_does_not_publish_output_or_keep_partial_file(self):
        log=self.log();log.write_text(log.read_text().replace("LMVLOG1 END", "BROKEN END"))
        out=Path(self.temp.name)/"probe.bin"
        result=self.decode(log,out)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(out.exists())
        self.assertEqual(list(out.parent.glob("*.part")),[])

    def test_wrong_context_does_not_publish_output(self):
        log=self.log();out=Path(self.temp.name)/"probe.bin"
        result=self.decode(log,out,"2"*40)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(out.exists())

    def test_changed_source_rejected_before_emitting_payload(self):
        with (self.code/"log_codec.py").open("a") as stream:stream.write("\n# changed after source freeze\n")
        result=self.run_cli("emit")
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn("LMVLOG1 BEGIN",result.stdout)

    def test_unlisted_file_or_workflow_rejected(self):
        for relative in ("development/v236-log-probe/extra.py", ".github/workflows/release.yml"):
            with self.subTest(path=relative):
                path=self.root/relative;path.write_text("unlisted\n")
                result=self.run_cli("verify-source")
                self.assertNotEqual(result.returncode,0)
                path.unlink()

    def test_symlinked_input_rejected(self):
        target=self.code/"README.md";data=target.read_bytes();target.unlink()
        other=Path(self.temp.name)/"outside-readme";other.write_bytes(data);target.symlink_to(other)
        result=self.run_cli("verify-source")
        self.assertNotEqual(result.returncode,0)

    def test_manifest_escape_duplicate_and_boolean_size_rejected(self):
        path=self.code/"source-manifest.json";original=path.read_text()
        for mutator in (lambda d:d["files"][0].update(path="../outside"),
                        lambda d:d["files"].append(d["files"][0].copy()),
                        lambda d:d["files"][0].update(bytes=True)):
            data=json.loads(original);mutator(data);path.write_text(json.dumps(data))
            result=self.run_cli("verify-source")
            self.assertNotEqual(result.returncode,0)
        path.write_text(original)

    def test_missing_ci_context_or_other_branch_rejected(self):
        for changes in ({"GITHUB_SHA":""},{"GITHUB_REF":"refs/heads/main"}):
            result=self.run_cli("emit",env=dict(self.env,**changes))
            self.assertNotEqual(result.returncode,0)
            self.assertNotIn("LMVLOG1 BEGIN",result.stdout)

    def test_expected_receipt_matches_independent_fixture(self):
        result=self.run_cli("expected")
        self.assertEqual(result.returncode,0,result.stderr)
        receipt=json.loads(result.stdout)
        self.assertEqual(receipt["bytes"],64)
        self.assertEqual(receipt["sha256"],hashlib.sha256(FIXTURE).hexdigest())
        self.assertEqual(receipt["first_64_bytes_hex"],FIXTURE.hex())

    def test_oversized_log_line_rejected_without_output(self):
        log=Path(self.temp.name)/"huge.log";log.write_bytes(b"x"*8192)
        out=Path(self.temp.name)/"probe.bin"
        result=self.decode(log,out)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
