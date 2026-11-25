"""Advance the authentic FPS source through immutable 2.3.7/2.3.8 source bundles."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import (BASE_REVISION, IDENTITY_FIELDS, checked_bytes, git, git_blob, materialize_bundle,
                    regular_file, require, source_identity, verify_identity, write_json)


FPS_REVISION = 'bdcdbb83815aac0e4651bdc50376f8bd8c9b1306'
FPS_TREE = 'f8c333f1101d288612ab820e1f849300873e4004'
CHECKPOINTS = (
    ('2026-11-24-v237-final', '37d37bcd69b8deed5b00502a93e87e921fbb1a69'),
    ('2026-11-24-v237-daniel-settings', '86970a91569634b58e19553f074a3bf6f1173f8d'),
    ('2026-11-24-v238-integrated', 'da31157359436aa61d876ea6e1ad13ba4f29b98e'),
)


def load_checkpoints(root):
    records = []
    for name, expected_blob in CHECKPOINTS:
        raw = regular_file(root, name + '/manifest.json').read_bytes()
        require(git_blob(raw) == expected_blob, 'Pinned checkpoint manifest changed: ' + name)
        record = json.loads(raw)
        require(record['schema'] == 1, 'Unsupported checkpoint schema')
        records.append((Path(root) / name, record))
    return records


def verify_fps_inputs(inputs, checkpoints):
    record = load_checkpoints(checkpoints)[0][1]['previous']
    for name, expected in record['inputs'].items():
        checked_bytes(regular_file(inputs, name).read_bytes(), expected, 'FPS input ' + name)
    return {'passed': True, 'files': len(record['inputs'])}


def apply_bundle(repo, bundle, expected):
    git(repo, 'bundle', 'verify', str(bundle))
    heads = git(repo, 'bundle', 'list-heads', str(bundle)).decode('ascii').splitlines()
    require(heads == [expected['revision'] + ' HEAD'], 'Bundle advertises an unexpected revision')
    git(repo, 'fetch', '--quiet', '--no-tags', '--no-recurse-submodules', str(bundle), 'HEAD')
    git(repo, 'checkout', '--quiet', '--detach', 'FETCH_HEAD')
    return verify_identity(repo, expected)


def advance(repo, checkpoints, scratch, specification=None):
    repo, checkpoints, scratch = (Path(p).resolve() for p in (repo, checkpoints, scratch))
    require(not scratch.exists() and not scratch.is_symlink(), 'Advance scratch must be new')
    first = source_identity(repo)
    require(first['revision'] == FPS_REVISION and first['tree'] == FPS_TREE and
            first['tracked_files'] == 8789, 'Expected the verified authentic FPS source')
    loaded = load_checkpoints(checkpoints)
    scratch.mkdir(parents=True)
    transitions = []
    for index, (directory, manifest) in enumerate(loaded):
        before = manifest.get('base') or manifest['previous']
        require(git(repo, 'rev-parse', 'HEAD').decode('ascii').strip() == before['revision'] and
                git(repo, 'rev-parse', 'HEAD^{tree}').decode('ascii').strip() == before['tree'],
                'Checkpoint chain parent differs')
        # The following settings manifest supplies the complete b515 byte identity.
        expected = loaded[index + 1][1]['base'] if index == 0 else manifest['product']
        directory_out = scratch / str(index)
        directory_out.mkdir()
        bundle = materialize_bundle(directory, manifest['delta'], directory_out / manifest['delta']['name'])
        actual = apply_bundle(repo, bundle, expected)
        transitions.append(dict(checkpoint=directory.name, source=actual))
    require(transitions[-1]['source']['revision'] == BASE_REVISION, 'Integrated base revision differs')
    if specification is not None:
        path = Path(specification).resolve()
        spec = json.loads(path.read_text())
        require(spec['schema'] == 1 and spec['finalized'] is True and spec['base']['revision'] == BASE_REVISION,
                'Final source specification differs')
        verify_identity(repo, spec['base'])
        bundle = materialize_bundle(path.parent / 'parts', spec['delta'], scratch / spec['delta']['name'])
        actual = apply_bundle(repo, bundle, spec['product'])
        git(repo, 'merge-base', '--is-ancestor', BASE_REVISION, actual['revision'])
        transitions.append(dict(checkpoint='reviewed-final-delta', source=actual))
    shallow_path = Path(git(repo, 'rev-parse', '--git-path', 'shallow').decode().strip())
    if not shallow_path.is_absolute():
        shallow_path = repo / shallow_path
    print('LEMMYLEVNI_GIT_INTEGRITY_CONTEXT ' + json.dumps(dict(
        version=git(repo, 'version').decode().strip(),
        source=transitions[-1]['source'],
        shallow_boundary=shallow_path.read_text().strip() if shallow_path.exists() else None,
        object_counts=git(repo, 'count-objects', '-v').decode().strip(),
        references=git(repo, 'show-ref', '--head').decode().strip()), sort_keys=True), flush=True)
    git(repo, 'fsck', '--full', '--strict')
    return dict(schema=1, passed=True, initial_source=first, transitions=transitions,
                final_source=transitions[-1]['source'], all_tracked_bytes_and_modes_verified=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--checkpoints', required=True, type=Path)
    parser.add_argument('--scratch', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--spec', type=Path)
    args = parser.parse_args()
    result = advance(args.repo, args.checkpoints, args.scratch, args.spec)
    write_json(args.receipt, result)
    print(json.dumps({'passed': result['passed'], 'source': result['final_source']}, sort_keys=True))


if __name__ == '__main__':
    main()
