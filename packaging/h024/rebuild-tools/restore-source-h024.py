#!/usr/bin/env python3
"""Restore H024 from the authenticated H022/H023 chain and its declared source overlay.

Supply a fresh workspace containing physical checkpoint/ and environment/ trees
and the pinned opennr-base.tar.gz. No compiler, provider DLL or graphics code is
executed. This standard-library helper restores source; it does not validate a game.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile

PROGRESS = 'progress/H024-Mega'
BASE = 'a3125ac97f6ca1af797c755b472019d1129d2988'
H023 = 'progress/H023-Daniel-Opti-XeFG/restore-source-h023.py'
H022 = 'progress/H022-Daniel-OptiFG/restore-source-h022.py'
PINS = {H023: 'a85f3a08f9d71859d316008b6e65de2a230892ef28a9f1a4b224139368915179',
        H022: '06176f1d5f972dfcf178b989b9a05844108e132f2f5938043ae31f208c6715f5'}
ARCHIVE_SHA = '6354447d5e32c558bccbf0f028e6c10cb2a4a71b9e7de5a0ac187b89caf636e2'
ARCHIVE_BYTES = 165225847
SOURCE_SUFFIXES = {'.h', '.hpp', '.cpp', '.c', '.inl', '.inc', '.py', '.ps1', '.bat', '.cmd',
                   '.md', '.txt', '.json', '.ini', '.tsv', '.csv', '.hlsl', '.hlsli',
                   '.comp', '.vert', '.frag', '.vcxproj', '.filters', '.sln', '.props',
                   '.targets', '.yml', '.yaml', '.in', '.cmake', '.sh'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def is_digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None

def relative(name):
    require(isinstance(name, str) and bool(name), 'Empty or non-string relative path')
    require(not any(ord(c) < 32 for c in name) and '\\' not in name and ':' not in name,
            'Unsafe path: ' + name)
    p = PurePosixPath(name)
    require(not p.is_absolute() and p.as_posix() == name and
            all(part not in {'.', '..'} and part.casefold() != '.git' for part in p.parts),
            'Unsafe path: ' + name)
    return p

def checked(root, name):
    p = Path(root)
    require(not p.is_symlink(), 'Linked root: ' + str(p))
    for part in relative(name).parts:
        p /= part
        require(not p.is_symlink(), 'Linked component: ' + str(p))
    return p

def physical_directory(path):
    p = Path(path)
    require(not p.is_symlink() and p.is_dir(), 'Physical directory required: ' + str(p))
    return p.resolve()

def regular_files(root):
    root = physical_directory(root)
    result, folded = {}, set()
    for p in sorted(root.rglob('*')):
        name = p.relative_to(root).as_posix()
        relative(name)
        require(not p.is_symlink(), 'Linked file or directory: ' + name)
        if p.is_dir():
            continue
        require(p.is_file(), 'Non-regular file: ' + name)
        require(name.casefold() not in folded, 'Case-colliding file: ' + name)
        folded.add(name.casefold())
        result[name] = p
    return result

def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate JSON key: ' + key)
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique)

def load_overlay(overlay):
    overlay = physical_directory(overlay)
    record = read_json(checked(overlay, 'evidence/source-snapshot.json'))
    require(isinstance(record, dict) and record.get('schema_version') == 1, 'Invalid snapshot schema')
    require(record.get('release') == 'H024' and record.get('parent_release') == 'H023', 'Wrong source chain')
    require(record.get('base_commit') == BASE, 'Wrong historical H023 base')
    require(isinstance(record.get('source_commit'), str) and
            re.fullmatch('[0-9a-f]{40}', record['source_commit']), 'Invalid source commit')
    files = record.get('files')
    require(isinstance(files, dict) and bool(files), 'Empty source snapshot')
    folded = set()
    for name, row in files.items():
        p = relative(name)
        require(name.casefold() not in folded, 'Case-colliding source: ' + name)
        folded.add(name.casefold())
        require(p.suffix.lower() in SOURCE_SUFFIXES and
                not any(part.casefold() in {'models', 'weights', '__pycache__'} for part in p.parts),
                'Non-source payload: ' + name)
        require(isinstance(row, dict) and 'before_sha256' in row and is_digest(row.get('sha256')),
                'Invalid source hashes: ' + name)
        require(row['before_sha256'] is None or is_digest(row['before_sha256']), 'Invalid before hash: ' + name)
    actual = regular_files(checked(overlay, 'source'))
    require(set(actual) == set(files), 'Declared source inventory does not match payload')
    for name, row in files.items():
        require(sha(actual[name]) == row['sha256'], 'Corrupt source payload: ' + name)
    return record

def apply_overlay(overlay, repo):
    overlay, repo = physical_directory(overlay), physical_directory(repo)
    record = load_overlay(overlay)
    ini = checked(repo, 'OptiScaler.ini')
    require(ini.is_file() and b'XeFGFlipQueue=off' in ini.read_bytes(), 'Required FG preference missing')
    prepared = []
    # Complete the source and target preflight before replacing the first byte.
    for name, row in sorted(record['files'].items()):
        target = checked(repo, name)
        require(not target.exists() or target.is_file(), 'Non-regular target: ' + name)
        current = sha(target) if target.is_file() else None
        require(current in (row['before_sha256'], row['sha256']), 'Unknown existing source: ' + name)
        data = checked(overlay/'source', name).read_bytes()
        if name == 'OptiScaler.ini':
            require(b'XeFGFlipQueue=off' in data, 'Overlay would change the saved FG preference')
        prepared.append((target, row, current, data))
    changed = 0
    for target, row, current, data in prepared:
        if current == row['sha256']:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(prefix='.'+target.name+'.', dir=target.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(data)
            os.replace(temporary, target)
            changed += 1
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
    for target, row, _, _ in prepared:
        require(sha(target) == row['sha256'], 'Restored source does not match: ' + str(target))
    require(b'XeFGFlipQueue=off' in ini.read_bytes(), 'FG preference changed')
    return {'release': 'H024', 'source_commit': record['source_commit'], 'declared_files': len(prepared),
            'changed_files': changed, 'source_hashes_verified': True, 'game_gpu_executed': False}

def verified_parent(checkpoint):
    checkpoint = physical_directory(checkpoint)
    for name, expected in PINS.items():
        p = checked(checkpoint, name)
        require(p.is_file() and sha(p) == expected, 'Historical restore helper changed: ' + name)
    # Load only the exact pinned helper, then validate the whole checkpoint
    # before executing any inherited restore entry or reading the new payload.
    parent = runpy.run_path(str(checkpoint/H023))
    parent['verify_checkpoint'](checkpoint)
    info = read_json(checked(checkpoint, 'checkpoint-info.json'))
    require(info.get('cumulative') is True and info.get('environment_version') == 39,
            'Cumulative checkpoint / environment39 required')
    require(info.get('restoration_entry') == PROGRESS+'/restore-source-h024.py', 'Wrong checkpoint entry')
    load_overlay(checkpoint/PROGRESS)
    return parent

def verify_environment(checkpoint, environment):
    environment = physical_directory(environment)
    lock = read_json(checked(checkpoint, PROGRESS+'/environment-inputs.json'))
    require(lock.get('environment_version') == 39 and isinstance(lock.get('files'), dict) and lock['files'],
            'Environment39 input lock missing')
    actual = regular_files(environment)
    require(set(actual) == set(lock['files']), 'Environment inventory differs from lock')
    for name, expected in lock['files'].items():
        relative(name)
        require(is_digest(expected) and sha(actual[name]) == expected, 'Environment input changed: ' + name)

def restore_workspace(workspace):
    workspace = physical_directory(workspace)
    checkpoint = checked(workspace, 'checkpoint')
    parent = verified_parent(checkpoint)
    verify_environment(checkpoint, checked(workspace, 'environment'))
    archive = checked(workspace, 'opennr-base.tar.gz')
    require(archive.is_file() and archive.stat().st_size == ARCHIVE_BYTES and sha(archive) == ARCHIVE_SHA,
            'Pinned source archive missing or changed')
    source = checked(workspace, 'source')
    require(not source.exists() or (source.is_dir() and not any(source.iterdir())), 'Source must be fresh')
    subprocess.run([sys.executable, str(checkpoint/H022), str(workspace)], check=True)
    trees = list(source.iterdir())
    require(len(trees) == 1 and trees[0].is_dir() and not trees[0].is_symlink(), 'Unexpected restored source layout')
    parent['apply_overlay'](checkpoint/'progress/H023-Daniel-Opti-XeFG', trees[0])
    result = apply_overlay(checkpoint/PROGRESS, trees[0])
    result.update(repo=str(trees[0]), parent_release='H023', environment_inputs_verified=True)
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('workspace', nargs='?', type=Path, default=Path.cwd())
    p.add_argument('--apply-only', type=Path, metavar='REPO')
    p.add_argument('--checkpoint', type=Path)
    a = p.parse_args()
    try:
        if a.apply_only is not None:
            checkpoint = a.checkpoint or Path(__file__).resolve().parents[2]
            verified_parent(checkpoint)
            result = apply_overlay(checkpoint/PROGRESS, a.apply_only)
        else:
            require(a.checkpoint is None, '--checkpoint requires --apply-only')
            result = restore_workspace(a.workspace)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        print('H024 restoration refused: '+str(error), file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
