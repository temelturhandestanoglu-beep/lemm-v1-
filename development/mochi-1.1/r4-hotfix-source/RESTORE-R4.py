#!/usr/bin/env python3
"""Apply a verified 1.1 Base R4 hotfix source bundle to a disposable clean R3 checkout."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import tempfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(data, record, name):
    require(len(data) == record['bytes'] and digest(data) == record['sha256'],
            f'Unexpected size or SHA-256: {name}')
    return data


def safe_file(root, relative):
    require(isinstance(relative, str) and relative and '\\' not in relative,
            'Invalid checkpoint path')
    path = root / relative
    require(not Path(relative).is_absolute() and '..' not in Path(relative).parts and
            path.resolve().is_relative_to(root) and path.is_file() and not path.is_symlink(),
            f'Missing or unsafe checkpoint file: {relative}')
    return path


def read_object(root, record):
    data = bytearray()
    expected_part_sequence = [part['file'] for part in record['parts']]
    require(len(expected_part_sequence) == len(set(expected_part_sequence)) > 0,
            'Duplicate or missing transport parts')
    for part in record['parts']:
        encoded = verify(safe_file(root, part['file']).read_bytes(), part, part['file'])
        data.extend(encoded)
    verify(data, record['encoded'], 'joined Base64 content')
    decoded = base64.b64decode(data, validate=True)
    verify(decoded, record['transport'], 'decoded transport bytes')
    if record['codec'] == 'gzip+base64':
        decoded = gzip.decompress(decoded)
    else:
        require(record['codec'] == 'base64', 'Unknown transport encoding')
    return verify(decoded, record['raw'], 'restored object')


def git(repo, *args):
    cmd = ['git', '--no-optional-locks', '-C', str(repo), *args]
    process = subprocess.run(cmd, capture_output=True)
    require(process.returncode == 0,
            'Git failed: ' + ' '.join(args) + '\n' + process.stderr.decode(errors='replace'))
    return process.stdout


def exact_worktree(repo, revision, manifest):
    require(not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'),
            'Working tree contains changes')
    files = {}
    entries = git(repo, 'ls-tree', '-r', '-z', revision)
    for entry in entries.split(b'\0'):
        if not entry:
            continue
        attrs, name = entry.split(b'\t', 1)
        mode, kind, blob = attrs.decode('ascii').split()
        relative = name.decode('utf-8')
        require(kind == 'blob' and mode in ('100644', '100755'),
                f'Unsupported source entry: {relative}')
        path = safe_file(repo, relative)
        data = path.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()
        require(actual == blob, f'Git blob mismatch: {relative}')
        executable = bool(path.stat().st_mode & stat.S_IXUSR)
        require(executable == (mode == '100755'), f'Executable mode mismatch: {relative}')
        files[relative] = digest(data)
    require({'schema': 1, 'revision': revision, 'files': files} == manifest,
            'Working files differ from the source manifest')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path,
                        help='disposable Git checkout currently at the exact R3 source commit')
    parser.add_argument('--checkpoint', required=True, type=Path,
                        help='directory containing CHECKPOINT-R4.json and all published parts')
    parser.add_argument('--receipt', required=True, type=Path, help='fresh path outside the checkout')
    args = parser.parse_args()
    repo, checkpoint, output = args.repo.resolve(), args.checkpoint.resolve(), args.receipt.resolve()
    require(not checkpoint.is_relative_to(repo) and not output.is_relative_to(repo) and not output.exists(),
            'Use a checkpoint and a fresh receipt path outside the source checkout')
    info = json.loads(safe_file(checkpoint, 'CHECKPOINT-R4.json').read_bytes())
    require(info['schema'] == 1 and info['kind'] == 'incremental-source-checkpoint',
            'Invalid checkpoint metadata')
    base, target, tree = info['baseline_revision'], info['source_revision'], info['source_tree']
    require(all(re.fullmatch(r'[0-9a-f]{40}', value) for value in (base, target, tree)),
            'Invalid Git object identities')
    frozen_r4 = [
        '798e23439fd91b084acac2965995847a0a0f9bdb',
        'f9a7acdd6c5c2bf3fa0f611220b63015b740ad8f',
        '8134c293fd839c055acaecd0bbc0c2f48a33478c',
        '2db4dac248ff9604afdd8bc24ffa7d69fbff904f',
    ]
    require(base == 'b0d0fde51ccbe7d0bfa90487f0103cf7288f4849' and
            info['baseline_tree'] == 'ffca9eaa076b8765eda9718462696140572b77bc',
            'Unexpected R3 baseline identity')
    chain = info['incremental_commits']
    require(len(chain) == len(frozen_r4) + 1 and chain[:-1] == frozen_r4 and chain[-1] == target and
            all(re.fullmatch(r'[0-9a-f]{40}', value) for value in chain),
            'Unexpected R4 history shape')
    bundle = read_object(checkpoint, info['bundle'])
    manifest_bytes = read_object(checkpoint, info['source_file_manifest'])
    manifest = json.loads(manifest_bytes)
    canonical = json.dumps(manifest, sort_keys=True, ensure_ascii=False,
                           separators=(',', ':')).encode('utf-8')
    require(digest(canonical) == info['source_manifest_sha256'] and
            len(manifest['files']) == info['source_files'] and manifest['revision'] == target,
            'Wrong canonical source manifest')
    require(Path(git(repo, 'rev-parse', '--show-toplevel').decode().strip()) == repo and
            git(repo, 'rev-parse', 'HEAD').decode().strip() == base and
            git(repo, 'rev-parse', '--is-shallow-repository') == b'false\n' and
            not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'),
            'Start with a clean, complete checkout of the exact R3 commit')
    require(git(repo, 'rev-parse', 'HEAD^{tree}').decode().strip() == info['baseline_tree'],
            'Wrong R3 tree')
    header, separator, _ = bundle.partition(b'\n\n')
    lines = header.splitlines()
    require(separator and len(lines) == 3 and lines[0] == b'# v2 git bundle' and
            lines[1].startswith(b'-' + base.encode() + b' ') and lines[2] == target.encode() + b' HEAD',
            'Unexpected Git bundle prerequisites or refs')
    with tempfile.TemporaryDirectory(prefix='r4-source-bundle-') as temporary:
        path = Path(temporary) / 'source.bundle'
        path.write_bytes(bundle)
        git(repo, 'bundle', 'verify', str(path))
        git(repo, 'fetch', '--no-tags', '--no-recurse-submodules', str(path), 'HEAD')
    require(git(repo, 'rev-parse', 'FETCH_HEAD').decode().strip() == target and
            git(repo, 'rev-parse', 'FETCH_HEAD^{tree}').decode().strip() == tree and
            git(repo, 'rev-list', '--reverse', base + '..FETCH_HEAD').decode().splitlines() == chain and
            git(repo, 'show', '-s', '--format=%P', 'FETCH_HEAD').decode().strip() == frozen_r4[-1],
            'R4 commit, tree or incremental history mismatch')
    git(repo, '-c', 'core.hooksPath=/dev/null', 'checkout', '--detach', target)
    exact_worktree(repo, target, manifest)
    fsck = git(repo, 'fsck', '--full', '--strict', '--no-reflogs')
    count = int(git(repo, 'rev-list', '--count', 'HEAD').strip())
    require(count == info['reachable_commits'], 'Unexpected number of reachable commits')
    receipt = {
        'schema': 1, 'passed': True, 'source_recovery_passed': True, 'strict_fsck_passed': True,
        'strict_fsck_stdout_sha256': digest(fsck), 'source_only': True,
        'source_revision': target, 'source_tree': tree, 'source_files': len(manifest['files']),
        'baseline_revision': base, 'source_manifest_sha256': digest(canonical),
        'source_manifest_file_sha256': digest(manifest_bytes), 'source_clean': True,
        'incremental_commits': chain, 'reachable_commits': count, 'history_shallow': False,
        'bundle': info['bundle'], 'source_file_manifest': info['source_file_manifest'],
        'windows_runtime_executed': False, 'physical_gpu_executed': False, 'game_executed': False,
    }
    with output.open('x', encoding='utf-8') as handle:
        json.dump(receipt, handle, indent=2)
        handle.write('\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        raise SystemExit(str(error)) from error
