#!/usr/bin/env python3
"""Exercise actual RenoDX make_image/allocate/destroy ownership on failure.

Expected regression: a successful image allocation must not escape if a later
allocation, binding, view, or fresh-journal growth throws. Vulkan API calls use a
strict object ledger; real std::vector growth is faulted through its allocator.
No GPU execution, model parity, or driver failure recovery is claimed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE = "third_party/mochizuki/windows/src/core/nr_renodx.cpp"


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def span(data: bytes, marker: bytes) -> tuple[int, int]:
    if data.count(marker) != 1:
        raise ValueError(f"Missing/ambiguous body marker {marker!r}")
    start = data.index(marker)
    at, depth, state = data.index(b"{", start), 0, "code"
    while at < len(data):
        byte, pair = data[at:at + 1], data[at:at + 2]
        if state == "line":
            if byte == b"\n": state = "code"
        elif state == "comment":
            if pair == b"*/": state = "code"; at += 1
        elif state in ("string", "character"):
            if byte == b"\\": at += 1
            elif byte == (b'"' if state == "string" else b"'"): state = "code"
        elif pair == b"//": state = "line"; at += 1
        elif pair == b"/*": state = "comment"; at += 1
        elif byte == b'"': state = "string"
        elif byte == b"'": state = "character"
        elif byte == b"{": depth += 1
        elif byte == b"}":
            depth -= 1
            if not depth:
                end = at + 1
                if data[end:end + 1] == b";": end += 1
                return start, end
        at += 1
    raise ValueError("Unterminated production body")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = [SOURCE, "tests/renodx_allocation23.cpp.in", "tests/test_renodx_allocation23.py",
             "third_party/mochizuki/windows/src/core/nr_vram_tag.hpp",
             "external/vulkan/include/vulkan/vulkan_core.h", "external/vulkan/include/vulkan/vk_platform.h"]
    inputs = {name: (repo / name).read_bytes() for name in paths}
    generated, source = inputs[paths[1]], inputs[SOURCE]
    extractions = []
    for key, marker in [
        (b"@CHECK@", b"void check(VkResult r, const char* what)"),
        (b"@IMAGE@", b"struct Image {"),
        (b"@MAKE_IMAGE@", b"    Image make_image(uint32_t w, uint32_t h, VkFormat f, VkImageUsageFlags usage)"),
        (b"@ALLOCATE@", b"    VkDeviceMemory allocate(const VkMemoryRequirements& req, const char* what)"),
        (b"@DESTROY@", b"    void destroy(Image& im)"),
    ]:
        start, end = span(source, marker)
        exact = source[start:end]
        extractions.append(dict(name=key.decode(), source=SOURCE, byte_start=start, byte_end=end,
                                first_line=source[:start].count(b"\n") + 1,
                                last_line=source[:end].count(b"\n") + 1,
                                bytes=len(exact), sha256=sha(exact)))
        if generated.count(key) != 1: raise ValueError(f"Missing/ambiguous template token {key!r}")
        generated = generated.replace(key, exact)
    for row in extractions:
        if generated.count(source[row["byte_start"]:row["byte_end"]]) != 1:
            raise ValueError("Production extraction changed")
    cpp, exe = out / "renodx_allocation23.cpp", out / "renodx_allocation23"
    cpp.write_bytes(generated)
    manifest = dict(schema="renodx-allocation23-inputs-1", proof_scope="Actual make_image, allocate, destroy, Image and check bodies; CPU ownership fault-injection",
                    inputs=[dict(path=path, bytes=len(data), sha256=sha(data)) for path, data in inputs.items()],
                    extractions=extractions, generated_sha256=sha(generated),
                    controlled_dependencies=["Vulkan create/bind/destroy API results and exact handle lifetimes are deterministic ledger boundaries",
                                             "Real std::vector<VkImage, FreshAllocator> throws bad_alloc at its growth allocation",
                                             "Each process has one injected failure, then a successful retry on the same owner",
                                             "Test teardown clears only its unsubmitted fresh journal after snapshots; no leaked Vulkan handles are artificially reclaimed"],
                    not_covered=["Real Vulkan GPU or driver", "Entire Stage constructor/destructor rollback", "init_fresh submission/cancellation lifetime", "Image quality, model or NR resolution changes"])
    (out / "input-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    command = [os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror",
               "-Wno-unused-parameter", "-Wno-missing-field-initializers", "-I" + str(repo / "external/vulkan/include"),
               "-I" + str(repo / "third_party/mochizuki/windows/src/core"),
               str(cpp), "-o", str(exe)]
    (out / "compile.json").write_text(json.dumps(command, indent=2) + "\n")
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    if build.returncode:
        print(build.stdout + build.stderr)
        return 2
    # Literal destruction order for successfully created prefixes of this object.
    releases = {
        "none": [], "create": [], "allocate": [("destroy-image", 1)],
        "bind": [("destroy-image", 1), ("free-memory", 2)],
        "view": [("destroy-image", 1), ("free-memory", 2)],
        "fresh": [("destroy-view", 3), ("destroy-image", 1), ("free-memory", 2)],
        "no-memory-type": [("destroy-image", 1)],
    }
    results = []
    for case, cleanup in releases.items():
        run = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=10)
        errors = []
        try: observed = json.loads(run.stdout)
        except ValueError: observed = {}; errors.append("not a single JSON receipt")
        expected = dict(case=case, exception_type="" if case == "none" else "bad_alloc" if case == "fresh" else "runtime_error",
                        fault_consumed=case != "none", returned_valid=case == "none",
                        first_alive=[1, 2, 3] if case == "none" else [], first_fresh=[1] if case == "none" else [],
                        image_zero_after_cleanup=True, retry_ok=True, final_alive=[], violations=[], second_cleanup=[])
        if run.returncode: errors.append(f"exit {run.returncode}")
        for key, want in expected.items():
            if key not in observed or observed[key] != want:
                errors.append(f"{key}: expected {want!r}, got {observed.get(key)!r}")
        first_release = [(event["name"], event["object"]) for event in observed.get("first_events", [])
                         if event["name"] in ("destroy-view", "destroy-image", "free-memory")]
        if first_release != cleanup: errors.append(f"rollback order: expected {cleanup!r}, got {first_release!r}")
        caller = [(event["name"], event["object"]) for event in observed.get("caller_cleanup", [])]
        want_caller = [("destroy-view", 3), ("destroy-image", 1), ("free-memory", 2)] if case == "none" else []
        if caller != want_caller: errors.append(f"caller cleanup: expected {want_caller!r}, got {caller!r}")
        results.append(dict(case=case, passed=not errors, exit=run.returncode, expected=expected,
                            expected_rollback=cleanup, observed=observed, errors=errors, stdout=run.stdout, stderr=run.stderr))
        print(("PASS " if not errors else "FAIL ") + case)
        for error in errors: print("  " + error)
    receipt = dict(schema="renodx-allocation23-results-1", generated_sha256=sha(generated), executable_sha256=sha(exe.read_bytes()),
                   cases=results, passed=sum(row["passed"] for row in results), total=len(results))
    (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{receipt['passed']}/{receipt['total']} RenoDX allocation cases passed")
    return 0 if receipt["passed"] == receipt["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
