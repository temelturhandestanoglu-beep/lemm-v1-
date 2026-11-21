#!/usr/bin/env python3
"""Export bounded UTF-8 evidence through GitHub logs; never exports executables."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

MARKER = 'SIM_EVIDENCE_V1 '
MARKERS = {'final': MARKER, 'smoke': 'SIM_SMOKE_EVIDENCE_V1 '}
SUFFIXES = {'.json', '.jsonl', '.log', '.txt', '.csv', '.ppm'}
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
CHUNK = 4096


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def emit(root, channel='final'):
    marker = MARKERS[channel]
    root = root.resolve(strict=True)
    packed, entries, total = [], [], 0
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'Symlink in evidence: {path}')
        if not path.is_file() or path.suffix.lower() not in SUFFIXES:
            continue
        raw = path.read_bytes()
        raw.decode('utf-8', errors='strict')
        total += len(raw)
        if len(raw) > MAX_FILE or total > MAX_TOTAL:
            raise ValueError('Evidence exceeds bounded text budget')
        compressed = gzip.compress(raw, compresslevel=9, mtime=0)
        encoded = base64.b64encode(compressed).decode('ascii')
        chunks = [encoded[i:i + CHUNK] for i in range(0, len(encoded), CHUNK)]
        name = path.relative_to(root).as_posix()
        entries.append({'path': name, 'bytes': len(raw), 'sha256': digest(raw),
                        'compressed_bytes': len(compressed), 'compressed_sha256': digest(compressed),
                        'parts': len(chunks)})
        packed.append((name, chunks))
    if not entries or len(entries) > 512:
        raise ValueError('Evidence file count is empty or exceeds 512')
    manifest = {'schema': 1, 'encoding': 'utf8-gzip-base64', 'files': entries, 'total_bytes': total}
    manifest_raw = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode('utf-8')
    print(marker + json.dumps({'type': 'manifest', 'manifest': manifest, 'sha256': digest(manifest_raw)}, separators=(',', ':')))
    for name, chunks in packed:
        for index, chunk in enumerate(chunks):
            print(marker + json.dumps({'type': 'part', 'path': name, 'part': index, 'data': chunk}, separators=(',', ':')))
    print(marker + json.dumps({'type': 'complete', 'manifest_sha256': digest(manifest_raw), 'files': len(entries)}, separators=(',', ':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--channel', choices=MARKERS, default='final')
    args = parser.parse_args()
    emit(args.root, args.channel)
