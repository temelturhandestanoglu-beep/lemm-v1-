#!/usr/bin/env python3
"""Restore log evidence only after every byte, path, part and footer checks out."""
import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re

MARKER = 'SIM_EVIDENCE_V1 '
MARKERS = {'final': MARKER, 'smoke': 'SIM_SMOKE_EVIDENCE_V1 '}
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
ALLOWED = {'.json', '.jsonl', '.log', '.txt', '.csv', '.ppm'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def safe_path(name):
    path = PurePosixPath(name)
    if (not isinstance(name, str) or not name or '\\' in name or ':' in name or
            path.is_absolute() or any(x in ('', '.', '..') for x in name.split('/')) or
            path.suffix.lower() not in ALLOWED):
        raise ValueError('Unsafe evidence path')
    return path


def decode_log(log, channel='final'):
    pattern = re.compile(r'^(?:\d{4}-\d{2}-\d{2}T[0-9:.]+Z )?' + re.escape(MARKERS[channel]) + r'(\{.*\})$')
    records = []
    for line in log.splitlines():
        match = pattern.fullmatch(line)
        if match:
            records.append(json.loads(match.group(1)))
    if len(records) < 3 or records[0].get('type') != 'manifest' or records[-1].get('type') != 'complete':
        raise ValueError('Missing transport header or completion footer')
    manifest = records[0]['manifest']
    raw_manifest = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode('utf-8')
    manifest_sha = digest(raw_manifest)
    if records[0]['sha256'] != manifest_sha or records[-1]['manifest_sha256'] != manifest_sha:
        raise ValueError('Manifest hash mismatch')
    if manifest['schema'] != 1 or manifest['encoding'] != 'utf8-gzip-base64':
        raise ValueError('Unsupported transport schema')
    entries = manifest['files']
    if not 1 <= len(entries) <= 512 or records[-1]['files'] != len(entries):
        raise ValueError('File count mismatch')
    expected = {}
    total = 0
    for entry in entries:
        name = entry['path']
        safe_path(name)
        if name in expected or name.casefold() in {x.casefold() for x in expected}:
            raise ValueError('Duplicate or case-colliding path')
        size, compressed_size, parts = entry['bytes'], entry['compressed_bytes'], entry['parts']
        if type(size) is not int or not 0 <= size <= MAX_FILE:
            raise ValueError('Invalid raw size')
        if type(compressed_size) is not int or not 1 <= compressed_size <= MAX_FILE + 65536:
            raise ValueError('Invalid compressed size')
        if type(parts) is not int or not 1 <= parts <= 12000:
            raise ValueError('Invalid part count')
        total += size
        expected[name] = []
    if total != manifest['total_bytes'] or total > MAX_TOTAL:
        raise ValueError('Invalid total size')
    for record in records[1:-1]:
        if record.get('type') != 'part' or record.get('path') not in expected:
            raise ValueError('Unexpected transport record')
        chunks = expected[record['path']]
        if type(record.get('part')) is not int or record['part'] != len(chunks):
            raise ValueError('Duplicate, missing or reordered part')
        data = record.get('data')
        if not isinstance(data, str) or len(data) > 4096:
            raise ValueError('Invalid chunk')
        chunks.append(data)
    decoded = {}
    for entry in entries:
        name = entry['path']
        chunks = expected[name]
        if len(chunks) != entry['parts']:
            raise ValueError('Incomplete evidence file')
        compressed = base64.b64decode(''.join(chunks), validate=True)
        if len(compressed) != entry['compressed_bytes'] or digest(compressed) != entry['compressed_sha256']:
            raise ValueError('Compressed bytes mismatch')
        with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode='rb') as handle:
            raw = handle.read(entry['bytes'] + 1)
        if len(raw) != entry['bytes'] or digest(raw) != entry['sha256']:
            raise ValueError('Raw bytes mismatch')
        raw.decode('utf-8', errors='strict')
        decoded[name] = raw
    return manifest, decoded


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--channel', choices=MARKERS, default='final')
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit('Output already exists; preserve earlier evidence')
    manifest, decoded = decode_log(args.log.read_text(encoding='utf-8'), args.channel)
    args.out.mkdir(parents=True)
    for name, raw in decoded.items():
        path = args.out.joinpath(*safe_path(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    receipt = {'schema': 1, 'channel': args.channel, 'source_log_sha256': digest(args.log.read_bytes()),
               'files': len(decoded), 'bytes': sum(map(len, decoded.values())),
               'all_hashes_verified': True, 'manifest': manifest}
    (args.out.parent / (args.out.name + '-transport-receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'manifest'}))


if __name__ == '__main__':
    main()
