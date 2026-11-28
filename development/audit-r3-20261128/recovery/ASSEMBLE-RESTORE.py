#!/usr/bin/env python3
"""Reconstruct the exact RESTORE-R3.py from connector-readable base64 parts.

No network, credentials, source checkout or external Python packages are used.
Every encoded and decoded part, ordering, offset and final byte identity is
checked before an absent output file is created. Existing files are not replaced.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path

EXPECTED_MANIFEST_SHA256 = '312429bef12ca0169d75e88eac021bdc06e32a1e1b6877d801f7da7b2baf9201'
EXPECTED_BYTES = 5808712
EXPECTED_SHA256 = 'b81872c3c2ba7c9fbbad54caa06a77b5b8766cab45e010e0d2f7acedb4d5bf26'
EXPECTED_PARTS = 30
CHUNK_BYTES = 192 * 1024


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parts-directory', type=Path,
                        default=Path(__file__).resolve().parent / 'restore-r3-parts')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    directory = args.parts_directory
    require(directory.is_dir() and not directory.is_symlink(), 'Parts directory missing or linked')
    require(not args.out.exists() and not args.out.is_symlink(), 'Output must not exist')
    manifest_path = directory / 'PARTS-MANIFEST.json'
    require(manifest_path.is_file() and not manifest_path.is_symlink(), 'Manifest missing or linked')
    require(manifest_path.stat().st_size < 128 * 1024, 'Oversized manifest')
    raw_manifest = manifest_path.read_bytes()
    require(digest(raw_manifest) == EXPECTED_MANIFEST_SHA256, 'Manifest bytes differ from pinned identity')
    manifest = json.loads(raw_manifest)
    require(manifest['schema'] == 1 and manifest['source_file'] == 'RESTORE-R3.py'
            and manifest['source_bytes'] == EXPECTED_BYTES
            and manifest['source_sha256'] == EXPECTED_SHA256
            and manifest['chunk_decoded_bytes'] == CHUNK_BYTES
            and manifest['part_count'] == EXPECTED_PARTS
            and len(manifest['parts']) == EXPECTED_PARTS, 'Manifest contract differs')
    expected_names = {'PARTS-MANIFEST.json'} | {
        f'RESTORE-R3.part-{index:03d}.b64' for index in range(1, EXPECTED_PARTS + 1)}
    require({path.name for path in directory.iterdir()} == expected_names,
            'Parts inventory contains missing or unexpected entries')
    output = bytearray()
    for index, row in enumerate(manifest['parts'], 1):
        name = f'RESTORE-R3.part-{index:03d}.b64'
        require(row['index'] == index and row['name'] == name
                and row['offset'] == len(output), 'Part order/name/offset differs')
        path = directory / name
        require(path.is_file() and not path.is_symlink(), 'Part missing or linked: ' + name)
        require(path.stat().st_size == row['encoded_bytes'], 'Encoded length differs: ' + name)
        encoded = path.read_bytes()
        require(digest(encoded) == row['encoded_sha256'], 'Encoded hash differs: ' + name)
        decoded = base64.b64decode(encoded, validate=True)
        require(len(decoded) == row['decoded_bytes'] and digest(decoded) == row['decoded_sha256'],
                'Decoded part identity differs: ' + name)
        output.extend(decoded)
    require(len(output) == EXPECTED_BYTES and digest(output) == EXPECTED_SHA256,
            'Final RESTORE-R3.py identity differs')
    with args.out.open('xb') as stream:
        stream.write(output)
    print(json.dumps(dict(passed=True, output=str(args.out), bytes=len(output),
                          sha256=digest(output), parts=EXPECTED_PARTS)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
