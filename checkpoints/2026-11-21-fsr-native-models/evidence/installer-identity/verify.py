"""Recreate the exact native test's installer subset with the target's production build functions."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

BASE = "fa558cc1ae7ff4007118d5fe14b51a8e75c8d355"
HEAD = "0682aaf702b94386e37fbe94720b37cd69c7f7ad"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "archive", "manifest", "record"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    repo = a.repo.resolve()
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])
    assert git("rev-parse", "HEAD").decode().strip() == HEAD
    assert not git("status", "--porcelain")
    manifest = json.loads(a.manifest.read_bytes())
    assert manifest["source_revision"] == BASE
    changes = git("diff", "--name-only", BASE, HEAD).decode().splitlines()
    assert not any(p.startswith("packaging/") and p not in {
        "packaging/v20/fsr_hook_status.cpp.in", "packaging/v20/test_fsr_hook_status.py",
        "packaging/v20/ffx_hook_transaction.cpp.in", "packaging/v20/test_ffx_hook_transaction.py"} for p in changes)
    build_path = repo / "packaging/v20/build.py"
    spec = importlib.util.spec_from_file_location("v20", build_path)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    with a.archive.open("rb") as stream:
        archive_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    assert archive_sha == build.BASE_PACKAGE_SHA256
    blobs = {}
    for row in git("ls-tree", "-rz", HEAD).rstrip(b"\0").split(b"\0"):
        metadata, path = row.decode().split("\t", 1)
        blobs.setdefault(metadata.split()[2], []).append(path)
    results = []
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with ZipFile(a.archive) as archive:
            for item in archive.namelist():
                if item.startswith("Lemmylevni-1.6.4/installer/") and not item.endswith("/"):
                    relative = Path(item).relative_to("Lemmylevni-1.6.4")
                    assert ".." not in relative.parts
                    dest = tmp / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(archive.read(item))
        build.patch_installer_user_files(tmp)
        build.patch_installer_model_aliases(tmp)
        build.patch_installer_model_selection(tmp)
        for name in build.legacy.LABELS:
            path = tmp / name
            if path.is_file():
                data = path.read_bytes()
                assert build.BASE_VERSION.encode() in data
                path.write_bytes(data.replace(build.BASE_VERSION.encode(), build.VERSION.encode()))
        for row in manifest["files"]:
            kind = row["kind"]
            if kind not in {"unchanged-package-script", "unchanged-test-input"}:
                continue
            name = row["source_path"]
            if kind == "unchanged-package-script":
                data = (tmp / name).read_bytes()
                assert manifest["critical_selected"][name] == row["sha256"]
            else:
                data = git("show", HEAD + ":" + name)
                assert data == git("show", BASE + ":" + name)
            oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            assert row["git_blob"] == oid and row["sha256"] == sha(data) and row["bytes"] == len(data), name
            results.append(dict(kind=kind, path=name, expected_git_blob=oid, sha256=sha(data),
                                direct_paths_in_target_git_tree=blobs.get(oid, [])))
    assert sum(r["kind"] == "unchanged-package-script" for r in results) == len(manifest["package_files"]) == 13
    assert sum(r["kind"] == "unchanged-test-input" for r in results) == 5
    assert not git("status", "--porcelain")
    result = dict(source=BASE,target=HEAD,target_tree=git("rev-parse", HEAD+"^{tree}").decode().strip(),
                  manifest_sha256=sha(a.manifest.read_bytes()), pinned_base_archive_sha256=archive_sha,
                  production_builder_sha256=sha(build_path.read_bytes()), changed_paths=changes,
                  package_files_reconstructed_and_verified=13,test_inputs_verified_in_both_git_trees=5,
                  direct_git_matches=sum(bool(r["direct_paths_in_target_git_tree"]) for r in results),
                  rows=results, passed=True, executed_installer=False, full_package_assembled=False,
                  scope="Exact bytes of the R3 model-prepare runtime subset. Packaged scripts can be produced from pinned archive assets and build steps without existing as target Git blobs.")
    a.record.write_text(json.dumps(result,indent=2)+"\n")

if __name__ == "__main__":
    main()
