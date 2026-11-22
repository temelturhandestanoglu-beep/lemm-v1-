#!/usr/bin/env python3
"""Run the 34-case PowerShell installer matrix for the 2.3.1 final."""
import argparse
import importlib.util
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
BASE20_REVISION = "1005060dda55b2422bcc6be60dca8e52fd9b04e8"
BASE20_PINS = {
    "installer/release-manifest.json": "788f45368f9926146e5adc37bf7d6fb4d60ff3eb1a2e29b6aed331a77debf9ac",
    "installer/critical-files.txt": "875f664475e05220b7443f50db7b639f558d06193a5fea1e2e73f095fba765a7",
}
BASE21_REVISION = "49b8f907420b9a9226ffa72c8ba481f60d01c7e3"
BASE21_PINS = {
    "installer/release-manifest.json": "8f6743561ddfa33401bf720d8af6e4475846534b8f537b759be485dec77f2f5c",
    "installer/critical-files.txt": "f0d0a2524eebe3611e7fc5123948a621a37633297576e333c98749e99c2f5deb",
}
BASE22_REVISION = "ed158614d479f67b24c8f9bcde73ad9cef3f46fd"
BASE22_PINS = {
    "installer/release-manifest.json": "bf76a2fdd61a55a2f225b42043994146139f54a42f552bd3a558dfc6eee5b69b",
    "installer/critical-files.txt": "0ccce0e64bd78d92f9c0e54cff1b413bc900aab9bf70b408ed8c7ea8de1eb4aa",
}

BASE23_REVISION = "a0674f5098cbf20cd5b397abcad5d9c543c1c973"
BASE23_PINS = {
    "installer/release-manifest.json": "78b5bc73ee98e522fb8d1a4f55e8ba29a9111259b4841e751608f85f3a7fe892",
    "installer/critical-files.txt": "0c3e9892c48520b4f168c2b9d96cf5852ed65d3c462b68bc423332c056f04026",
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load("release231_install_preflight", HERE / "build.py")
sha, require = builder.sha, builder.require


def verify_base20(baseline):
    for relative, expected in BASE20_PINS.items():
        target = baseline / relative
        require(target.is_file() and not target.is_symlink() and sha(target) == expected,
                "2.0.0 upgrade baseline identity differs: " + relative)
    manifest = builder.legacy.verify_seal(baseline)
    require(manifest["version"] == "2.0.0" and manifest["release_build"] == "candidate.1"
            and manifest["source_revision"] == BASE20_REVISION and manifest["package_kind"] == "full",
            "2.0.0 upgrade baseline release differs")


def verify_base21(baseline):
    for relative, expected in BASE21_PINS.items():
        target = baseline / relative
        require(target.is_file() and not target.is_symlink() and sha(target) == expected,
                "2.1.0 upgrade baseline identity differs: " + relative)
    manifest = builder.legacy.verify_seal(baseline)
    require(manifest["version"] == "2.1.0" and manifest["release_build"] == "recovery.1"
            and manifest["source_revision"] == BASE21_REVISION and manifest["package_kind"] == "full",
            "2.1.0 upgrade baseline release differs")


def verify_preserved_anr(package, baseline, lock):
    rows = lock["files"] + lock["notices"]
    require(lock["artifact"]["version"] == "V.B20" and len(lock["files"]) == 30 and len(lock["notices"]) == 2
            and len({row["destination"].casefold() for row in rows}) == 32,
            "Whole B20 provider set is required")
    for root in (package, baseline):
        for row in rows:
            path = root / "bundled" / builder.common.safe_relative(row["destination"])
            require(path.is_file() and not path.is_symlink() and path.stat().st_size == row["bytes"]
                    and sha(path) == row["sha256"], "ANR B20 file changed or missing: " + str(path))
    return dict(version="V.B20", files=32, previous_version="V.B20", new_runtime_files=30,
                added_runtime_files=0, whole_set_verified=True)


def verify_base22(baseline):
    for relative, expected in BASE22_PINS.items():
        target = baseline / relative
        require(target.is_file() and not target.is_symlink() and sha(target) == expected,
                "2.2.0 candidate.4 upgrade baseline identity differs: " + relative)
    manifest = builder.legacy.verify_seal(baseline)
    require(manifest["version"] == "2.2.0" and manifest["release_build"] == "candidate.4"
            and manifest["source_revision"] == BASE22_REVISION and manifest["package_kind"] == "full",
            "2.2.0 candidate.4 upgrade baseline release differs")


def verify_base23(baseline):
    for relative, expected in BASE23_PINS.items():
        target = baseline / relative
        require(target.is_file() and not target.is_symlink() and sha(target) == expected,
                "2.3.0 final upgrade baseline identity differs: " + relative)
    manifest = builder.legacy.verify_seal(baseline)
    require(manifest["version"] == "2.3.0" and manifest["release_build"] == "final"
            and manifest["source_revision"] == BASE23_REVISION and manifest["package_kind"] == "full",
            "2.3.0 final upgrade baseline release differs")


def verify_upgrade23(package, baseline, lock):
    verify_base23(baseline)
    record = verify_preserved_anr(package, baseline, lock)
    require(sha(package / "opennr/OptiScaler.dll") != sha(baseline / "opennr/OptiScaler.dll"),
            "2.3.1 upgrade must carry a newly built core")
    record.update(baseline_release_build="final", release_build=builder.RELEASE_BUILD,
                  baseline_source_revision=BASE23_REVISION, same_version_core_changed=False, core_changed=True)
    return record


def main():
    options = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    options.add_argument("--base-version", choices=("1.6.4", "2.0.0", "2.1.0", "2.2.0", "2.3.0"), default="2.3.0")
    options.add_argument("--repo", type=Path, default=builder.ROOT)
    args, remaining = options.parse_known_args()
    matrix = load("release231_installer_matrix", HERE.parent / "v20/test_install.py")
    matrix.__doc__ = (__doc__ + " Use --repo to select the independently verified frozen Git source "
                      "(defaults to the builder checkout) and --base-version for a pinned 1.6.4, 2.0.0, 2.1.0, 2.2.0 candidate.4 or 2.3.0 final baseline.")
    verify_b18_update = matrix.verify_updated_anr

    def verify_inputs(package, baseline, lock):
        builder.verify_package(package, builder.frozen_source_snapshot(args.repo), lock)
        if args.base_version == "2.3.0":
            record = verify_upgrade23(package, baseline, lock)
        elif args.base_version == "2.2.0":
            verify_base22(baseline)
            record = verify_preserved_anr(package, baseline, lock)
            require(builder.sha(package / "opennr/OptiScaler.dll") != builder.sha(baseline / "opennr/OptiScaler.dll"),
                    "2.3.1 upgrade must carry a newly built core")
            record.update(baseline_release_build="candidate.4", release_build=builder.RELEASE_BUILD,
                          baseline_source_revision=BASE22_REVISION, same_version_core_changed=False, core_changed=True)
        elif args.base_version == "2.1.0":
            verify_base21(baseline)
            record = verify_preserved_anr(package, baseline, lock)
        elif args.base_version == "2.0.0":
            verify_base20(baseline)
            record = verify_preserved_anr(package, baseline, lock)
        else:
            builder.verify_base(baseline)
            record = verify_b18_update(package, baseline, lock)
        return dict(record, baseline_product_version=args.base_version,
                    baseline_manifest_sha256=sha(baseline / "installer/release-manifest.json"))

    matrix.verify_updated_anr = verify_inputs
    original = sys.argv
    try:
        sys.argv = [original[0], *remaining]
        matrix.main(version=builder.VERSION, base_version=args.base_version)
    finally:
        sys.argv = original


if __name__ == "__main__":
    main()
