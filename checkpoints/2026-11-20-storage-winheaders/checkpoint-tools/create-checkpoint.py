#!/usr/bin/env python3
"""Export only UTF-8 source deltas, exact Git identity, and scoped evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

BASE = '1005060dda55b2422bcc6be60dca8e52fd9b04e8'
BASE_TREE = '9bfbc32d080ad2cbc09c301ff4ec387e88a9eee8'
BASE_ZIP_SHA = '31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab'

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, required=True)
p.add_argument('--revision', required=True)
p.add_argument('--evidence', type=Path, required=True)
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
def git(*args):
    return subprocess.check_output(['git', '-C', str(a.repo), *args])
assert git('rev-parse', 'HEAD').decode().strip() == a.revision
assert not git('status', '--porcelain')
assert not a.out.exists() and not a.out.is_symlink()
assert git('rev-list', '--parents', '-n', '1', 'HEAD').decode().split() == [a.revision,
    '6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739']
git('merge-base', '--is-ancestor', BASE, a.revision)
parent, steps, paths = BASE, [], set()
for row in git('rev-list', '--reverse', '--topo-order', '--parents', BASE + '..' + a.revision).decode().splitlines():
    commit, previous = row.split()
    assert previous == parent
    numstat = git('diff', '--no-color', '--no-ext-diff', '--no-textconv', '--no-renames', '--numstat', parent, commit)
    assert not any(line.startswith(b'-\t-\t') for line in numstat.splitlines())
    patch = git('diff', '--no-color', '--no-ext-diff', '--no-textconv', '--no-renames', '--full-index',
                '--src-prefix=a/', '--dst-prefix=b/', parent, commit)
    assert b'\x00' not in patch and b'GIT binary patch' not in patch and b'Binary files ' not in patch
    changed = git('diff', '--no-renames', '--name-only', '-z', parent, commit).decode().split('\x00')
    for name in filter(None, changed):
        assert name.startswith(('OptiScaler/', 'tests/', 'packaging/v20/', 'docs/superpowers/plans/', 'docs/superpowers/specs/', '.github/workflows/'))
        assert Path(name).suffix.lower() not in ('.dll', '.exe', '.zip', '.bin', '.pt', '.onnx')
        paths.add(name)
    raw_commit = git('cat-file', 'commit', commit)
    steps.append(dict(parent=parent, commit=commit, tree=git('rev-parse', commit + '^{tree}').decode().strip(),
                      patch=patch.decode('utf-8'), patch_sha256=hashlib.sha256(patch).hexdigest(),
                      raw_commit=raw_commit.decode('utf-8')))
    parent = commit
assert parent == a.revision and steps
checkpoint_root = Path(__file__).resolve().parent.parent
prior_raw = (checkpoint_root / 'storage-vulkan-checkpoint/source-checkpoint.json').read_bytes()
assert hashlib.sha256(prior_raw).hexdigest() == '28ac11c9e66a71b9e6aa779de06c9af3e66ce7e6e3a44460d983a90419d172e8'
prior = json.loads(prior_raw)
profile_raw = (checkpoint_root / 'profile-checkpoint/source-checkpoint.json').read_bytes()
assert hashlib.sha256(profile_raw).hexdigest() == '0a817974b819b0f52dc4aa6df2f7a95298f8dab61290c297baec3561736aa09e'
profile = json.loads(profile_raw)
assert len(steps) == 8 and len(prior['steps']) == 7 and steps[:7] == prior['steps']
assert len(profile['steps']) == 5 and steps[:5] == profile['steps']
assert steps[7]['parent'] == prior['target']['commit'] == '6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739'
assert prior['target']['tree'] == '4cdb2c5c05b26ac3b9e900de02893b858e6f82f9'
evidence_bytes = a.evidence.read_bytes()
evidence = json.loads(evidence_bytes)
assert evidence['source_revision'] == a.revision
result = dict(schema=1, base=dict(commit=BASE, tree=BASE_TREE,
    archive='Lemmylevni-2.0.0-Tam-Kaynak.zip', archive_sha256=BASE_ZIP_SHA,
    library_file_id='libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117'),
    target=dict(commit=a.revision, tree=git('rev-parse', 'HEAD^{tree}').decode().strip(),
                file_count=git('ls-files', '-z').count(b'\x00')),
    changed_paths=sorted(paths), steps=steps,
    evidence=dict(file=a.evidence.name, sha256=hashlib.sha256(evidence_bytes).hexdigest(), report=evidence),
    scope='Private source continuation only; no product archive, vendor host, model weights, or release acceptance.')
a.out.parent.mkdir(parents=True, exist_ok=True)
with a.out.open('x') as stream:
    stream.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(dict(file=str(a.out), bytes=a.out.stat().st_size,
    sha256=hashlib.sha256(a.out.read_bytes()).hexdigest(), commits=len(steps),
    changed_files=len(paths), target=result['target'])))
