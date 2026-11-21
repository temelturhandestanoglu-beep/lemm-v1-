#!/usr/bin/env python3
"""Recover exact source commits in a fresh clone of the pinned baseline bundle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, required=True)
p.add_argument('--checkpoint', type=Path, required=True)
p.add_argument('--sha256', required=True)
p.add_argument('--commit', required=True)
p.add_argument('--tree', required=True)
p.add_argument('--record', type=Path, required=True)
a = p.parse_args()
data = a.checkpoint.read_bytes()
assert hashlib.sha256(data).hexdigest() == a.sha256
c = json.loads(data)
assert c['schema'] == 1
assert c['base']['commit'] == '1005060dda55b2422bcc6be60dca8e52fd9b04e8'
assert c['base']['tree'] == '9bfbc32d080ad2cbc09c301ff4ec387e88a9eee8'
assert c['target']['commit'] == a.commit and c['target']['tree'] == a.tree
assert not a.record.exists()
env = dict(os.environ, GIT_NO_REPLACE_OBJECTS='1', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
index = a.repo.resolve().parent / 'checkpoint-replay.index'
assert not index.exists()
index_env = dict(env, GIT_INDEX_FILE=str(index))
def git(*argv, input=None, index_only=False):
    return subprocess.run(['git', '-C', str(a.repo), *argv], input=input,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=index_env if index_only else env, check=True).stdout
def rev(*argv):
    return git('rev-parse', *argv).decode().strip()
assert rev('HEAD') == c['base']['commit'] and rev('HEAD^{tree}') == c['base']['tree']
assert not git('status', '--porcelain')
parent, verified = c['base']['commit'], []
for step in c['steps']:
    commit, tree = step['commit'], step['tree']
    raw, patch = step['raw_commit'].encode('utf-8'), step['patch'].encode('utf-8')
    assert step['parent'] == parent
    assert hashlib.sha256(patch).hexdigest() == step['patch_sha256']
    headers = raw.split(b'\n\n', 1)[0].splitlines()
    assert headers[0] == ('tree ' + tree).encode()
    assert [line for line in headers if line.startswith(b'parent ')] == [('parent ' + parent).encode()]
    git('read-tree', parent, index_only=True)
    if patch:
        git('apply', '--cached', '--check', '--whitespace=nowarn', '-', input=patch, index_only=True)
        git('apply', '--cached', '--whitespace=nowarn', '-', input=patch, index_only=True)
    assert git('write-tree', index_only=True).decode().strip() == tree
    assert git('hash-object', '-t', 'commit', '-w', '--stdin', input=raw).decode().strip() == commit
    verified.append(dict(commit=commit, tree=tree))
    parent = commit
assert parent == a.commit
git('-c', 'core.hooksPath=/dev/null', 'checkout', '--quiet', '--detach', a.commit)
git('fsck', '--full', '--strict', a.commit)
assert rev('HEAD') == a.commit and rev('HEAD^{tree}') == a.tree
assert git('ls-files', '-z').count(b'\x00') == c['target']['file_count']
assert not git('status', '--porcelain=v1', '--untracked-files=all')
index.unlink()
record = dict(schema=1, passed=True, source_revision=a.commit, source_tree=a.tree,
    checkpoint_sha256=a.sha256, source_files=c['target']['file_count'], steps=verified,
    standalone_baseline_restored=True, exact_commit_graph_recovered=True, fsck_passed=True,
    source_clean=True, tests_reexecuted=False, repository=str(a.repo.resolve()))
a.record.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record))
