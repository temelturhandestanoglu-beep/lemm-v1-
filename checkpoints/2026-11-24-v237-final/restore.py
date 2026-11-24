#!/usr/bin/env python3
"""Restore the frozen 2.3.7 product from this private source checkpoint."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile


HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_bytes(data, expected, label):
    require(len(data) == expected['bytes'] and hashlib.sha256(data).hexdigest() == expected['sha256'],
            'SHA-256 or size differs: ' + label)
    return data


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def materialize_bundle(record, bundle):
    require(record['name'] == bundle.name and record['ref'] == 'HEAD', 'Unexpected bundle path or ref')
    with bundle.open('xb') as output:
        for index, part in enumerate(record['parts']):
            name = f'part-{index:03d}.b64'
            require(part['path'] == name, 'Unexpected bundle part or order: ' + name)
            path = HERE / name
            require(path.is_file() and not path.is_symlink(), 'Missing or linked bundle part: ' + name)
            text = verify_bytes(path.read_bytes(), part['encoded'], name)
            output.write(verify_bytes(base64.b64decode(text, validate=True), part['decoded'], name))
    verify_bytes(bundle.read_bytes(), record, bundle.name)


def restore_base(previous, work):
    host = Path(os.fsdecode(git(HERE, 'rev-parse', '--show-toplevel').strip()))
    baseline = work / 'checkpoint'
    baseline.mkdir()
    tar = work / 'checkpoint.tar'
    with tar.open('xb') as stream:
        subprocess.run(['git', '-C', str(host), 'archive', '--format=tar', previous['checkpoint_commit']],
                       check=True, stdout=stream)
    with tarfile.open(tar) as archive:
        archive.extractall(baseline, filter='data')
    tar.unlink()

    inputs = work / 'inputs'
    inputs.mkdir()
    for name, identity in previous['inputs'].items():
        require(Path(name).name == name and name not in ('.', '..'), 'Invalid retained input path')
        data = git(host, 'show', previous['input_commit'] + ':' + previous['input_directory'] + '/' + name)
        (inputs / name).write_bytes(verify_bytes(data, identity, 'retained input ' + name))

    restored = work / 'source'
    subprocess.run([sys.executable, '-B', str(inputs / 'restore.py'), '--inputs', str(inputs),
                    '--checkpoint', str(baseline), '--out', str(restored),
                    '--receipt', str(work / 'base-receipt.json')], check=True)
    return restored


def verify_checkout(repo, identity):
    for key, rev in (('revision', 'HEAD'), ('tree', 'HEAD^{tree}')):
        runtime_value = git(repo, 'rev-parse', rev).decode('ascii').strip()
        require(runtime_value == identity[key], 'Restored ' + key + ' differs')
    tracked_count = len(git(repo, 'ls-files', '-z').split(b'\0')) - 1
    require(tracked_count == identity['tracked_files'], 'Restored file inventory differs')
    require(not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'), 'Restored source is dirty')


def restore(out, manifest):
    require(manifest['schema'] == 1, 'Unsupported checkpoint schema')
    require(out != HERE and not out.is_relative_to(HERE), 'Choose an output outside the checkpoint files')
    require(not out.exists() and not out.is_symlink(), 'Restore destination must be new')
    out.parent.mkdir(parents=True, exist_ok=True)
    previous, product, delta = (manifest[name] for name in ('previous', 'product', 'delta'))
    for row in (previous, product):
        require(all(re.fullmatch('[0-9a-f]{40}', row[name]) for name in ('revision', 'tree')),
                'Invalid pinned source identity')
    with tempfile.TemporaryDirectory(prefix='restore-v237-', dir=out.parent) as temporary:
        work = Path(temporary)
        bundle = work / 'v237-after-fps.bundle'
        materialize_bundle(delta, bundle)
        restored = restore_base(previous, work)
        verify_checkout(restored, previous)
        git(restored, 'bundle', 'verify', str(bundle))
        git(restored, 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', str(bundle), delta['ref'])
        git(restored, 'switch', '--quiet', '--detach', 'FETCH_HEAD')
        git(restored, 'fsck', '--full', '--strict')
        verify_checkout(restored, product)
        require((restored / '.git/shallow').read_text(encoding='ascii') == previous['shallow_boundary'] + '\n',
                'Restored shallow history boundary differs')
        require(not out.exists() and not out.is_symlink(), 'Restore destination appeared during verification')
        restored.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    chosen = args.out.absolute()
    require(not chosen.is_symlink(), 'Restore destination must be a new directory')
    out = chosen.resolve()
    manifest = json.loads((HERE / 'manifest.json').read_text(encoding='utf-8'))
    restore(out, manifest)
    print(json.dumps({'passed': True, 'source': manifest['product'],
                      'shallow_boundary': manifest['previous']['shallow_boundary'], 'out': str(out)}))


if __name__ == '__main__':
    main()
