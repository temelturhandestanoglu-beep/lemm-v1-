"""Independent release checks: catch an omitted FG1 core or stale install metadata.

This inspects real distribution files; it neither imports the package builder nor
claims that Windows, a game, or an AMD GPU was executed.
"""
import argparse
import hashlib
import json
from pathlib import Path

FG1_SHA = "9610135e29c13b195ac05530c2cfe069b33186c62788176c8767f6f8ba6a6ea5"
FG1_BYTES = 34826240
FG1_REVISION = "02afcfe4e90fbe18c76661a70fbbee15b9338954"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "fg1", "package", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    base, patch, package = args.base, args.fg1, args.package
    records = []

    def run(name, fn):
        try:
            detail = fn()
            records.append({"check": name, "passed": True, "detail": detail})
        except (AssertionError, OSError, ValueError, KeyError, StopIteration) as error:
            records.append({"check": name, "passed": False, "error": str(error)})

    def core_bytes():
        core = package / "opennr/OptiScaler.dll"
        check(core.stat().st_size == FG1_BYTES, "FG1 DLL byte length was not merged")
        check(digest(core) == FG1_SHA, "The installed payload is not the verified FG1 DLL")
        check(core.read_bytes() == (patch / "opennr/OptiScaler.dll").read_bytes(),
              "FG1 DLL was rewritten while changing the package version")
        return {"sha256": digest(core), "bytes": core.stat().st_size}

    def metadata():
        build = read(package / "BUILD-INFO.json")
        payload = read(package / "installer/h024/payload.json")
        catalog = read(package / "installer/components.json")
        for item in (build, payload):
            check(item["product_version"] == "1.4.6", "The bundle is not identified as 1.4.6")
            check(item["host_sha256"] == FG1_SHA, "Host hash still describes the old core")
            check(item["binary_source_revision"] == FG1_REVISION, "FG1 binary provenance changed")
            check(item["optiscaler_build"]["sha256"] == FG1_SHA, "Build receipt describes another DLL")
            check(item["effective_source_identity"]["binary_source_revision"] == FG1_REVISION,
                  "Effective binary identity is stale")
            check(item["windows_gpu_verified"] is False and item["fps_gain_verified"] is False,
                  "A packaging operation claimed an unperformed GPU/performance test")
            check(item["release_146"]["fsr_game_upscale_enabled"] is False,
                  "This package consolidation claimed a new legacy FSR implementation")
            check(item["release_146"]["binary_rebuilt_in_this_release"] is False,
                  "Unchanged FG1 bytes were described as newly compiled")
        check(build["source_revision"] == payload["source_revision"] == catalog["source_revision"],
              "x86 helper validation will reject mismatched source identities")
        check(build["helper_host"] == payload["helper_host"], "Helper host provenance disagrees")
        return {"source_revision": build["source_revision"], "binary_source_revision": FG1_REVISION}

    def components():
        old = read(base / "installer/components.json")
        new = read(package / "installer/components.json")
        check([c["id"] for c in old["components"]] == [c["id"] for c in new["components"]],
              "A component was silently added or removed")
        for before, after in zip(old["components"], new["components"]):
            if before["id"] != "core":
                check(before == after, "Unrelated component changed: " + before["id"])
                continue
            check(after["version"] == "1.4.5-fg1", "The retained FG1 core lost its component identity")
            check(after["abi"] == before["abi"] and after["requires"] == before["requires"],
                  "Core ABI or dependency contract changed during repackaging")
            check(len(before["files"]) == len(after["files"]), "Core dependency files changed")
            for previous, current in zip(before["files"], after["files"]):
                if previous["path"] == "@host":
                    expected = dict(previous, sha256=FG1_SHA, bytes=FG1_BYTES)
                    check(current == expected, "Core host file record does not match FG1")
                else:
                    check(previous == current, "Unrelated core dependency was modified")
        return {"components": len(new["components"]), "unchanged_noncore": len(new["components"]) - 1}

    def installed_files():
        count = 0
        for component in read(package / "installer/components.json")["components"]:
            for record in component["files"]:
                source = package / record["source"]
                check(source.stat().st_size == record["bytes"], "Component byte count: " + record["source"])
                check(digest(source) == record["sha256"], "Component hash mismatch: " + record["source"])
                count += 1
        return {"component_file_records": count}

    def runtime_preserved():
        def rows(root):
            return [line for line in (root / "installer/runtime-files.txt").read_text(encoding="utf-8-sig").splitlines()
                    if line and not line.startswith("#")]
        check(rows(base) == rows(package), "The inherited runtime map changed")
        for line in rows(package):
            _, expected, relative = line.split("\t")
            check(digest(package / relative) == expected, "Runtime mapping mismatch: " + relative)
        return {"runtime_rows": len(rows(package))}

    def preserve_runtime():
        count = 0
        for name in ("compat-assets", "compat-model-tools", "normal", "mfg", "opennr"):
            for previous in (base / name).rglob("*"):
                if not previous.is_file():
                    continue
                relative = previous.relative_to(base)
                if relative.as_posix() == "opennr/OptiScaler.dll":
                    continue
                check(digest(previous) == digest(package / relative), "Inherited runtime changed: " + str(relative))
                count += 1
        return {"unchanged_payload_files": count}

    def history():
        pairs = [
            (base / "BUILD-INFO.json", package / "Kanitlar/Tarihsel-1.4.5/BUILD-INFO.json"),
            (base / "TEST-SONUCLARI.json", package / "Kanitlar/Tarihsel-1.4.5/TEST-SONUCLARI.json"),
            (patch / "patch.json", package / "Kanitlar/Tarihsel-FG1/patch.json"),
            (patch / "Kanitlar/build-result.json", package / "Kanitlar/Tarihsel-FG1/build-result.json"),
            (patch / "Kanitlar/DERLEME-KAPSAMI.json", package / "Kanitlar/Tarihsel-FG1/DERLEME-KAPSAMI.json"),
        ]
        for before, after in pairs:
            check(digest(before) == digest(after), "Historical build/test evidence was relabeled or lost")
        result = read(package / "TEST-SONUCLARI.json")
        check(result["version"] == "1.4.6", "Current test result still belongs to an older release")
        check(result["windows_executed"] is False and result["gpu_executed"] is False,
              "Unperformed execution was claimed")
        return {"preserved_evidence_files": len(pairs)}

    def integrity():
        rows = {}
        for line in (package / "installer/critical-files.txt").read_text(encoding="utf-8-sig").splitlines():
            if not line or line.startswith("#"):
                continue
            expected, relative = line.split("\t")
            check(relative not in rows, "Duplicate critical file: " + relative)
            check(digest(package / relative) == expected, "Stale critical hash: " + relative)
            rows[relative] = expected
        actual = {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()}
        check(set(rows) == actual - {"installer/critical-files.txt"}, "Critical manifest does not cover the complete release")
        return {"critical_files": len(rows), "total_files": len(actual)}

    for name, fn in [("verified_fg1_payload", core_bytes), ("installer_metadata_consistency", metadata),
                     ("component_contract_preservation", components), ("component_file_identity", installed_files),
                     ("runtime_map_preservation", runtime_preserved), ("unchanged_runtime_payload", preserve_runtime),
                     ("historical_evidence_preservation", history), ("whole_package_integrity", integrity)]:
        run(name, fn)
    result = {"version": "1.4.6", "passed": all(row["passed"] for row in records),
              "checks": records, "windows_executed": False, "gpu_executed": False,
              "game_executed": False, "scope": "Independent checks of the real assembled distribution and its provenance."}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
