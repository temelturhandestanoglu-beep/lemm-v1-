#!/usr/bin/env python3
"""Fetch exactly the vendor bytes pinned for this release, without running them."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import urllib.request
import zipfile


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def relative(value):
    p = PurePosixPath(value)
    if p.is_absolute() or '..' in p.parts or '\\' in value or ':' in value:
        raise ValueError('Unsafe vendor path: ' + value)
    return p


def fetch(lock, output):
    output.mkdir(parents=True, exist_ok=True)
    records = lock['files'] + lock['licenses'] + lock['prerequisites']
    for artifact in lock['artifacts']:
        archive = output / relative(artifact['archive'])
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            temporary = archive.with_suffix(archive.suffix + '.part')
            request = urllib.request.Request(artifact['source_url'], headers={'User-Agent': 'Lemmylevni/1.5.5'})
            with urllib.request.urlopen(request, timeout=180) as source, temporary.open('wb') as target:
                shutil.copyfileobj(source, target)
            if sha(temporary) != artifact['sha256']:
                raise ValueError('Vendor download SHA256 mismatch: ' + artifact['id'])
            temporary.replace(archive)
        if sha(archive) != artifact['sha256']:
            raise ValueError('Vendor archive SHA256 mismatch: ' + artifact['id'])
        selected = [r for r in records if r['artifact'] == artifact['id']]
        if artifact.get('extract_to'):
            prefix = relative(artifact['extract_to'])
            with zipfile.ZipFile(archive) as zipped:
                for record in selected:
                    source = relative(record['source'])
                    member = source.relative_to(prefix).as_posix()
                    info = zipped.getinfo(member)
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:
                        raise ValueError('Linked vendor member: ' + member)
                    destination = output / source
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with zipped.open(info) as src, destination.open('wb') as dst:
                        shutil.copyfileobj(src, dst)
        for record in selected:
            if sha(output / relative(record['source'])) != record['sha256']:
                raise ValueError('Vendor member SHA256 mismatch: ' + record['source'])
        print('Verified', artifact['id'], artifact['version'], len(selected), 'files', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lock', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    fetch(json.loads(a.lock.read_text(encoding='utf-8')), a.out)
