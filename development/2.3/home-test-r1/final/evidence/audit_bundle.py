#!/usr/bin/env python3
"""Independent final-kit audit; never extracts or executes product/game binaries."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import zipfile

PRODUCT_SHA = "e29512ca57df84f9009cb69aec5b9966ca8fec56a1d0af4e9c4afcdbd19dd509"
PRODUCT_COMMIT = "a0674f5098cbf20cd5b397abcad5d9c543c1c973"
PRODUCT_PREFIX = "Lemmylevni-2.3.0-final/"
KIT_PREFIX = "Lemmylevni-2.3-Ev-Test-Paketi-r1/"
EXPECTED_HELPERS = {
    "Ev-Test.Core.ps1": "9aa69ef424c4332d4cce4a62794dc445b7718899a8d305fc36317246fd837d80",
    "Ev-Test.ps1": "0e0ffe9d68780c0dc3a46889a0900e9667d1355dfe21ec66aca7748ab05aa731",
    "test_home_test.ps1": "7e7d40413cb17c482dce2e4006be2b0c93951f6e1909a355cb1b1ec0efc9f597",
}


def digest_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_members(archive):
    seen = set()
    result = {}
    for entry in archive.infolist():
        name = entry.filename
        assert name and not name.startswith("/") and "\\" not in name and ":" not in name
        assert not any(ord(c) < 32 for c in name)
        assert all(p not in ("", ".", "..") and not p.endswith((".", " ")) for p in name.split("/"))
        assert not entry.is_dir() and not entry.flag_bits & 1
        assert not stat.S_ISLNK(entry.external_attr >> 16)
        assert name.casefold() not in seen, name
        seen.add(name.casefold())
        result[name] = entry
    return result


def read_digest(archive, entry):
    with archive.open(entry) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git_blob(repo, commit, path):
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=repo,
                          check=True, capture_output=True).stdout


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--product", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    assert digest_file(args.product) == PRODUCT_SHA
    checked = []
    sources = []
    with zipfile.ZipFile(args.product) as product, zipfile.ZipFile(args.zip) as kit:
        original = checked_members(product)
        members = checked_members(kit)
        assert len(original) == 2208
        assert all(name.startswith(PRODUCT_PREFIX) for name in original)
        assert all(name.startswith(KIT_PREFIX) for name in members)
        assert product.read(PRODUCT_PREFIX + "SOURCE_REVISION.txt").decode().strip() == PRODUCT_COMMIT
        manifest_name = KIT_PREFIX + "EV-TEST-MANIFEST.json"
        manifest = json.loads(kit.read(manifest_name))
        assert manifest["schema"] == 1
        assert manifest["runtime_source"] == PRODUCT_COMMIT
        assert manifest["runtime_version"] == "2.3.0"
        assert manifest["original_product_zip_sha256"] == PRODUCT_SHA
        assert manifest["original_product_files"] == 2208
        assert manifest["sealed_product_unchanged"] is True
        assert manifest["physical_gpu_tested"] is False
        assert manifest["stable_release_accepted"] is False
        helper_source = manifest["helper_source"]
        assert re.fullmatch("[a-f0-9]{40}", helper_source)
        listed = {}
        for record in manifest["files"]:
            assert record["path"] not in listed
            assert re.fullmatch("[a-f0-9]{64}", record["sha256"])
            listed[record["path"]] = record
        assert set(members) == {KIT_PREFIX + path for path in listed} | {manifest_name}
        for relative, record in listed.items():
            entry = members[KIT_PREFIX + relative]
            assert entry.file_size == record["bytes"], relative
            assert read_digest(kit, entry) == record["sha256"], relative
            checked.append(relative)
        product_targets = {KIT_PREFIX + "Kurulum/" + name[len(PRODUCT_PREFIX):] for name in original}
        assert product_targets == {name for name in members if name.startswith(KIT_PREFIX + "Kurulum/")}
        compared_bytes = 0
        for original_name, entry in original.items():
            target_name = KIT_PREFIX + "Kurulum/" + original_name[len(PRODUCT_PREFIX):]
            assert entry.file_size == members[target_name].file_size, original_name
            with product.open(entry) as left, kit.open(target_name) as right:
                while True:
                    a = left.read(1048576)
                    b = right.read(1048576)
                    assert a == b, original_name
                    if not a:
                        break
                    compared_bytes += len(a)
        for name, expected in EXPECTED_HELPERS.items():
            actual = kit.read(KIT_PREFIX + "Araclar/" + name)
            assert hashlib.sha256(actual).hexdigest() == expected
            source_path = "packaging/v23/home_test/" + name
            assert actual == git_blob(args.repo, helper_source, source_path)
            sources.append(dict(archive_path="Araclar/" + name, source_path=source_path,
                                sha256=expected, helper_commit_matched=True))
        source_map = {
            "ONCE-BUNU-OKU.txt": "packaging/v23/home_test/ONCE-BUNU-OKU.txt",
            "EV-TEST-PLANI.md": "packaging/v23/home_test/EV-TEST-PLANI.md",
            "Kaynak/build_home_test.py": "packaging/v23/home_test/build_home_test.py",
            "Kaynak/test_bundle.py": "packaging/v23/home_test/test_bundle.py",
            "Kaynak/2026-11-22-home-test-kit-design.md": "docs/superpowers/specs/2026-11-22-home-test-kit-design.md",
            "Kaynak/2026-11-22-home-test-kit.md": "docs/superpowers/plans/2026-11-22-home-test-kit.md",
        }
        for archived, source_path in source_map.items():
            content = kit.read(KIT_PREFIX + archived)
            assert content == git_blob(args.repo, helper_source, source_path), source_path
            sources.append(dict(archive_path=archived, source_path=source_path,
                                sha256=hashlib.sha256(content).hexdigest(), helper_commit_matched=True))
        launchers = {
            "KUR.bat": '@echo off\nchcp 65001 >nul\ncall "%~dp0Kurulum\\KUR.bat" %*\nexit /b %errorlevel%\n',
            "TEST-OTURUMU.bat": '@echo off\nchcp 65001 >nul\npowershell.exe -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0Araclar\\Ev-Test.ps1" %*\nset "_lemmy_test_rc=%errorlevel%"\nif not "%_lemmy_test_rc%"=="0" pause\nexit /b %_lemmy_test_rc%\n',
        }
        for name, content in launchers.items():
            assert kit.read(KIT_PREFIX + name) == content.replace("\n", "\r\n").encode("ascii"), name
        assert product.testzip() is None
        assert kit.testzip() is None
        docs = {name: kit.read(KIT_PREFIX + name).decode("utf-8-sig") for name in ("EV-TEST-PLANI.md", "ONCE-BUNU-OKU.txt")}
    receipt = dict(schema=1, passed=True, archive=args.zip.name, archive_bytes=args.zip.stat().st_size,
                   archive_sha256=digest_file(args.zip), runtime_source=PRODUCT_COMMIT,
                   helper_source=helper_source, original_product_zip_sha256=PRODUCT_SHA,
                   product_members_byte_identical=2208, product_bytes_compared=compared_bytes,
                   manifest_members_hash_verified=len(checked), total_archive_members=len(members),
                   both_zip_crc_passed=True, launchers_exact=True, source_bindings=sources,
                   behavior_suites_rerun=False, physical_gpu_tested=False, stable_release_accepted=False,
                   docs_require_manual_scope_review=True)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "archive-audit.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    for name, text in docs.items():
        (args.out / ("reviewed-" + name)).write_text(text, encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
