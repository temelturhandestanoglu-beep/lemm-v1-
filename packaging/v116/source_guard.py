"""Exact 1.1.6 source and version checks for the canonical CPU workflow."""
import importlib.util
from pathlib import Path
import re
import subprocess

BASE = 'b885f390ef6a8266ad364555c2e809855eb46ef7'
BASE_TREE = 'b937e4c86efee330409c3d29990e09e9afa860a1'
BRANCH = 'work/lemmylevni-1.1.6'


def frozen_source(repo, revision):
    repo = Path(repo).resolve()
    def git(*args):
        return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise RuntimeError('Full committed revision required')
    if git('rev-parse', 'HEAD') != revision or git('branch', '--show-current') != BRANCH:
        raise RuntimeError('Expected exact 1.1.6 branch and HEAD')
    if git('status', '--porcelain=v1', '--untracked-files=all'):
        raise RuntimeError('CPU source is not clean')
    if revision == BASE or git('rev-parse', BASE + '^{tree}') != BASE_TREE:
        raise RuntimeError('Exact 1.1.5 source baseline differs')
    subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', BASE, revision], check=True)
    path = repo / 'packaging/h025/rebuild/source_identity.py'
    spec = importlib.util.spec_from_file_location('v116_source_identity', path)
    identity = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(identity)
    snapshot = identity.source_snapshot(repo)
    if snapshot['revision'] != revision:
        raise RuntimeError('CPU source snapshot revision differs')
    return snapshot, git('rev-parse', 'HEAD^{tree}')


def release_version(repo, versions):
    expected = versions.read_version(repo)
    if expected != {'text': '1.1.6', 'fixed': [1, 1, 6, 0]}:
        raise RuntimeError('Expected fork 1.1.6 / PE 1.1.6.0')
    text = (Path(repo) / versions.HEADER).read_text()
    markers = re.findall(r'^[ \t]*#[ \t]*define[ \t]+VER_FORK_RELEASE_BUILD\b([^\r\n]*)$', text, re.M)
    if len(markers) != 1 or markers[0].strip() != '"release-1.1.6"':
        raise RuntimeError('Expected exactly release-1.1.6')
    return expected
