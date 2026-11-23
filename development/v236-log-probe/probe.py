#!/usr/bin/env python3
"""Generate or strictly recover only the public deterministic byte probe."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile

from log_codec import (MAX_LINE_BYTES, MAX_LOG_BYTES, SHA256, canonical, decode,
                       deterministic_bytes, emit, read_json, require, validate_spec)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CODE_PREFIX = "development/v236-log-probe/"
WORKFLOW = ".github/workflows/v236-log-probe.yml"
MANIFEST = CODE_PREFIX + "source-manifest.json"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_file(root, name):
    require(type(name) is str and name and "\\" not in name, "Invalid source path")
    parts = name.split("/")
    require(all(part not in ("", ".", "..") and not re.search(r"[:\x00-\x1f]", part)
                for part in parts) and not PurePosixPath(name).is_absolute(), "Unsafe source path")
    path = root
    for part in parts:
        path = path/part
        require(not path.is_symlink(), "Linked source input")
    require(path.is_file(), "Missing source input: " + name)
    return path


def load_json(path, maximum=65536):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= maximum,
            "Missing, linked or oversized JSON input")
    return read_json(path.read_text(encoding="utf-8"))


def verify_source(root=ROOT):
    manifest_path = safe_file(root, MANIFEST)
    manifest = load_json(manifest_path)
    require(type(manifest) is dict and set(manifest) == {"schema", "files"} and
            type(manifest["schema"]) is int and manifest["schema"] == 1 and
            type(manifest["files"]) is list and 1 <= len(manifest["files"]) <= 16,
            "Source manifest schema differs")
    expected, portable = set(), set()
    total = 0
    for row in manifest["files"]:
        require(type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "Source row fields differ")
        name = row["path"]
        require(type(name) is str and name != MANIFEST and
                (name == WORKFLOW or name.startswith(CODE_PREFIX)), "Source row outside probe scope")
        require(name not in expected and name.casefold() not in portable, "Duplicate source path")
        expected.add(name); portable.add(name.casefold())
        require(type(row["bytes"]) is int and 0 <= row["bytes"] <= 1024*1024 and
                type(row["sha256"]) is str and SHA256.fullmatch(row["sha256"]), "Invalid source row identity")
        path = safe_file(root, name)
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"],
                "Source identity differs: " + name)
        total += row["bytes"]
    actual = set()
    for directory in (root/"development/v236-log-probe", root/".github/workflows"):
        require(directory.is_dir() and not directory.is_symlink(), "Missing or linked control directory")
        for path in directory.rglob("*"):
            require(not path.is_symlink(), "Linked control input")
            if path.is_file():
                actual.add(path.relative_to(root).as_posix())
    require(actual == expected | {MANIFEST}, "Unlisted or missing probe source/workflow")
    require({name for name in expected if name.startswith(".github/workflows/")} == {WORKFLOW},
            "Sole probe workflow required")
    return dict(passed=True, files=len(expected), bytes=total,
                source_manifest_sha256=sha(manifest_path))


def inputs():
    source = verify_source()
    spec = load_json(HERE/"spec.json")
    validate_spec(spec)
    return spec, source


def generated(spec):
    data = deterministic_bytes(spec["seed"], spec["bytes"])
    require(hashlib.sha256(data).hexdigest() == spec["sha256"], "Independent expected SHA differs")
    return data


def ci_context():
    fields = dict(repository="GITHUB_REPOSITORY", ref="GITHUB_REF", job="GITHUB_JOB",
                  revision="GITHUB_SHA", run_id="GITHUB_RUN_ID", run_attempt="GITHUB_RUN_ATTEMPT")
    return {key: os.environ.get(variable, "") for key, variable in fields.items()}


def bounded_log_lines(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_LOG_BYTES,
            "Missing, linked or oversized input log")
    with path.open("rb") as stream:
        while True:
            raw = stream.readline(MAX_LINE_BYTES + 1)
            if not raw:
                return
            require(len(raw) <= MAX_LINE_BYTES, "Log line limit")
            yield raw.decode("utf-8", errors="strict")


def decode_to_new_file(args, spec, source):
    out = args.out.absolute()
    require(not out.exists() and not out.is_symlink(), "Output already exists")
    out.parent.mkdir(parents=True, exist_ok=True)
    context = {key: spec[key] for key in ("repository", "ref", "job")}
    context.update(revision=args.control_revision, run_id=args.run_id, run_attempt=args.run_attempt)
    fd, temporary = tempfile.mkstemp(prefix=".log-probe-", suffix=".part", dir=out.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as sink:
            result = decode(bounded_log_lines(args.log), spec, context,
                            source["source_manifest_sha256"], sink)
            sink.flush(); os.fsync(sink.fileno())
        require(temporary.stat().st_size == spec["bytes"] and sha(temporary) == spec["sha256"],
                "Decoded file identity differs")
        # link is atomic and refuses an existing target, including a race.
        os.link(temporary, out)
    finally:
        temporary.unlink(missing_ok=True)
    return dict(result, output=str(out), public_deterministic_probe=True,
                product_binary=False, scope="Decoded bytes from the supplied log; origin is checked separately")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify-source")
    commands.add_parser("expected")
    commands.add_parser("emit")
    decoder = commands.add_parser("decode")
    decoder.add_argument("--log", type=Path, required=True)
    decoder.add_argument("--out", type=Path, required=True)
    decoder.add_argument("--control-revision", required=True)
    decoder.add_argument("--run-id", required=True)
    decoder.add_argument("--run-attempt", required=True)
    args = parser.parse_args()
    try:
        spec, source = inputs()
        if args.command == "verify-source":
            result = source
        elif args.command == "expected":
            data = generated(spec)
            result = dict(source, algorithm=spec["algorithm"], seed=spec["seed"], bytes=len(data),
                          sha256=hashlib.sha256(data).hexdigest(), first_64_bytes_hex=data[:64].hex(),
                          tail_32_bytes_hex=data[-32:].hex(), public_deterministic_probe=True)
        elif args.command == "emit":
            result = emit(generated(spec), spec, ci_context(), source["source_manifest_sha256"], sys.stdout)
            print("Probe emission receipt: " + canonical(dict(result, public_deterministic_probe=True)))
            return 0
        else:
            result = decode_to_new_file(args, spec, source)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, UnicodeError, ValueError) as error:
        print("Probe rejected: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
