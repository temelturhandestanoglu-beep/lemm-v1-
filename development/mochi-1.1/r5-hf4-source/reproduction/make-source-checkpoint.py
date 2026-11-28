#!/usr/bin/env python3
"""Preserve and independently reconstruct the exact HF3 -> HF4 source delta."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

if not __debug__:
    raise RuntimeError('Optimized Python cannot be used for validation')

repo = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix')
root = Path('/workspace/library-files/lemmylevni-r5-hf4-20261129')
base = 'e0419abf2e98fce63f99b32e9db349fe404280e2'
expected = (root / 'notes/expected-commit.txt').read_text().strip()

def git(*args, **kwargs):
    return subprocess.check_output(['git', *args], cwd=repo, **kwargs)

def sha(data):
    return hashlib.sha256(data).hexdigest()

assert git('rev-parse', 'HEAD').decode().strip() == expected
assert not git('status', '--porcelain').strip()
tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
out = root / 'delivery/source-checkpoint'
out.mkdir(parents=True, exist_ok=False)
patch = git('diff', '--binary', '--full-index', '--no-renames', base, expected)
patch_path = out / 'r5-hf3-to-r5-hf4.patch'
patch_path.write_bytes(patch)
commit = git('cat-file', 'commit', expected)
(out / (expected + '.commit')).write_bytes(commit)
changed = []
for line in git('diff', '--name-status', '--no-renames', base, expected).decode().splitlines():
    status, name = line.split('\t')
    assert status in ('A', 'M', 'D'), status
    current = (repo / name).read_bytes() if status != 'D' else None
    old = git('show', base + ':' + name) if status != 'A' else None
    changed.append({'path': name, 'status': status,
                    'bytes': len(current) if current is not None else None,
                    'sha256': sha(current) if current is not None else None,
                    'base_sha256': sha(old) if old is not None else None})
record = {'schema': 1, 'base_source_commit': base, 'source_commit': expected,
          'source_tree': tree, 'changed_files': changed,
          'patch_sha256': sha(patch), 'patch_bytes': len(patch), 'raw_commit_sha256': sha(commit),
          'publication_commit_is_separate': True}
chain = []
previous = base
for index, revision in enumerate(git('rev-list', '--reverse', base + '..' + expected).decode().splitlines()):
    assert git('rev-parse', revision + '^').decode().strip() == previous
    step = git('diff', '--binary', '--full-index', '--no-renames', previous, revision)
    name = f'step-{index:02d}-{previous[:7]}-to-{revision[:7]}.patch'
    (out / name).write_bytes(step)
    raw = git('cat-file', 'commit', revision)
    (out / (revision + '.commit')).write_bytes(raw)
    chain.append({'revision': revision, 'parent': previous,
                  'tree': git('rev-parse', revision + '^{tree}').decode().strip(),
                  'patch': name, 'patch_sha256': sha(step), 'raw_commit_sha256': sha(raw)})
    previous = revision
assert chain and previous == expected
record['commit_chain'] = chain
(out / 'checkpoint.json').write_text(json.dumps(record, indent=2) + '\n')
verify = root / 'evidence/source-reconstruction'
verify.mkdir(parents=True, exist_ok=False)
objects = verify / 'objects'
objects.mkdir()
common = Path(git('rev-parse', '--git-common-dir').decode().strip())
if not common.is_absolute():
    common = (repo / common).resolve()
env = {**os.environ, 'GIT_INDEX_FILE': str(verify / 'index'),
       'GIT_OBJECT_DIRECTORY': str(objects), 'GIT_ALTERNATE_OBJECT_DIRECTORIES': str(common / 'objects')}
git('read-tree', base, env=env)
git('apply', '--cached', '--binary', str(patch_path), env=env)
reconstructed = git('write-tree', env=env).decode().strip()
assert reconstructed == tree
reconstructed_commit = git('hash-object', '-t', 'commit', '-w', '--stdin', input=commit, env=env).decode().strip()
assert reconstructed_commit == expected
chain_env = {**env, 'GIT_INDEX_FILE': str(verify / 'chain-index')}
git('read-tree', base, env=chain_env)
for step in chain:
    git('apply', '--cached', '--binary', str(out / step['patch']), env=chain_env)
    assert git('write-tree', env=chain_env).decode().strip() == step['tree']
    raw = (out / (step['revision'] + '.commit')).read_bytes()
    assert git('hash-object', '-t', 'commit', '-w', '--stdin', input=raw, env=chain_env).decode().strip() == step['revision']
assert not git('status', '--porcelain').strip()
result = {'passed': True, 'isolated_index': str(verify / 'index'), 'isolated_objects': str(objects),
          'read_only_alternates': str(common / 'objects'), 'reconstructed_tree': reconstructed,
          'expected_tree': tree, 'reconstructed_commit': reconstructed_commit, 'original_worktree_clean': True,
          'ordered_commit_reconstruction_passed': True, 'reconstructed_commits': len(chain)}
(out / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'checkpoint': str(out), 'changed_files': len(changed), 'patch_bytes': len(patch), **result}, indent=2))
