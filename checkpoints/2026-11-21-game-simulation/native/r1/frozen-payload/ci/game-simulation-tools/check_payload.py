#!/usr/bin/env python3
"""Check the exact generated source payload before compiling it on Windows."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    expected = json.loads(args.manifest.read_text(encoding='utf-8'))
    files = expected['files']
    seen = {}
    for path in sorted(args.root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Source payload contains a symlink')
        if path.is_file():
            raw = path.read_bytes()
            raw.decode('utf-8', errors='strict')
            if path.suffix.lower() in {'.exe', '.dll', '.pdb', '.lib', '.obj', '.zip', '.bin', '.onnx'}:
                raise ValueError('Non-source payload rejected')
            seen[path.relative_to(args.root).as_posix()] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if seen != files:
        missing = sorted(set(files) - set(seen))
        extra = sorted(set(seen) - set(files))
        changed = sorted(p for p in set(seen) & set(files) if seen[p] != files[p])
        raise ValueError(f'Payload mismatch: missing={missing}, extra={extra}, changed={changed}')
    print(json.dumps({'payload_verified': True, 'files': len(files), 'source_commit': expected['source_commit']}))


if __name__ == '__main__':
    main()
