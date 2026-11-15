#!/usr/bin/env python3
"""Split a verified H024 full package; generate a pinned PowerShell joiner."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

from download_joiner_evidence import powershell_identity, render_joiner, template_snapshot

PART_BYTES = 25 * 1024 * 1024
NAME = "Lemmylevni-H024-Mega-Paket.zip"
EXPECTED_CASES = {
    "basic": {"success", "missing", "corrupt", "wrong-size", "existing-good", "existing-bad",
              "fullhash-bad", "manifest-bad"},
    "edge": {"part-traversal", "part-absolute", "part-duplicate", "part-order", "output-traversal",
             "existing-good-duplicate", "existing-good-parts-total", "version-boolean", "part-symlink",
             "dangling-part-link", "output-symlink", "manifest-symlink"},
}
SUCCESS_CASES = {"success", "existing-good"}



def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def validate_fixture(path, suite, template_sha256, tool):
    # Parse and hash the same report bytes; status alone is not fixture evidence.
    raw = path.read_bytes()
    report = json.loads(raw)
    require(type(report) is dict and type(report.get("schema_version")) is int
            and report["schema_version"] == 2 and report.get("suite") == suite
            and report.get("status") == "passed", f"{suite} fixture schema/suite/status invalid")
    require(report.get("template_sha256") == template_sha256, f"{suite} fixture template SHA256 mismatch")
    require(report.get("powershell_tool") == tool and report.get("powershell") == tool["executable"],
            f"{suite} fixture PowerShell tool identity/version mismatch")
    require(report.get("windows_cmd_executed") is False, f"{suite} fixture execution scope mismatch")
    cases = report.get("cases")
    require(type(cases) is list and all(type(case) is dict and type(case.get("scenario")) is str for case in cases),
            f"{suite} fixture case set invalid")
    names = [case["scenario"] for case in cases]
    require(len(names) == len(EXPECTED_CASES[suite]) and len(set(names)) == len(names)
            and set(names) == EXPECTED_CASES[suite],
            f"{suite} fixture case set must contain exactly {len(EXPECTED_CASES[suite])} unique required cases")
    invariants = ["inputs_unchanged", "temporary_output_cleaned", "output_preserved_or_absent"]
    if suite == "edge":
        invariants.append("protected_target_unchanged")
    for case in cases:
        name = case["scenario"]
        require(case.get("status") == "passed" and case.get("passed") is True,
                f"{suite} fixture case failed: {name}")
        code = case.get("returncode")
        require(type(code) is int and ((code == 0) == (name in SUCCESS_CASES)),
                f"{suite} fixture returncode mismatch: {name}")
        require(all(case.get(key) is True for key in invariants), f"{suite} fixture invariant failed: {name}")
        require(type(case.get("stdout")) is str and type(case.get("stderr")) is str,
                f"{suite} fixture output evidence missing: {name}")
    return {"path": str(path.resolve()), "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "case_count": len(cases)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--fixture-results", type=Path, required=True, help="Current 8-case basic fixture report (schema 2)")
    parser.add_argument("--edge-fixture-results", type=Path, required=True, help="Current 12-case edge fixture report (schema 2)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pwsh", type=Path, required=True)
    args = parser.parse_args()
    source, out = args.zip.resolve(), args.out.resolve()
    verified = json.loads(args.verification.read_text())
    require(verified["status"] == "passed" and verified["whole_zip_crc_checked"]
            and verified["all_members_sha256_verified"], "Whole ZIP verification is required")
    require(source.name == NAME, "Unexpected final ZIP name")
    source_hash = digest(source)
    require(verified["sha256"] == source_hash and verified["bytes"] == source.stat().st_size,
            "ZIP changed after verification")
    template_path = Path(__file__).with_name("Join-H024.ps1.in")
    template = template_snapshot(template_path)
    template_sha256 = hashlib.sha256(template).hexdigest()
    tool = powershell_identity(args.pwsh)
    fixtures = {"basic": validate_fixture(args.fixture_results, "basic", template_sha256, tool),
                "edge": validate_fixture(args.edge_fixture_results, "edge", template_sha256, tool)}
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), "Use a fresh output directory; existing downloads are preserved")
    parts = []
    with source.open("rb") as stream:
        while block := stream.read(PART_BYTES):
            name = "H024.part%03d" % (len(parts) + 1)
            (out / name).write_bytes(block)
            parts.append({"name": name, "bytes": len(block), "sha256": hashlib.sha256(block).hexdigest()})
    manifest = {"version": 1, "source": NAME, "output": NAME, "total_bytes": source.stat().st_size,
                "sha256": source_hash, "part_bytes": PART_BYTES, "parts": parts}
    raw = (json.dumps(manifest, indent=2) + "\n").encode()
    (out / "download-manifest.json").write_bytes(raw)
    manifest_sha256 = hashlib.sha256(raw).hexdigest()
    (out / "Join-H024.ps1").write_bytes(render_joiner(template, manifest_sha256))
    batch = '@echo off\nsetlocal DisableDelayedExpansion\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Join-H024.ps1"\nset "JOIN_RESULT=%ERRORLEVEL%"\necho.\npause\nexit /b %JOIN_RESULT%\n'
    (out / "BIRLESTIR.cmd").write_bytes(batch.replace("\n", "\r\n").encode("ascii"))
    (out / "README.txt").write_text(
        "H024 tam paket / complete package\n\n"
        "Tum H024.part dosyalarini ve birlestirici dosyalarini ayni klasore koyun.\n"
        "BIRLESTIR.cmd dosyasini acin; sonuc ZIP icin tum parcalar ve tam SHA256 dogrulanir.\n"
        "Bu islem kurulum yapmaz. Mevcut farkli ZIP'in uzerine yazmaz.\n\n"
        "Place every H024.part file and the joiner files in one folder.\n"
        "Open BIRLESTIR.cmd. Every part and the complete ZIP are checked before publishing the result.\n"
        "The joiner does not install or download anything and preserves an existing different ZIP.\n")
    before = {p.name: digest(p) for p in out.iterdir() if p.is_file()}
    command = [tool["executable"], "-NoProfile", "-NonInteractive", "-File", str(out / "Join-H024.ps1")]
    run = subprocess.run(command, capture_output=True, text=True)
    joined = out / NAME
    require(run.returncode == 0, "Actual PowerShell join failed: " + run.stdout + run.stderr)
    require(joined.stat().st_size == source.stat().st_size and digest(joined) == source_hash,
            "Actual joined ZIP differs from the delivered ZIP")
    for name, expected in before.items():
        require(digest(out / name) == expected, "Joiner changed an input: " + name)
    # Exercise the final exact payload's idempotent success path too.
    repeat = subprocess.run(command, capture_output=True, text=True)
    require(repeat.returncode == 0 and digest(joined) == source_hash, "Final-payload repeat join failed")
    for name, expected in before.items():
        require(digest(out / name) == expected, "Repeat joiner changed an input: " + name)
    require(digest(template_path) == template_sha256, "Joiner template changed during preparation")
    require(powershell_identity(args.pwsh) == tool, "PowerShell tool changed during preparation")
    for fixture in fixtures.values():
        require(digest(fixture["path"]) == fixture["sha256"], "Fixture report changed during preparation")
    result = {"schema_version": 2, "status": "passed", "parts": len(parts), "part_bytes": PART_BYTES,
              "template_sha256": template_sha256, "joiner_sha256": digest(out / "Join-H024.ps1"),
              "manifest_sha256": manifest_sha256, "powershell_tool": tool,
              "fixture_reports": fixtures, "fixture_case_count": sum(f["case_count"] for f in fixtures.values()),
              "bytes": joined.stat().st_size, "sha256": source_hash,
              "actual_powershell_join_passed": True, "exact_payload_repeat_passed": True,
              "windows_cmd_executed": False, "command": command,
              "stdout": run.stdout, "stderr": run.stderr,
              "repeat_stdout": repeat.stdout, "repeat_stderr": repeat.stderr}
    (out.parent / "download-verification.json").write_text(json.dumps(result, indent=2) + "\n")
    # The original final ZIP is delivered separately; do not upload a redundant joined copy.
    joined.unlink()
    (out / "SHA256SUMS.txt").write_text("".join(
        digest(p) + "  " + p.name + "\n" for p in sorted(out.iterdir()) if p.is_file()))
    print(json.dumps({k: result[k] for k in ("status", "parts", "bytes", "sha256",
                                            "actual_powershell_join_passed", "exact_payload_repeat_passed")}, indent=2))


if __name__ == "__main__":
    main()
