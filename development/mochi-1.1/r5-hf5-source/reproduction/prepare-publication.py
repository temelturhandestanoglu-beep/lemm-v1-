#!/usr/bin/env python3
"""Prepare source reconstruction and bounded private evidence for the one-DLL HF5 repair."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path('/workspace/library-files/lemmylevni-r5-hf5-20261129')
SOURCE = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix')
PREFIX = 'development/mochi-1.1/r5-hf5-source'
COMMIT = (ROOT / 'notes/expected-commit.txt').read_text().strip()
if not __debug__:
    raise RuntimeError('Optimized Python is not supported')
# Retain the validated bytes for the plan digests, including the two identity-bearing receipts.
bound = {name: (ROOT / name).read_bytes() for name in ('delivery/manifest.json', 'build/cpu/results.json')}
manifest = json.loads(bound['delivery/manifest.json'])
tests = json.loads(bound['build/cpu/results.json'])
assert manifest['source_commit'] == tests['source_commit'] == COMMIT
assert set(manifest['payload']) == {'OptiScaler64/OptiScaler.dll'}, 'unexpected delivery payload'
assert tests['passed'] and len(tests['steps']) == 48
assert all(row['exit'] == 0 for row in tests['steps'])

def checkpoint_files():
    folder = ROOT / 'delivery/source-checkpoint'
    files = {}

    def read(name):
        path = folder / name
        assert path.is_file() and not path.is_symlink(), f'missing or indirect checkpoint file: {name}'
        files[name] = path.read_bytes()
        return files[name]

    def check_patch(name, parent, revision, recorded_sha):
        data = read(name)
        assert hashlib.sha256(data).hexdigest() == recorded_sha, f'patch digest mismatch: {name}'
        # Check against immutable Git objects as well. A changed patch plus an updated
        # digest in checkpoint.json must not inherit a previous reconstruction receipt.
        original = subprocess.check_output([
            'git', '--no-optional-locks', '-C', str(SOURCE), 'diff', '--binary', '--full-index',
            '--no-renames', '--no-ext-diff', '--no-textconv', parent, revision, '--'])
        assert original == data, f'patch differs from verified Git revisions: {name}'
        return data

    record = json.loads(read('checkpoint.json'))
    receipt = json.loads(read('verification.json'))
    base, head, tree = (manifest[key] for key in ('base_source_commit', 'source_commit', 'source_tree'))
    assert all(re.fullmatch('[0-9a-f]{40}', oid) for oid in (base, head, tree)), 'invalid delivery Git identity'
    assert (record['base_source_commit'], record['source_commit'], record['source_tree']) == (base, head, tree), \
        'checkpoint differs from delivery base, head or tree'
    chain = record['commit_chain']
    assert isinstance(chain, list) and chain, 'empty ordered commit chain'
    assert receipt['passed'] is True and receipt['ordered_commit_reconstruction_passed'] is True, \
        'checkpoint reconstruction did not pass'
    assert receipt['original_worktree_clean'] is True, 'reconstruction used an unclean source'
    assert (receipt['reconstructed_commit'], receipt['expected_tree'], receipt['reconstructed_tree']) == (head, tree, tree), \
        'reconstruction receipt differs from delivery'
    assert receipt['reconstructed_commits'] == len(chain), 'reconstructed commit count differs from chain'

    parent = base
    for i, step in enumerate(chain):
        revision, step_tree = step['revision'], step['tree']
        assert all(re.fullmatch('[0-9a-f]{40}', oid) for oid in (revision, step_tree)), 'invalid step identity'
        assert step['parent'] == parent, f'broken parent chain at step {i}'
        name = f'step-{i:02d}-{parent[:7]}-to-{revision[:7]}.patch'
        assert step['patch'] == name, f'wrong ordered patch name at step {i}'
        raw = read(revision + '.commit')
        assert hashlib.sha256(raw).hexdigest() == step['raw_commit_sha256'], f'raw commit digest mismatch: {revision}'
        git_id = hashlib.sha1(b'commit ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        assert git_id == revision, f'raw Git commit identity mismatch: {revision}'
        headers = raw.split(b'\n\n', 1)[0].splitlines()
        assert [line[5:] for line in headers if line.startswith(b'tree ')] == [step_tree.encode()], \
            f'raw commit tree mismatch: {revision}'
        assert [line[7:] for line in headers if line.startswith(b'parent ')] == [parent.encode()], \
            f'raw commit parent mismatch: {revision}'
        check_patch(name, parent, revision, step['patch_sha256'])
        parent = revision

    assert parent == head and chain[-1]['tree'] == tree, 'ordered chain did not reach delivery commit and tree'
    assert record['raw_commit_sha256'] == chain[-1]['raw_commit_sha256'], 'terminal raw commit digest mismatch'
    combined = check_patch('r5-hf4-to-r5-hf5.patch', base, head, record['patch_sha256'])
    assert len(combined) == record['patch_bytes'], 'combined patch size mismatch'
    return files

selection = []
for name, data in sorted(checkpoint_files().items()):
    relative = 'delivery/source-checkpoint/' + name
    bound[relative] = data
    selection.append((relative, name))
selection += [
    ('delivery/manifest.json', 'evidence/delivery-manifest.json'),
    ('build/core/build-result.json', 'evidence/build/core-build-result.json'),
    ('build/core-execution.json', 'evidence/build/core-execution.json'),
    ('build/cpu/results.json', 'evidence/workflow-results.json'),
    ('build/workflow-source-freeze.json', 'evidence/workflow-source-freeze.json'),
    ('evidence/independent-review.json', 'evidence/independent-review.json'),
    ('evidence/abi-comparison.json', 'evidence/abi-comparison.json'),
    ('evidence/hf4-game-analysis.json', 'evidence/hf4-game-analysis.json'),
    ('evidence/input-manifest.json', 'evidence/input-manifest.json'),
]
for p in sorted((ROOT / 'reviews').rglob('*')):
    if p.is_file() and p.suffix in ('.json', '.md'):
        selection.append((str(p.relative_to(ROOT)), 'evidence/' + str(p.relative_to(ROOT))))
for p in sorted((ROOT / 'evidence/task-reports').iterdir()):
    if p.is_file() and p.suffix == '.md':
        selection.append((str(p.relative_to(ROOT)), 'evidence/tasks/' + p.name))
# Machine receipts keep each focused RED/GREEN result and exact source binding.
# The implementer's report retains commands and expected failure explanations.
for p in sorted((ROOT / 'build/focused').rglob('results.json')):
    selection.append((str(p.relative_to(ROOT)), 'evidence/focused/' + str(p.relative_to(ROOT / 'build/focused'))))
selection += [('notes/' + name, 'reproduction/' + name) for name in (
    'build-core.py', 'run-workflow.py', 'cpu_parallel_hf5.py', 'validate-delivery.py',
    'make-source-checkpoint.py', 'prepare-publication.py', 'workflow-config.json', 'analyze-hf4-inputs.py')]
rows = []
for relative, target in selection:
    data = bound[relative] if relative in bound else (ROOT / relative).read_bytes()
    data.decode('utf-8')
    rows.append({'local': relative, 'path': PREFIX + '/' + target, 'bytes': len(data),
                 'sha256': hashlib.sha256(data).hexdigest(),
                 'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()})
assert len({row['path'] for row in rows}) == len(rows)
out = ROOT / 'evidence/github-publication'
out.mkdir(parents=True, exist_ok=True)
plan = {'schema': 1, 'repository': 'temelturhandestanoglu-beep/lemm-v1-',
        'branch': 'work/mochi-1.1-r5-hf5-' + COMMIT[:7] + '-20261129',
        'base_tree': '2aca722cfdd3792156e1294b2830d057ffcd9ffd',
        'parent_commit': 'dc7dda7507b309e7324eea1ccfce24e7b9fcf208',
        'source_commit': COMMIT, 'source_tree': manifest['source_tree'], 'files': rows}
(out / 'upload-plan.json').write_text(json.dumps(plan, indent=2) + '\n')
print(json.dumps({'files': len(rows), 'bytes': sum(row['bytes'] for row in rows),
                  'plan': str(out / 'upload-plan.json')}))
