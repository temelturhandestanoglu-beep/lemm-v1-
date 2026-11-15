"""Assemble the full 1.5.8 Windows installer from the pinned 1.5.7 ZIP and B16 addon."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

from stage_anr import common, stage

VERSION = "1.5.8"
BASE_VERSION = "1.5.7"
BASE_HASH = "37fd07d1a4561fb348e94f75ce0256f72135886e1dfbf2c2c1589f918c8261b7"
HERE = Path(__file__).resolve().parent


def assemble(base_zip, addon, core, tests, output, *, version=VERSION, base_version=BASE_VERSION,
             base_hash=BASE_HASH, notes=HERE / "OKU.md", validation="packaging/v158/test_b16_install.py",
             evidence=()):
    if output.exists() or common.sha(base_zip) != base_hash:
        raise ValueError(f"Choose a fresh output and the released {base_version} ZIP")
    report = common.read(core / "build-result.json")
    revision = report["source_revision"]
    regression = common.read(tests)
    if (regression.get("version") != version or not report.get("passed") or
            regression["source_revision"] != revision or not regression["passed"]
            or not regression["source_unchanged"] or not regression["cases"]
            or not all(case["passed"] for case in regression["cases"])):
        raise ValueError("Regression evidence must match the supplied core")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as workspace:
        scratch = Path(workspace)
        with zipfile.ZipFile(base_zip) as archive:
            archive.extractall(scratch)
        base = scratch / ("Lemmylevni-" + base_version)
        tree = scratch / "release"
        stage(base, addon, tree, core)
        history = tree / "Tarihsel" / base_version
        for path in ("BUILD-INFO.json", "TEST-SONUCLARI.json", f"{base_version}-OKU.md",
                     "installer/release-manifest.json", "installer/components.json"):
            dest = history / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(base / path, dest)
        (tree / f"{base_version}-OKU.md").unlink()
        for name in (f"{version}-OKU.md", "OKU-BENI.md", "KULLANIM.md"):
            shutil.copyfile(notes, tree / name)
        for file in evidence:
            shutil.copyfile(file, tree / file.name)
        for name in ("installer/h024/diagnostics.ps1", "installer/h024/components.ps1",
                     "installer/h024/transaction.ps1", "installer/h024/v156-metadata.ps1",
                     "installer/tr-TR.json", "EK-DOSYALAR/OKU.txt"):
            path = tree / name
            data = path.read_bytes()
            if base_version.encode() not in data:
                raise ValueError("Missing baseline product label: " + name)
            path.write_bytes(data.replace(base_version.encode(), version.encode()))
        (tree / "SOURCE_REVISION.txt").write_text(revision + "\n", encoding="ascii")
        catalog = common.read(tree / "installer/components.json")
        next(c for c in catalog["components"] if c["id"] == "core")["version"] = version
        common.write(tree / "installer/components.json", catalog)
        common.write(tree / "TEST-SONUCLARI.json", regression)
        for name in ("BUILD-INFO.json", "installer/h024/payload.json"):
            info = common.read(tree / name)
            info.pop("development_staging")
            info.update(product="Lemmylevni " + version, product_version=version,
                        # The legacy x86 helper checks base_package_sha256 against its 1.5.6 build.
                        installer_base_package_sha256=base_hash, historical_provenance=f"Tarihsel/{base_version}",
                        test_report_sha256=common.sha(tree / "TEST-SONUCLARI.json"),
                        installer_validation=validation,
                        release_validation={"regression_cases": len(regression["cases"]),
                                            "passed": True, "game_tested": False,
                                            "physical_gpu_tested": False})
            common.write(tree / name, info)
        manifest = common.read(tree / "installer/release-manifest.json")
        runtime = []
        for row in manifest["runtime"]:
            digest = common.sha(tree / row["source"])
            row["sha256"] = digest
            runtime.append("\t".join((row["destination"], digest, row["source"])))
        (tree / "installer/runtime-files.txt").write_text(
            f"# Lemmylevni {version}\n" + "\n".join(runtime) + "\n", encoding="utf-8")
        manifest.update(version=version, package_kind="full", base_package_sha256=base_hash)
        excluded = {"installer/release-manifest.json", "installer/critical-files.txt"}
        files = [(file.relative_to(tree).as_posix(), file) for file in sorted(tree.rglob("*"))
                 if file.is_file()]
        manifest["files"] = [dict(path=name, **common.file_identity(file))
                             for name, file in files if name not in excluded]
        common.write(tree / "installer/release-manifest.json", manifest)
        (tree / "installer/critical-files.txt").write_text(
            "".join(common.sha(file) + "\t" + name + "\n" for name, file in files
                    if name != "installer/critical-files.txt"), encoding="utf-8")
        tree.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("base-zip", "addon", "core", "tests", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    assemble(args.base_zip, args.addon, args.core, args.tests, args.out)
