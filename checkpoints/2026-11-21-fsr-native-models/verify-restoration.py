#!/usr/bin/env python3
"""Independently restore the pinned ZIP, prove isolation, replay, and check every tracked byte."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from zipfile import ZipFile

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--sha256", required=True, help="Expected SHA-256 of source-checkpoint.json")
    p.add_argument("--work", type=Path, required=True, help="A new directory for the restored checkout")
    p.add_argument("--record", type=Path, required=True)
    a = p.parse_args()
    cp = a.checkpoint.resolve()
    if a.record.exists() or a.work.exists():
        raise FileExistsError("Use fresh work and record paths")
    if sha(cp) != a.sha256:
        raise ValueError("Checkpoint checksum mismatch")
    checkpoint = json.loads(cp.read_bytes())
    target = checkpoint["target"]
    manifest_ref = checkpoint["tracked_manifest"]
    manifest_file = cp.with_name(manifest_ref["file"])
    if sha(manifest_file) != manifest_ref["sha256"]:
        raise ValueError("Manifest checksum mismatch")
    manifest = json.loads(manifest_file.read_bytes())
    if manifest["target"] != target or sha(a.archive) != checkpoint["base"]["archive_sha256"]:
        raise ValueError("Manifest identity or baseline archive checksum mismatch")
    work = a.work.resolve()
    work.mkdir(parents=True)
    repo = work / "replay-repo"
    env = {k:v for k,v in os.environ.items() if not k.startswith(("GIT_", "PYTHON"))}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_NO_REPLACE_OBJECTS="1",
               GIT_OPTIONAL_LOCKS="0", LC_ALL="C")

    def call(argv):
        return subprocess.check_output(argv, env=env)
    def git(*argv):
        return call(["git", "-C", repo, *argv])
    def record(path, obj):
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")

    with ZipFile(a.archive) as archive:
        archive.extractall(work / "baseline")
    restore, = (work / "baseline").glob("*/restore.py")
    base = json.loads(call([sys.executable, "-B", restore, "--out", repo]))
    record(work / "baseline-restore.json", base)
    if not base["passed"] or base["revision"] != checkpoint["base"]["commit"]:
        raise ValueError("Restored incorrect baseline")
    refs = git("for-each-ref", "--format=%(objectname)").decode().splitlines()
    commits = [step["commit"] for step in checkpoint["steps"]]
    lines = subprocess.check_output(["git", "-C", repo, "cat-file", "--batch-check"],
                                    input=("\n".join(commits) + "\n").encode(), env=env).decode().splitlines()
    alternates = repo / ".git/objects/info/alternates"
    if alternates.exists() or set(refs) != {base["revision"]} or lines != [c + " missing" for c in commits]:
        raise ValueError("Restored repository contains non-baseline refs, alternate storage, or target commits")

    replay_record = work / "replay.json"
    call([sys.executable, "-B", Path(__file__).with_name("replay-checkpoint.py"), "--repo", repo, "--checkpoint", cp,
          "--sha256", a.sha256, "--commit", target["commit"], "--tree", target["tree"], "--record", replay_record])
    replay = json.loads(replay_record.read_bytes())
    paths = set(git("ls-files", "-z").decode().rstrip("\0").split("\0"))
    if paths != set(manifest["files"]):
        raise ValueError("Tracked path set differs")
    for name, info in manifest["files"].items():
        path = repo / name
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            actual_mode = "120000"
            actual_sha = hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
        elif stat.S_ISREG(mode):
            actual_mode = "100755" if mode & 0o111 else "100644"
            actual_sha = sha(path)
        else:
            raise ValueError(f"Unexpected filesystem entry: {name}")
        if (actual_mode, actual_sha) != (info["mode"], info["sha256"]):
            raise ValueError(f"Tracked byte or mode mismatch: {name}")
    if git("status", "--porcelain=v1", "--untracked-files=all"):
        raise ValueError("Dirty replay checkout")
    result = dict(replay, baseline_archive_sha256=checkpoint["base"]["archive_sha256"],
                  baseline_bundle_sha256=base["bundle_sha256"], baseline_file_count=base["files"],
                  baseline_worktree_verified=base["source_bytes_verified"], baseline_only_refs=refs,
                  baseline_target_commits_missing=len(lines), alternate_object_store=False,
                  tracked_files_sha256_and_modes_verified=len(paths), tracked_manifest_sha256=manifest_ref["sha256"])
    record(a.record, result)
    print(json.dumps({k:v for k,v in result.items() if k != "steps"}))

if __name__ == "__main__":
    main()
