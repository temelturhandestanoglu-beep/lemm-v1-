#!/usr/bin/env python3
"""Lossless text-only native evidence export; binaries never leave the runner."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    root = p.parse_args().root.resolve()
    files = {}
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path.is_symlink() or 'build' in path.relative_to(root).parts:
            continue
        if path.suffix not in {'.json', '.jsonl', '.log', '.ppm'}:
            continue
        raw = path.read_bytes()
        raw.decode('utf-8-sig', errors='strict')
        packed = gzip.compress(raw, compresslevel=9, mtime=0)
        name = path.relative_to(root).as_posix()
        record = dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                      gzipBytes=len(packed), gzipSha256=hashlib.sha256(packed).hexdigest())
        files[name] = record
        print('R7_FILE_BEGIN ' + json.dumps(record, separators=(',', ':')), flush=True)
        encoded = base64.b64encode(packed).decode('ascii')
        for i in range(0, len(encoded), 3000):
            print('R7_DATA ' + encoded[i:i+3000])
        print('R7_FILE_END ' + name, flush=True)
    print('R7_EXPORT ' + json.dumps(dict(files=len(files), totalBytes=sum(r['bytes'] for r in files.values())),
                                  separators=(',', ':')), flush=True)


if __name__ == '__main__':
    main()
