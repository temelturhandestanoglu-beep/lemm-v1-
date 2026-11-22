"""Offline R3 audit replay against the *exact* independently archived candidate.4 source ZIP.
This is mocked C++ contract validation, NOT a native Windows D3D12 or product test.
Usage: python3 replay_audit.py /path/to/Lemmylevni-2.2.0-candidate.4-Tam-Kaynak.zip
Requires Python 3.11+, Git, Clang++ with ASan/UBSan.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
ORIGINAL = "85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d"
PATCHED = "dcaab2fc1856b577423ce771623c583c64d3ac88f119797d223c633e75131919"
PATCH = "3c3ae8bd1f429c1e340cd869fcf70992857896abd1999771328d69d0501014b1"
ZIP = "edf6544b200ceb280e19e35502a6a78798743d10b31f87d47115caa0f2d54cce"
TARGET = Path("OptiScaler/dlssnr/amd/Dx12SceneDepth.h")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(cmd, *, cwd):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=80)
    if p.returncode:
        raise RuntimeError(f'{cmd} exit {p.returncode}\nstdout={p.stdout[-1000:]}\nstderr={p.stderr[-1000:]}')
    return p


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 replay_audit.py candidate.4-Tam-Kaynak.zip")
    zpath = Path(sys.argv[1]).resolve()
    assert sha(zpath.read_bytes()) == ZIP, "Unexpected source archive; refusal to replay"
    patch = (ROOT / "Dx12SceneDepth.patch").read_bytes()
    assert sha(patch) == PATCH, "Changed patch"
    with zipfile.ZipFile(zpath) as z:
        matches = [n for n in z.namelist() if n.endswith("/source/" + TARGET.as_posix())]
        assert len(matches) == 1, "Expected exactly one original header"
        original = z.read(matches[0])
    assert sha(original) == ORIGINAL, "Original source mismatch"
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        src = temp / TARGET
        src.parent.mkdir(parents=True)
        src.write_bytes(original)
        run(["git", "init", "-q"], cwd=temp)
        run(["git", "add", TARGET.as_posix()], cwd=temp)
        run(["git", "-c", "user.email=audit@localhost", "-c", "user.name=Audit", "commit", "-qm", "baseline"], cwd=temp)
        patchfile = temp / "audit.patch"
        patchfile.write_bytes(patch)
        for args in (["git", "apply", "--check", patchfile.as_posix()],
                     ["git", "apply", patchfile.as_posix()],
                     ["git", "diff", "--check"]):
            run(args, cwd=temp)
        assert sha(src.read_bytes()) == PATCHED, "Patched source mismatch"
        (temp / "Dx12SceneDepth.h").write_bytes(src.read_bytes())
        for filename in ("test_retirement_contract.py", "test_mutations.py"):
            shutil.copyfile(ROOT / filename, temp / filename)
        test = run([sys.executable, "test_retirement_contract.py"], cwd=temp)
        mutation = run([sys.executable, "test_mutations.py"], cwd=temp)
        m = json.loads(mutation.stdout)
        assert set(m) == {"no_handoff_wait", "wrong_retirement_queue", "drop_on_signal_failure", "allow_cross_device"}
        assert all(v["exit_code"] == 250 and v["correctly_rejected"] for v in m.values())
        result = {"status": "pass_mock_only", "original_source_sha256": ORIGINAL,
                  "patched_source_sha256": PATCHED, "patch_sha256": PATCH,
                  "local_test": json.loads(test.stdout),
                  "negative_mutations": {k:v["exit_code"] for k,v in m.items()},
                  "windows_patched_build": "not_run", "physical_rx9070xt_game": "not_run"}
        print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
