"""Execute frozen product builds with durable, redacted phase records."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from advance import verify_fps_inputs
from common import (BASE_REVISION, BINARIES, BRANCH, JOB, REPOSITORY, checked_bytes, git, public_env,
                    redact_text, require, sha, verify_identity, write_json)

HERE = Path(__file__).resolve().parent
PINNED_CHECKOUTS = {
    'checkpoint': 'a79971b5e654a4d610a8d8d543d9df48003cfd86',
    'fps': 'd1e92e277a69722e67c3a6d6f1be4d0256078ce6',
    'chain': '68cb4fdde722944b765e97f220c0ce773e754125',
}


class Runner:
    def __init__(self, root, spec):
        self.root, self.spec = Path(root), spec
        self.status = dict(schema=1, product_revision=spec['product']['revision'],
                           product_version=spec['product_version'], passed=False, stages=[])
        write_json(self.root / 'status.json', self.status)

    def run(self, name, command, *, cwd=None, env=None, timeout=7200, required=True):
        started = time.monotonic()
        log = self.root / 'phases' / (name + '.log')
        log.parent.mkdir(parents=True, exist_ok=True)
        row = dict(name=name, status='running', log=log.relative_to(self.root).as_posix())
        self.status['stages'].append(row)
        write_json(self.root / 'status.json', self.status)
        print(json.dumps({'stage': name, 'status': 'running'}), flush=True)
        try:
            process = subprocess.Popen(command, cwd=cwd, env=env or public_env(), stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            try:
                output, _ = process.communicate(timeout=timeout)
                code = process.returncode
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    output, _ = process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    output, _ = process.communicate(timeout=10)
                output, code = output + b'\nControlled phase process-group timeout.\n', 124
        except OSError as error:
            output, code = str(error).encode('utf-8'), 125
        raw = redact_text(output.decode('utf-8', errors='replace')).encode('utf-8')
        log.write_bytes(raw)
        row.update(status='passed' if code == 0 else 'failed', exit_code=code,
                   seconds=round(time.monotonic() - started, 3), log_sha256=sha(raw), log_bytes=len(raw))
        write_json(self.root / 'status.json', self.status)
        print(json.dumps(row, sort_keys=True), flush=True)
        if required:
            require(code == 0, 'Phase failed: ' + name)
        return code


def validate_build(root, spec):
    root = Path(root)
    product = spec['product']
    roles = {}
    for role, (filename, architecture) in BINARIES.items():
        directory = root / 'build' / role
        receipt = json.loads((directory / 'build-result.json').read_text())
        require(receipt.get('passed') is True and receipt.get('source_matches_revision') is True and
                receipt.get('source_unchanged') is True and receipt['source_revision'] == product['revision'],
                'Build source gate failed: ' + role)
        binary = directory / filename
        require(binary.is_file() and not binary.is_symlink(), 'Missing native binary: ' + role)
        checked_bytes(binary.read_bytes(), receipt, role)
        # PE machine is independently verified, including the three x86 proxies.
        import struct
        data = binary.read_bytes()
        require(data[:2] == b'MZ', 'Not a PE binary: ' + role)
        offset = struct.unpack_from('<I', data, 60)[0]
        require(data[offset:offset + 4] == b'PE\0\0' and
                struct.unpack_from('<H', data, offset + 4)[0] == (0x8664 if architecture == 'x64' else 0x14c),
                'Unexpected PE architecture: ' + role)
        if role in ('core', 'nr', 'daniel-carrier'):
            require(receipt.get('full_clean_build') is True, 'Clean build gate failed: ' + role)
        if role == 'core':
            for key in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders'):
                require(receipt.get(key, {}).get('passed') is True, 'Core shader gate failed: ' + key)
        roles[role] = dict(bytes=receipt['bytes'], sha256=receipt['sha256'], architecture=architecture)
    cpu = json.loads((root / 'build/cpu/results.json').read_text())
    require(cpu.get('passed') is True and cpu.get('source_unchanged') is True and
            cpu['source_commit'] == product['revision'] and
            cpu['source_manifest_sha256'] == product['canonical_manifest_sha256'] and
            cpu['workflow_sha256'] == spec['cpu_workflow_sha256'] and
            len(cpu['steps']) == spec['expected_cpu_groups'] and
            all(step['exit'] == 0 for step in cpu['steps']), 'Full current CPU workflow gate failed')
    package = json.loads((root / 'package-sources/results.json').read_text())
    require(package['passed'] is True, 'Installer source parsing gate failed')
    return dict(passed=True, roles=roles, cpu_groups=len(cpu['steps']), package_source_scripts=len(package['scripts']),
                final_installer_matrix_executed=False, physical_gpu_executed=False, game_executed=False)


def execute(root, checkpoint, fps, chain):
    spec = json.loads((HERE / 'source.json').read_text())
    require(spec['schema'] == 1 and spec['finalized'] is True and spec['product_version'] == '2.3.8.1' and
            spec['base']['revision'] == BASE_REVISION, 'Reviewed product specification is required')
    require(os.environ.get('GITHUB_REPOSITORY') == REPOSITORY and
            os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH and os.environ.get('GITHUB_JOB') == JOB,
            'Workflow execution context differs')
    root = Path(root).absolute()
    require(not root.exists() and not root.is_symlink(), 'Build root must be new')
    root.mkdir(parents=True)
    runner = Runner(root, spec)
    try:
        require(shutil.disk_usage(root).free >= 10 * 1024**3, 'At least 10 GiB free build space is required')
        for name, directory in [('checkpoint', checkpoint), ('fps', fps), ('chain', chain)]:
            require(git(directory, 'rev-parse', 'HEAD').decode('ascii').strip() == PINNED_CHECKOUTS[name],
                    'Immutable checkout differs: ' + name)
            require(not git(directory, 'status', '--porcelain=v1', '--untracked-files=all'),
                    'Immutable checkout is dirty: ' + name)
        inputs = Path(fps).resolve() / 'development/fps-priority'
        checkpoints = Path(chain).resolve() / 'checkpoints'
        write_json(root / 'fps-inputs.json', verify_fps_inputs(inputs, checkpoints))
        source = root / 'source'
        runner.run('restore-fps', [sys.executable, '-B', str(inputs / 'restore.py'), '--inputs', str(inputs),
            '--checkpoint', str(Path(checkpoint).resolve()), '--out', str(source), '--receipt', str(root / 'fps-restore.json')],
            timeout=900)
        runner.run('restore-final-source', [sys.executable, '-B', str(HERE / 'advance.py'), '--repo', str(source),
            '--checkpoints', str(checkpoints), '--scratch', str(root / 'bundles'), '--spec', str(HERE / 'source.json'),
            '--receipt', str(root / 'source-restore.json')], timeout=900)
        verify_identity(source, spec['product'])
        require(sha((source / spec['build_script']).read_bytes()) == spec['build_script_sha256'] and
                sha((source / spec['cpu_workflow']).read_bytes()) == spec['cpu_workflow_sha256'],
                'Build entry points differ from frozen source')
        runner.run('bootstrap-tools', [sys.executable, '-B', str(HERE / 'bootstrap_tools.py'), 'all',
                    '--source', str(source), '--out', str(root / 'support')], timeout=2700)
        env = public_env()
        env['LEMMYLEVNI_CORE_JOBS'] = '2'
        build_code = runner.run('seven-role-build-and-cpu', ['bash', str(source / spec['build_script']),
                    str(root / 'support'), str(root / 'build')], cwd=source, env=env, timeout=7200, required=False)
        pwsh = root / 'support/tools/pwsh-7.4.6/pwsh'
        package_code = runner.run('package-source-parse', [str(pwsh), '-NoProfile', '-NonInteractive', '-File',
                    str(HERE / 'package_sources.ps1'), '-SourceRoot', str(source),
                    '-Output', str(root / 'package-sources/results.json')], timeout=300, required=False)
        write_json(root / 'source-after-build.json', verify_identity(source, spec['product']))
        require(build_code == 0 and package_code == 0, 'Product build or source verification failed')
        acceptance = validate_build(root, spec)
        write_json(root / 'build-acceptance.json', acceptance)
        runner.status.update(passed=True, acceptance=acceptance)
    except Exception as error:
        runner.status.update(passed=False, error=redact_text(type(error).__name__ + ': ' + str(error)))
    finally:
        write_json(root / 'status.json', runner.status)
        print('LEMMYLEVNI_EXECUTION_STATUS ' + json.dumps(runner.status, sort_keys=True), flush=True)
    return 0 if runner.status['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--fps', type=Path, required=True)
    parser.add_argument('--chain', type=Path, required=True)
    args = parser.parse_args()
    return execute(args.root, args.checkpoint, args.fps, args.chain)


if __name__ == '__main__':
    raise SystemExit(main())
