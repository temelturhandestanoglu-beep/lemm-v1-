#!/usr/bin/env python3
"""Restore the verified cumulative H022 chain, then the declared H023 overlay.

The workspace contains checkpoint/, environment/ and the pinned upstream source
archive used by the existing H022 restorer. This script is standard-library-only
and has no machine-specific paths. It does not build or run a Windows DLL.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

PROGRESS = "progress/H023-Daniel-Opti-XeFG"
PARENT_ENTRY = "progress/H022-Daniel-OptiFG/restore-source-h022.py"
MANIFEST = "CHECKPOINT-MANIFEST.sha256"
FORBIDDEN_SUFFIXES = {
    ".dll", ".exe", ".lib", ".asi", ".obj", ".pdb", ".so", ".dylib",
    ".pyc", ".zip", ".7z", ".tar", ".gz", ".xz", ".bz2",
    ".onnx", ".safetensors", ".pt",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def safe_relative(name):
    require(isinstance(name, str) and name, "Empty or non-string relative path")
    require(not any(ord(c) < 32 for c in name) and "\\" not in name and ":" not in name,
            "Unsafe relative path: " + name)
    path = PurePosixPath(name)
    require(bool(path.parts) and not path.is_absolute() and path.as_posix() == name and
            all(part not in {".", ".."} and part.casefold() != ".git" for part in path.parts),
            "Unsafe relative path: " + name)
    return path


def checked_path(root, name):
    path = Path(root)
    for part in safe_relative(name).parts:
        path = path / part
        require(not path.is_symlink(), "Symlink is not allowed: " + str(path))
    return path


def regular_files(root):
    root = Path(root)
    require(root.is_dir(), "Missing directory: " + str(root))
    files = {}
    folded = set()
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        safe_relative(name)
        require(not path.is_symlink(), "Symlink is not allowed: " + str(path))
        if path.is_dir():
            continue
        require(path.is_file(), "Non-regular file: " + str(path))
        require(name.casefold() not in folded, "Case-colliding file: " + name)
        folded.add(name.casefold())
        files[name] = path
    return files


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def is_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def verify_checkpoint(checkpoint):
    checkpoint = Path(checkpoint).resolve()
    files = regular_files(checkpoint)
    require(MANIFEST in files, "Checkpoint manifest is missing")
    expected = {}
    folded = set()
    for line in files[MANIFEST].read_text(encoding="utf-8").splitlines():
        require("\t" in line, "Malformed checkpoint manifest row")
        digest, name = line.split("\t", 1)
        safe_relative(name)
        require(is_digest(digest) and name != MANIFEST, "Malformed manifest entry: " + name)
        require(name.casefold() not in folded, "Duplicate manifest entry: " + name)
        expected[name] = digest
        folded.add(name.casefold())
    actual = set(files) - {MANIFEST}
    require(actual == set(expected), "Checkpoint inventory differs from manifest: missing=" +
            repr(sorted(set(expected) - actual)) + "; extra=" + repr(sorted(actual - set(expected))))
    for name, digest in expected.items():
        require(sha256(files[name]) == digest, "Checkpoint hash mismatch: " + name)
    return expected


def write_manifest(checkpoint):
    checkpoint = Path(checkpoint)
    files = regular_files(checkpoint)
    rows = [sha256(path) + "\t" + name for name, path in files.items() if name != MANIFEST]
    (checkpoint / MANIFEST).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return verify_checkpoint(checkpoint)


def load_overlay(overlay):
    overlay = Path(overlay).resolve()
    record = read_json(checked_path(overlay, "evidence/source-snapshot.json"))
    require(isinstance(record, dict), "Source snapshot must be an object")
    require(record.get("schema_version", 1) == 1, "Unsupported source snapshot schema")
    require(record.get("release", "H023") == "H023", "Wrong overlay release")
    require(record.get("parent_release", "H022") == "H022", "H023 must be based on H022")
    entries = record.get("files")
    require(isinstance(entries, dict) and entries, "Source snapshot contains no files")
    folded = set()
    for name, row in entries.items():
        relative = safe_relative(name)
        require(name.casefold() not in folded, "Case-colliding source path: " + name)
        folded.add(name.casefold())
        require(relative.suffix.lower() not in FORBIDDEN_SUFFIXES, "Non-source payload: " + name)
        require(isinstance(row, dict) and "before_sha256" in row and "sha256" in row,
                "Missing before/after source hashes: " + name)
        require(row["before_sha256"] is None or is_digest(row["before_sha256"]),
                "Invalid before hash: " + name)
        require(is_digest(row["sha256"]), "Invalid after hash: " + name)
    actual = regular_files(checked_path(overlay, "source"))
    require(set(actual) == set(entries), "Overlay source inventory differs from declared files")
    for name, row in entries.items():
        require(sha256(actual[name]) == row["sha256"], "Corrupt overlay source: " + name)
    return record


def apply_overlay(overlay, repo):
    overlay = Path(overlay).resolve()
    repo = Path(repo).resolve()
    require(repo.is_dir(), "Restored source repository is missing")
    record = load_overlay(overlay)
    ini = checked_path(repo, "OptiScaler.ini")
    require(ini.is_file() and b"XeFGFlipQueue=off" in ini.read_bytes(),
            "The preserved H020 XeFGFlipQueue=off preference is missing")
    prepared = []
    # Validate every input and every payload before changing the first file.
    for name, row in sorted(record["files"].items()):
        target = checked_path(repo, name)
        require(not target.exists() or target.is_file(), "Target is not a regular file: " + name)
        current = sha256(target) if target.is_file() else None
        require(current in (row["before_sha256"], row["sha256"]),
                "Unknown existing source, refusing to overwrite: " + name)
        data = checked_path(overlay / "source", name).read_bytes()
        if name == "OptiScaler.ini":
            require(b"XeFGFlipQueue=off" in data, "H023 must preserve XeFGFlipQueue=off")
        prepared.append((name, target, row, current, data))
    changed = 0
    for name, target, row, current, data in prepared:
        if current == row["sha256"]:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(prefix="." + target.name + ".", dir=target.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(data)
            os.replace(temporary, target)
            changed += 1
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
    for name, target, row, current, data in prepared:
        require(sha256(target) == row["sha256"], "Restored source hash mismatch: " + name)
    require(b"XeFGFlipQueue=off" in ini.read_bytes(), "The stored FG preference changed")
    return {"release": "H023", "declared_files": len(prepared), "changed_files": changed,
            "source_hashes_verified": True, "game_gpu_executed": False}


def restore_workspace(workspace):
    workspace = Path(workspace).resolve()
    checkpoint = workspace / "checkpoint"
    verify_checkpoint(checkpoint)  # Verify executable restore scripts before running one.
    info = read_json(checkpoint / "checkpoint-info.json")
    require(info.get("cumulative") is True, "A cumulative checkpoint is required")
    require(info.get("restoration_entry") == PROGRESS + "/restore-source-h023.py",
            "The checkpoint does not identify this H023 restoration entry")
    overlay = checkpoint / PROGRESS
    load_overlay(overlay)
    source = workspace / "source"
    require(not source.is_symlink(), "Source output cannot be a symlink")
    require(not source.exists() or (source.is_dir() and not any(source.iterdir())),
            "Restore into a fresh source directory")
    parent = checked_path(checkpoint, PARENT_ENTRY)
    require(parent.is_file(), "The verified H022 restorer is missing")
    subprocess.run([sys.executable, str(parent), str(workspace)], check=True)
    trees = [p for p in source.iterdir() if p.is_dir() and not p.is_symlink()]
    require(len(trees) == 1, "Expected exactly one freshly restored H022 source directory")
    result = apply_overlay(overlay, trees[0])
    result["repo"] = str(trees[0])
    result["parent_release"] = "H022"
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--apply-only", type=Path, metavar="REPO",
                        help="Verify this checkpoint, then apply only its H023 overlay to a restored H022 tree")
    parser.add_argument("--checkpoint", type=Path,
                        help="Checkpoint root for --apply-only; defaults to the installed script's checkpoint")
    args = parser.parse_args(argv)
    try:
        if args.apply_only is not None:
            checkpoint = args.checkpoint or Path(__file__).resolve().parents[2]
            verify_checkpoint(checkpoint)
            result = apply_overlay(checkpoint / PROGRESS, args.apply_only)
        else:
            require(args.checkpoint is None, "--checkpoint is only valid with --apply-only")
            result = restore_workspace(args.workspace)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print("H023 restoration refused: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
