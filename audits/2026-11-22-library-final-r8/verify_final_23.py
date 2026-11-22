#!/usr/bin/env python3
"""Read-only, independent audit of the actual ChatGPT Library 2.3.0 delivery.

Does not execute product binaries, installer, Windows/GPU tests, or private NeuralHub assets.
Run from directory containing the six delivered files:
    python3 verify_final_23.py > ACTUAL-LIBRARY-RECEIPT.json
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parent
FILES = {
    'Lemmylevni-2.3.0-final.zip': ('e29512ca57df84f9009cb69aec5b9966ca8fec56a1d0af4e9c4afcdbd19dd509', 347284719, 2208),
    'Lemmylevni-2.3.0-final-Kaynak.zip': ('1792435d89162a7b0ee1f257f6797d95d1e0004598a81ab1852747b2650b6bfb', 476540506, 8754),
    'Lemmylevni-2.3.0-Test-Kanitlari.zip': ('6f8e38eab99bfc72741f6c08fe372a158744373860bcadbf21e3b9b315b0c0a6', 67731254, 5149),
    'Lemmylevni-2.3.0-Surum-ve-Test-Raporu.md': ('721c0a8c3fcbedbb75e07ee56b7e2bd2880b89438aeec0a48f64fbeaf1fccba2', 19192, None),
    'Lemmylevni-2.3.0-RELEASE-MANIFEST.json': ('698c160f0ce129615c7e473726ee3ba45c3022d8c15e6818b791914e4d618608', 6083, None),
}
ZIP_NAMES = tuple(k for k in FILES if k.endswith('.zip'))
SRCNAME = 'Lemmylevni-2.3.0-final-Kaynak.zip'
SOURCE_PREFIX = 'Lemmylevni-2.3.0-final-Kaynak/source/'
REV = 'a0674f5098cbf20cd5b397abcad5d9c543c1c973'
TREE = '8ff26438bf84fba914c7d16badcead78c9de30eb'


def ensure(value, reason):
    if not value:
        raise AssertionError(reason)


def sha_file(file):
    digest = hashlib.sha256()
    with file.open('rb') as reader:
        for chunk in iter(lambda: reader.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def valid_member(name):
    pieces = name.rstrip('/').split('/')
    return bool(name) and not name.startswith('/') and all(p not in ('', '.', '..') and not p.endswith((' ', '.')) and
        not re.search(r'[\x00-\x1f\\:*?"<>|]', p) for p in pieces)


def inspect_zip(name, members):
    z = zipfile.ZipFile(ROOT / name)
    infos = z.infolist()
    ensure(len(infos) == members, f'{name}: wrong member count')
    unique = set()
    folded = {}
    for i in infos:
        n = i.filename
        ensure(valid_member(n), f'{name}: unsafe path {n!r}')
        ensure(n not in unique, f'{name}: duplicate path {n!r}')
        unique.add(n)
        # Cross-platform case/Unicode collision checks exclude directory prefix markers.
        f = unicodedata.normalize('NFC', n.rstrip('/')).casefold()
        ensure(f not in folded or folded[f].rstrip('/') == n.rstrip('/'), f'{name}: case collision')
        folded[f] = n
        mode = i.external_attr >> 16
        ensure((mode & 0o170000) != 0o120000, f'{name}: live symlink {n}')
        ensure(not (i.flag_bits & 1), f'{name}: encrypted content')
    bad = z.testzip()  # Decompress and validate every member's CRC, not just central-directory metadata.
    ensure(bad is None, f'{name}: CRC mismatch in {bad}')
    return z, {'members': len(infos), 'crc_verified_all': True, 'duplicate_paths': 0,
               'unsafe_paths': 0, 'case_collisions': 0, 'live_symlinks': 0}


def main():
    meta = json.loads((ROOT / 'Lemmylevni-2.3.0-RELEASE-MANIFEST.json').read_bytes())
    ensure(meta['source_revision'] == REV and meta['source_tree'] == TREE, 'release source identity mismatch')
    ensure(meta['acceptance_limits']['stable_release_accepted'] is False, 'stable acceptance changed')
    ensure(meta['acceptance_limits']['physical_RX9070XT_executed'] is False, 'physical test claim changed')
    ensure(meta['acceptance_limits']['private_Daniel_model_executed'] is False, 'model execution claim changed')
    hash_list = {}
    for row in (ROOT / 'SHA256SUMS(20261122-162923).txt').read_text('utf-8').splitlines():
        digest, name = row.split('  ', 1)
        ensure(re.fullmatch('[0-9a-f]{64}', digest) is not None and name not in hash_list, 'bad SHA256SUMS row')
        hash_list[name] = digest
    ensure(set(hash_list) == set(FILES), 'SHA256SUMS delivered set mismatch')
    ensure({x['name']: (x['sha256'], x['bytes']) for x in meta['artifacts']} ==
           {k: (v[0], v[1]) for k,v in FILES.items() if k in {x['name'] for x in meta['artifacts']}},
           'manifest artifact entries mismatch')
    ensure(all(hash_list[k] == v[0] for k,v in FILES.items()), 'SHA256SUMS content mismatch')
    measured = {}
    for name, (expected_sha, expected_size, expected_members) in FILES.items():
        path = ROOT / name
        ensure(path.is_file() and path.stat().st_size == expected_size, f'wrong byte count: {name}')
        actual_hash = sha_file(path)
        ensure(actual_hash == expected_sha, f'wrong SHA256: {name}')
        measured[name] = {'bytes': expected_size, 'sha256': actual_hash}
    zips = {}
    for name in ZIP_NAMES:
        z, row = inspect_zip(name, FILES[name][2])
        zips[name] = row
        if name == SRCNAME:
            source_zip = z
        else:
            z.close()
    identity = json.loads(source_zip.read('Lemmylevni-2.3.0-final-Kaynak/SOURCE-IDENTITY.json'))
    source_manifest_bytes = source_zip.read(SOURCE_PREFIX + 'SOURCE-SHA256.json')
    source_manifest = json.loads(source_manifest_bytes)
    ensure(identity['revision'] == source_manifest['revision'] == REV and identity['tree'] == TREE,
           'source identity and manifest mismatch')
    ensure(identity['source_file_count'] == len(source_manifest['files']) == 8748, 'source file count mismatch')
    ensure(identity['source_manifest_sha256'] == hashlib.sha256(source_manifest_bytes).hexdigest(),
           'embedded SOURCE-SHA256.json hash mismatch')
    # Release-manifest field currently equals the *snapshot digest*, not raw SOURCE-SHA256.json.
    # Both values are valid hashes but describe different objects; preserve a discrepancy.
    semantic_mismatch = (meta['source_manifest_sha256'] != identity['source_manifest_sha256'] and
                         meta['source_manifest_sha256'] == identity['snapshot_digest'])
    ensure(semantic_mismatch, 'unexpected release source_manifest_sha256 mapping: re-review')
    marker = source_zip.read(SOURCE_PREFIX + 'SOURCE_REVISION.txt')
    ensure(marker == (REV + '\n').encode('utf-8') and hashlib.sha256(marker).hexdigest() == identity['source_revision_marker_sha256'],
           'source revision marker mismatch')
    checked = set()
    for item in source_manifest['files']:
        n = item['path']
        ensure(n not in checked, 'duplicate manifest path ' + n)
        checked.add(n)
        f = source_zip.getinfo(SOURCE_PREFIX + n)
        ensure(f.file_size == item['bytes'], 'source byte count mismatch: ' + n)
        digest = hashlib.sha256(source_zip.read(f)).hexdigest()
        ensure(digest == item['sha256'], 'source content mismatch: ' + n)
    ensure(len(checked) == 8748, 'source inventory mismatch')
    # The zip adds a marker and a manifest; no executable product runtime check is implied.
    source_zip.close()
    print(json.dumps({'schema': 1, 'audit': 'independent library delivery bytes and ZIP integrity',
                      'source_revision': REV, 'source_tree': TREE, 'verified': True,
                      'delivered_hashes': measured, 'zip_checks': zips,
                      'source_manifest_entries_verified': len(checked),
                      'source_manifest_file_sha256': identity['source_manifest_sha256'],
                      'release_manifest_source_manifest_sha256': meta['source_manifest_sha256'],
                      'snapshot_digest': identity['snapshot_digest'],
                      'discrepancies': [{
                          'code': 'RELEASE_SOURCE_MANIFEST_SHA256_POINTS_TO_SNAPSHOT_DIGEST',
                          'observation': 'Release manifest source_manifest_sha256 matches SOURCE-IDENTITY.snapshot_digest, not the SHA-256 of source/SOURCE-SHA256.json',
                          'does_not_invalidate_delivered_archive_hashes': True,
                          'needs_metadata_clarification': True
                      }],
                      'negative_or_gpu_tests_rerun': False,
                      'full_installer_or_windows_executed': False,
                      'physical_gpu_or_private_model_executed': False,
                      'stable_release_accepted': False}, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'LIBRARY-AUDIT-FAILED: {type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(1)
