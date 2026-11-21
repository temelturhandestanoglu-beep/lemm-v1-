#!/usr/bin/env python3
"""Prepare bounded UTF-8 Git tree batches without changing a remote repository."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--prefix', required=True)
    parser.add_argument('--limit', type=int, default=350000)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.out.exists():
        raise SystemExit('Output directory already exists; choose a new frozen output.')
    args.out.mkdir(parents=True)
    manifest, batches, current, total = [], [], [], 0
    large = []
    allowed = {'.md', '.json', '.jsonl', '.py', '.log', '.sh', '.txt', '.cpp', '.h', '.in', '.ps1', '.yml', '.patch', '.html', '.hpp', '.inl', '.stderr', '.stdout'}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise SystemExit(f'Symlink rejected: {path}')
        if not path.is_file():
            continue
        if path.suffix not in allowed:
            raise SystemExit(f'Unexpected file type: {path}')
        raw = path.read_bytes()
        content = raw.decode('utf-8', errors='strict')
        relative = path.relative_to(root).as_posix()
        remote = args.prefix.rstrip('/') + '/' + relative
        sha = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
        record = {'path': relative, 'remote_path': remote, 'bytes': len(raw),
                  'sha256': hashlib.sha256(raw).hexdigest(), 'git_blob': sha, 'mode': '100644'}
        manifest.append(record)
        element = {'path': remote, 'mode': '100644', 'type': 'blob', 'content': content}
        cost = len(json.dumps(element, ensure_ascii=False).encode('utf-8'))
        if cost > args.limit:
            large.append({**record, 'local_path': str(path)})
            continue
        if current and total + cost > args.limit:
            batches.append(current)
            current, total = [], 0
        current.append(element)
        total += cost
    if current:
        batches.append(current)
    for index, batch in enumerate(batches, 1):
        (args.out / f'batch-{index:03}.json').write_text(json.dumps(batch, ensure_ascii=False) + '\n')
    (args.out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    (args.out / 'large-blobs.json').write_text(json.dumps(large, ensure_ascii=False, indent=2) + '\n')
    summary = {'prefix': args.prefix, 'files': len(manifest), 'bytes': sum(x['bytes'] for x in manifest),
               'batches': len(batches), 'large_blobs': large}
    (args.out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
