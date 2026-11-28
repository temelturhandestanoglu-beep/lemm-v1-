#!/usr/bin/env python3
"""Run the full committed CPU workflow for a runtime-only hotfix.

The inherited full-release Context also requires a shared core/package version.
HF3 intentionally replaces only the NR runtime and retains the HF2 core. This
adapter binds the same committed workflow commands and result gates to the clean
hotfix revision. Independent long groups start first; the GPU groups remain
exclusive. This does not assert that a full three-role package was built.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path('/workspace/library-files/lemmylevni-r5-hf3-20261129')
REPO = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/source-r4-hotfix')
RUNNERS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128/runners')
sys.path.insert(0, str(RUNNERS))
import cpu_parallel_hf3 as cpu_parallel
from release_context import Config, require, sha, write_new


def load_identity():
    path = REPO / 'packaging/h025/rebuild/source_identity.py'
    spec = importlib.util.spec_from_file_location('hf3_source_identity', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HotfixWorkflowContext:
    def __init__(self, revision):
        self.repo, self.build = REPO, ROOT / 'build'
        self.cfg = Config(ROOT / 'notes/workflow-config.json')
        self.builder = SimpleNamespace(identity=load_identity())
        self.revision = revision
        self.before = self.builder.identity.source_snapshot(REPO)
        require(self.before['revision'] == revision, 'Requested hotfix revision differs')
        require(not subprocess.check_output(['git', 'status', '--porcelain'], cwd=REPO),
                'Source must be clean before running tests')
        self.tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=REPO, text=True).strip()
        self.digest = self.builder.identity.snapshot_digest(self.before)
        write_new(self.build / 'workflow-source-freeze.json', {
            'schema': 1, 'revision': revision, 'tree': self.tree,
            'source_manifest_sha256': self.digest, 'clean': True,
            'scope': 'Full committed CPU workflow; NR runtime-only hotfix, existing HF2 core retained',
            'adapter_sha256': sha(Path(__file__)),
            'workflow_runner_sha256': sha(Path(cpu_parallel.__file__).resolve()),
            'tool_context_sha256': sha(RUNNERS / 'release_context.py'),
        })

    def snapshot(self):
        require(not subprocess.check_output(['git', 'status', '--porcelain'], cwd=REPO),
                'Source changed during workflow')
        current = self.builder.identity.source_snapshot(REPO)
        require(current == self.before, 'Source content differs from hotfix freeze')
        return current

    def binding(self):
        return dict(source_revision=self.revision, source_tree=self.tree,
                    source_manifest_sha256=self.digest, release_build='base-r5-hf3-runtime',
                    runner_config_sha256=self.cfg.digest,
                    freeze_sha256=sha(self.build / 'workflow-source-freeze.json'))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Optimized Python cannot be used for validation')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    raise SystemExit(cpu_parallel.run(HotfixWorkflowContext(args.revision)))
