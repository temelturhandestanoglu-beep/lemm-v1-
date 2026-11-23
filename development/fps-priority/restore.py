#!/usr/bin/env python3
"""Restore exact product source from verified checkpoint bytes and a small overlay.

The authentic baseline is an explicit shallow root. No synthetic source commit,
substituted header, inherited unlisted file, release or installer is created.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import unicodedata

GIT_ENV = {**os.environ, 'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_CONFIG_GLOBAL': os.devnull}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe_relative(name):
    require(isinstance(name, str), 'Unsafe source path: non-string')
    parts = name.split('/')
    require(all(part and part.casefold() not in ('.', '..', '.git') and
                not re.search(r'[\x00-\x1f\\:*?"<>|]', part) and
                not part.endswith((' ', '.')) for part in parts),
            'Unsafe source path: ' + name)
    return name


def checked_input(root, name):
    path = root / safe_relative(name)
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            'Input must be a regular non-linked file: ' + name)
    return path


def verify_record(data, row):
    require(len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'] and
            hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest() == row['git_blob'],
            'Source identity mismatch: ' + row['path'])


def copy_checked(source, destination, row):
    require(source.is_file() and not source.is_symlink(), 'Input must be a regular non-linked file')
    data = source.read_bytes()
    verify_record(data, row)
    require(bool(source.stat().st_mode & 0o111) == (row['mode'] == '100755'),
            'Source executable mode mismatch: ' + row['path'])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as stream:
        stream.write(data)
    destination.chmod(int(row['mode'], 8) & 0o777)


def load_rows(path, revision):
    with gzip.open(path, 'rb') as stream:
        document = json.load(stream)
    require(document['schema'] == 1 and document['revision'] == revision, 'Source manifest identity mismatch')
    rows, portable = {}, {}
    for row in document['files']:
        name = safe_relative(row['path'])
        require(name not in rows and row['mode'] in ('100644', '100755') and
                isinstance(row['bytes'], int) and row['bytes'] >= 0 and
                re.fullmatch('[0-9a-f]{64}', row['sha256']) and
                re.fullmatch('[0-9a-f]{40}', row['git_blob']), 'Invalid source manifest row: ' + name)
        parts = name.split('/')
        for length in range(1, len(parts) + 1):
            prefix = '/'.join(parts[:length])
            key = unicodedata.normalize('NFC', prefix).casefold()
            require(portable.setdefault(key, prefix) == prefix, 'Portable source path collision: ' + name)
        rows[name] = row
    return rows


def validate_members(archive, expected):
    members = {}
    for member in archive.getmembers():
        name = safe_relative(member.name)
        require(member.isfile() and not member.issym() and not member.islnk(),
                'Overlay member must be a regular file: ' + name)
        require(name in expected and name not in members, 'Unexpected overlay member: ' + name)
        row = expected[name]
        require(member.size == row['bytes'], 'Overlay member size mismatch: ' + name)
        require(member.mode == (int(row['mode'], 8) & 0o777), 'Overlay member mode mismatch: ' + name)
        members[name] = member
    require(set(members) == set(expected), 'Missing overlay member')
    return members


def git(root, *arguments, input=None):
    return subprocess.check_output(['git', '-C', str(root), '-c', 'core.autocrlf=false',
                                    '-c', 'core.hooksPath=' + os.devnull, *arguments],
                                   input=input, env=GIT_ENV, stderr=subprocess.STDOUT)


def verify_tree_bytes(root, rows):
    for name, row in rows.items():
        path = checked_input(root, name)
        verify_record(path.read_bytes(), row)
        require(bool(path.stat().st_mode & 0o111) == (row['mode'] == '100755'),
                'Restored source mode mismatch: ' + name)
    entries = {}
    for entry in git(root, 'ls-tree', '-rz', 'HEAD').split(b'\0'):
        if not entry:
            continue
        metadata, name = entry.split(b'\t', 1)
        mode, kind, blob = metadata.decode('ascii').split()
        entries[name.decode('utf-8')] = (mode, kind, blob)
    require(entries == {name: (row['mode'], 'blob', row['git_blob']) for name, row in rows.items()},
            'Tracked product file set differs from manifest')
    require(not git(root, 'status', '--porcelain=v1', '--untracked-files=all').strip(),
            'Restored source is not clean')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    inputs, checkpoint = args.inputs.resolve(), args.checkpoint.resolve()
    out = args.out.absolute()
    require(not out.exists() and not out.is_symlink(), 'Refusing an existing restore destination')
    manifest = json.loads(checked_input(inputs, 'manifest.json').read_text())
    require(manifest['schema'] == 1, 'Unsupported input manifest schema')
    for name, record in manifest['inputs'].items():
        path = checked_input(inputs, name)
        require(path.stat().st_size == record['bytes'] and digest(path) == record['sha256'],
                'Input identity mismatch: ' + name)
    baseline, product = manifest['baseline'], manifest['product']
    rows = load_rows(inputs / 'baseline-files.json.gz', baseline['revision'])
    final_rows = load_rows(inputs / 'product-files.json.gz', product['revision'])
    require(len(rows) == baseline['files'] and len(final_rows) == product['files'], 'Source count mismatch')
    reused = {name: row for name, row in rows.items() if row.get('storage') == 'checkpoint'}
    overlay = {name: row for name, row in rows.items() if row.get('storage') == 'overlay'}
    require(len(reused) == baseline['reused_files'] and len(overlay) == baseline['overlay_files'] and
            len(reused) + len(overlay) == len(rows), 'Source storage split mismatch')
    with tarfile.open(inputs / 'baseline-overlay.tar.gz', 'r:gz') as archive:
        members = validate_members(archive, overlay)
        out.mkdir(parents=True)
        out = out.resolve()
        for name, row in reused.items():
            copy_checked(checked_input(checkpoint, name), out / name, row)
        for name, row in overlay.items():
            with archive.extractfile(members[name]) as stream:
                data = stream.read()
            verify_record(data, row)
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
            target.chmod(int(row['mode'], 8) & 0o777)
    git(out, 'init', '--quiet', '--object-format=sha1', '-b', 'fps-verified')
    git(out, 'add', '-f', '--all')
    actual_tree = git(out, 'write-tree').decode().strip()
    require(actual_tree == baseline['tree'], 'Baseline tree identity mismatch')
    actual_commit = git(out, 'hash-object', '-t', 'commit', '-w', '--stdin',
                        input=(inputs / 'baseline.commit').read_bytes()).decode().strip()
    require(actual_commit == baseline['revision'], 'Baseline commit object identity mismatch')
    require(baseline['shallow_boundary'] == baseline['revision'], 'Unexpected shallow boundary')
    (out / '.git/shallow').write_text(baseline['revision'] + '\n', encoding='ascii')
    git(out, 'update-ref', 'refs/heads/fps-verified', actual_commit)
    verify_tree_bytes(out, rows)
    git(out, 'bundle', 'verify', str(inputs / 'product-delta.bundle'))
    git(out, 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', '--update-shallow',
        str(inputs / 'product-delta.bundle'), product['bundle_ref'])
    git(out, 'checkout', '--quiet', '--detach', 'FETCH_HEAD')
    require(git(out, 'rev-parse', 'HEAD').decode().strip() == product['revision'] and
            git(out, 'rev-parse', 'HEAD^{tree}').decode().strip() == product['tree'],
            'Product source identity mismatch')
    verify_tree_bytes(out, final_rows)
    fsck = git(out, 'fsck', '--full', '--strict').decode()
    receipt = dict(schema=1, passed=True, checkpoint=manifest['remote_checkpoint'], baseline=baseline,
                   product=product, reused_files_verified=len(reused), overlay_files_verified=len(overlay),
                   product_files_verified=len(final_rows), explicit_shallow_boundary=baseline['revision'],
                   source_clean=True, fsck_output=fsck, windows_executed=False, physical_gpu_executed=False,
                   fps_gain_verified=False)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.output:
            print(error.output.decode(errors='replace'))
        raise SystemExit(str(error))
