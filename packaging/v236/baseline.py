"""Read-only identity and extraction gates for the delivered 2.3.1 full package."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import shutil
import stat
import unicodedata
import zipfile


HERE = Path(__file__).resolve().parent
VERSION, RELEASE_BUILD = '2.3.1', 'final'
REVISION = '53b9e562554b82da8e551e7a71b0ae05b99b976a'
ARCHIVE_BYTES = 347284192
ARCHIVE_SHA256 = 'e64bfb5a10e6c6c5aae0b528ce7d4463093fa1a7b6ef02eda9e31f9fdc7d4dde'
MANIFEST_SHA256 = 'd6084cef341b0acf5eed53dae94f16fc68af9086bb58fc983d966ac82dd43bbf'
CRITICAL_SHA256 = '864f3b9584bee85687e78a5d7475e9ab023eb32e2880cae25f85d3d6b495ea44'
FILE_COUNT = 2212
CONTENT_BYTES = 628032892
PREFIX = 'Lemmylevni-2.3.1-final'
MANIFEST = 'installer/release-manifest.json'
CRITICAL = 'installer/critical-files.txt'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# This instance is private. Its historical assembly/migration entry points are
# never called; the existing PE/export and complete seal checks are reused.
contracts = load('release236_baseline_contracts', HERE.parent / 'v231/build.py')
common = contracts.common
require, sha, read = common.require, common.sha, common.read


def record():
    return dict(version=VERSION, release_build=RELEASE_BUILD, source_revision=REVISION,
                package_sha256=ARCHIVE_SHA256, package_bytes=ARCHIVE_BYTES,
                manifest_sha256=MANIFEST_SHA256, critical_sha256=CRITICAL_SHA256)


def verify_pins(root):
    require(root.is_dir() and not root.is_symlink(), 'linked or missing baseline root')
    for relative, expected, label in ((MANIFEST, MANIFEST_SHA256, 'manifest'),
                                      (CRITICAL, CRITICAL_SHA256, 'critical')):
        path = root / relative
        require(path.is_file() and not path.is_symlink() and sha(path) == expected,
                '2.3.1 baseline ' + label + ' identity differs')
    manifest = read(root / MANIFEST)
    require(manifest.get('version') == VERSION and manifest.get('release_build') == RELEASE_BUILD
            and manifest.get('source_revision') == REVISION and manifest.get('package_kind') == 'full',
            '2.3.1 baseline release identity differs')
    return manifest


def verify_tree(root):
    root = Path(root)
    verify_pins(root)
    manifest = contracts.legacy.verify_seal(root)
    info = read(root / 'BUILD-INFO.json')
    payload = read(root / 'installer/h024/payload.json')
    catalog = read(root / 'installer/components.json')
    require(json.dumps(info, sort_keys=True) == json.dumps(payload, sort_keys=True),
            '2.3.1 baseline installer payload differs')
    require(info.get('product_version') == VERSION and info.get('release_build') == RELEASE_BUILD
            and info.get('source_revision') == info.get('binary_source_revision')
            == catalog.get('source_revision') == REVISION
            and (root / 'SOURCE_REVISION.txt').read_bytes() == (REVISION + '\n').encode('ascii'),
            '2.3.1 baseline release source differs')
    return manifest


def inventory(root, manifest):
    rows = {row['path']: copy.deepcopy(row) for row in manifest['files']}
    for relative in (MANIFEST, CRITICAL):
        rows[relative] = dict(path=relative, **common.file_identity(root / relative))
    return rows


def extract_archive(archive, output):
    """Verify the exact archive before creating a new, portable file tree."""
    archive, output = Path(archive), Path(output)
    common.assert_new_output(output)
    require(archive.is_file() and not archive.is_symlink() and archive.stat().st_size == ARCHIVE_BYTES
            and sha(archive) == ARCHIVE_SHA256, '2.3.1 baseline archive identity differs')
    with zipfile.ZipFile(archive) as stream:
        entries = stream.infolist()
        require(len(entries) == FILE_COUNT and sum(row.file_size for row in entries) == CONTENT_BYTES,
                '2.3.1 baseline archive inventory differs')
        names, portable = set(), {}
        for row in entries:
            path = common.safe_relative(row.filename)
            require(len(path.parts) > 1 and path.parts[0] == PREFIX, '2.3.1 archive root differs')
            mode = stat.S_IFMT(row.external_attr >> 16)
            require(not row.is_dir() and mode in (0, stat.S_IFREG) and not row.flag_bits & 1,
                    '2.3.1 archive member must be a regular unencrypted file')
            require(row.filename not in names, '2.3.1 archive path collision')
            names.add(row.filename)
            for length in range(1, len(path.parts) + 1):
                relative = '/'.join(path.parts[:length])
                key = unicodedata.normalize('NFC', relative).casefold()
                require(portable.setdefault(key, relative) == relative, '2.3.1 archive path collision')
        # No directory or file was written before every member passed preflight.
        output.mkdir(parents=True)
        try:
            for row in entries:
                target = output / row.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                with stream.open(row) as source, target.open('xb') as sink:
                    shutil.copyfileobj(source, sink, 1 << 20)
                require(target.stat().st_size == row.file_size, '2.3.1 extracted size differs')
        except BaseException:
            shutil.rmtree(output)
            raise
    return output / PREFIX
