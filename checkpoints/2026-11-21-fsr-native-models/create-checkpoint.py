#!/usr/bin/env python3
"""Capture a linear Git history and the SHA-256 of every tracked file at a pinned target."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

BASE = {
    "commit": "1005060dda55b2422bcc6be60dca8e52fd9b04e8",
    "tree": "9bfbc32d080ad2cbc09c301ff4ec387e88a9eee8",
    "archive": "Lemmylevni-2.0.0-Tam-Kaynak.zip",
    "archive_sha256": "31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab",
    "library_file_id": "libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117",
}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--out", type=Path, required=True, help="An existing output directory with no checkpoint files.")
    parser.add_argument("--prior", type=Path, help="Optionally verify the baseline metadata and exact previous steps.")
    args = parser.parse_args()

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", LC_ALL="C")
    command = ["git", "-C", str(args.repo.resolve())]

    def git(*argv):
        return subprocess.check_output([*command, *argv], env=env)

    def rev(ref):
        return git("rev-parse", "--verify", "--end-of-options", ref).decode().strip()

    tip = rev(args.target + "^{commit}")
    tree = rev(tip + "^{tree}")
    parent, steps, paths = BASE["commit"], [], set()
    if rev(parent + "^{tree}") != BASE["tree"]:
        raise ValueError("Baseline tree mismatch")
    git("merge-base", "--is-ancestor", parent, tip)

    for line in git("rev-list", "--reverse", "--first-parent", "--parents", parent + ".." + tip).decode().splitlines():
        commit, *parents = line.split()
        if parents != [parent]:
            raise ValueError(f"Nonlinear history at {commit}")
        patch = git("diff", "--binary", "--full-index", "--no-renames", "--no-color", "--no-ext-diff",
                    "--no-textconv", "--diff-algorithm=myers", "--src-prefix=a/", "--dst-prefix=b/", parent, commit)
        raw = git("cat-file", "commit", commit)
        steps.append(dict(parent=parent, commit=commit, tree=rev(commit + "^{tree}"),
                          patch=patch.decode(), patch_sha256=hashlib.sha256(patch).hexdigest(),
                          raw_commit=raw.decode()))
        paths.update(filter(None, git("diff", "--no-renames", "--name-only", "-z", parent, commit).decode().split("\0")))
        parent = commit
    if not steps or parent != tip:
        raise ValueError("Target is not a continuation of the baseline")
    if args.prior:
        prior = json.loads(args.prior.read_bytes())
        if prior["base"] != BASE or prior["steps"] != steps[:len(prior["steps"])]:
            raise ValueError("Prior metadata or prior commit/patch prefix differs")

    manifest = {}
    entries = git("ls-tree", "-rz", tip).rstrip(b"\0").split(b"\0")
    with subprocess.Popen([*command, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env) as cat:
        for entry in entries:
            meta, name = entry.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if kind != b"blob":
                raise ValueError(f"Unsupported entry {name!r} ({kind!r})")
            cat.stdin.write(oid + b"\n")
            cat.stdin.flush()
            actual, kind, size = cat.stdout.readline().split()
            if actual != oid or kind != b"blob":
                raise ValueError(f"Unexpected cat-file response for {name!r}")
            digest, remaining = hashlib.sha256(), int(size)
            while remaining:
                part = cat.stdout.read(min(remaining, 1048576))
                if not part:
                    raise EOFError("Truncated Git blob")
                digest.update(part)
                remaining -= len(part)
            if cat.stdout.read(1) != b"\n":
                raise ValueError("Missing blob terminator")
            manifest[name.decode()] = {"mode": mode.decode(), "sha256": digest.hexdigest()}
        cat.stdin.close()
        if cat.wait():
            raise RuntimeError("git cat-file failed")

    target = dict(commit=tip, tree=tree, file_count=len(manifest))
    def encode(value):
        return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    manifest_bytes = encode(dict(schema=1, target=target, files=manifest))
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    checkpoint = dict(schema=1, base=BASE, target=target, changed_paths=sorted(paths), steps=steps,
                      tracked_manifest=dict(file="tracked-sha256.json", sha256=manifest_sha),
                      scope="Source reconstruction and identity only.")
    encoded = encode(checkpoint)
    outputs = {"tracked-sha256.json": manifest_bytes, "source-checkpoint.json": encoded}
    if any((args.out / name).exists() for name in outputs):
        raise FileExistsError("Use a fresh output directory")
    for name, data in outputs.items():
        with (args.out / name).open("xb") as stream:
            stream.write(data)
    print(json.dumps(dict(target=target, commits=len(steps), changed_paths=len(paths), bytes=len(encoded),
                          sha256=hashlib.sha256(encoded).hexdigest(), tracked_manifest_sha256=manifest_sha)))

if __name__ == "__main__":
    main()
