#!/usr/bin/env python3
"""Freeze exact committed storage helper plus a reviewed text-only native CI probe.

Creates local files only. It does not commit, push, create a branch or dispatch CI.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
SOURCE = 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h'
PREFIX = 'ci/storage-roots-native'
WORKFLOW = '.github/workflows/lemmylevni-20-storage-roots.yml'
BRANCH = 'ci/lemmylevni-20-storage-roots-20261120-r3'
REPOSITORY = 'temelturhandestanoglu-beep/lemm-v1-'
BASE_TREE = '47878235fc3b4b1b0ead8190bbb62110027dc71e'
PARENT_COMMIT = 'c06a6877da584a1acd3f3ed93d05d58bcd2ff6c7'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record(relative, data):
    return dict(package_path=relative, bytes=len(data), sha256=digest(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--tree', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    def git(*command):
        return subprocess.check_output(['git', '-C', str(repo), *command])
    if out.exists() or out.is_symlink():
        raise SystemExit('Refusing to overwrite prepared native payload.')
    if (git('rev-parse', 'HEAD').decode().strip() != args.revision or
            git('rev-parse', 'HEAD^{tree}').decode().strip() != args.tree or
            git('status', '--porcelain')):
        raise SystemExit('Native payload requires the requested clean, committed source tree.')
    source = repo / SOURCE
    if source.is_symlink() or not source.is_file():
        raise SystemExit('Production header must be a plain committed source file.')
    source_bytes = source.read_bytes()
    source_bytes.decode('utf-8')
    if b'\0' in source_bytes:
        raise SystemExit('Production input must be UTF-8 text without NUL bytes.')
    if git('show', args.revision + ':' + SOURCE) != source_bytes:
        raise SystemExit('Production header differs from the requested Git object.')
    for expected in (b'ModuleFileName(', b'ParentDirectory(', b'Normalize(', b'class Binding'):
        if expected not in source_bytes:
            raise SystemExit('Production header is missing a reviewed probe API: ' + expected.decode())
    templates = HERE / 'template'
    prepared = {}
    for path in sorted(templates.rglob('*')):
        if path.is_symlink():
            raise SystemExit('Template symlinks are forbidden.')
        if not path.is_file():
            continue
        relative = path.relative_to(templates).as_posix()
        if relative != WORKFLOW and not relative.startswith(PREFIX + '/'):
            raise SystemExit('Template escaped the exact new workflow/probe subtree: ' + relative)
        data = path.read_bytes()
        data.decode('utf-8')
        if b'\0' in data:
            raise SystemExit('Only UTF-8 text inputs may be uploaded.')
        prepared[relative] = data
    expected_files = {WORKFLOW, *(PREFIX + '/' + name for name in (
        'native_driver.cpp', 'fixture.cpp', 'driver.manifest', 'run-native.ps1', 'README.md'))}
    if set(prepared) != expected_files:
        raise SystemExit('Unexpected template files: ' + repr(set(prepared) ^ expected_files))
    header_package = 'production/MochizukiStorageRoots.h'
    prepared[PREFIX + '/' + header_package] = source_bytes
    source_manifest = dict(schema=1, source_commit=args.revision, source_tree=args.tree,
        source_subset_only=True,
        source_files=[dict(source_path=SOURCE, **record(header_package, source_bytes))],
        harness_files=[record(path.removeprefix(PREFIX + '/'), data)
                       for path, data in sorted(prepared.items())
                       if path.startswith(PREFIX + '/') and path != PREFIX + '/' + header_package],
        scope=dict(native_windows_filesystem=True, private_host=False, model_weights=False,
                   physical_gpu=False, game=False, full_product=False, full_product_long_paths=False))
    prepared[PREFIX + '/source-manifest.json'] = (json.dumps(source_manifest, indent=2) + '\n').encode()
    entries = []
    records = []
    for path, data in sorted(prepared.items()):
        text = data.decode('utf-8')
        entries.append(dict(path=path, mode='100644', type='blob', content=text))
        records.append(dict(path=path, bytes=len(data), sha256=digest(data),
            git_blob=hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()))
    payload = dict(repository_full_name=REPOSITORY, base_tree_sha=BASE_TREE, tree_elements=entries)
    encoded = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode()
    manifest = dict(schema=1, repository=REPOSITORY, branch=BRANCH, parent_commit=PARENT_COMMIT,
        base_tree=BASE_TREE, source_commit=args.revision, source_tree=args.tree,
        file_count=len(records), total_content_bytes=sum(x['bytes'] for x in records),
        payload_bytes=len(encoded), payload_sha256=digest(encoded),
        payload_characters=len(encoded.decode()),
        payload_utf16_units=len(encoded.decode().encode('utf-16-le')) // 2,
        files=records)
    # Preflight is complete. All new writes remain under the previously absent out directory.
    out.mkdir(parents=True)
    for path, data in prepared.items():
        target = out / 'files' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (out / 'UPLOAD-PAYLOAD.json').write_bytes(encoded)
    (out / 'UPLOAD-MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({key: value for key, value in manifest.items() if key != 'files'}, indent=2))


if __name__ == '__main__':
    main()
