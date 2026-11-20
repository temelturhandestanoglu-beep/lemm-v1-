#!/usr/bin/env python3
"""Run established gates once for one clean, newly frozen source revision."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'storage-winheaders-validation'
REPO = ROOT / 'lemmylevni-storage-winheaders'
PREVIOUS = ROOT / 'profile-optimized-validation'
CONTROLLER = ROOT / 'release20-evidence/delivery-tools/run-build-controller.py'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    def git(*argv):
        return subprocess.check_output(['git', '-C', str(REPO), *argv], text=True).strip()
    if git('rev-parse', 'HEAD') != args.revision or git('status', '--porcelain'):
        raise SystemExit('New source must match the requested revision and be clean.')
    if git('rev-list', '--parents', '-n', '1', 'HEAD').split() != [args.revision, '6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739']:
        raise SystemExit('The new source must be the single reviewed child of frozen 6a92b2c.')
    record_path = OUT / 'GATE-RUN.json'
    if record_path.exists() or record_path.is_symlink():
        raise SystemExit('Refusing to overwrite an earlier gate run.')
    for name in ('controllers', 'cpu', 'core', 'nr-runtime', 'host', 'dxgi', 'd3d9', 'opengl32', 'internal-package', 'installer'):
        path = OUT / name
        if path.exists() or path.is_symlink():
            raise SystemExit('Every gate output must be fresh before any write: ' + str(path))
    if (OUT / 'STOP').exists() or (OUT / 'STOP').is_symlink():
        raise SystemExit('Refusing to start with a stop file already present.')
    frozen_path = OUT / 'SOURCE-IDENTITY.json'
    if not frozen_path.is_file() or frozen_path.is_symlink():
        raise SystemExit('A frozen SOURCE-IDENTITY.json is required before the gate run.')
    frozen_sha = sha(frozen_path)
    frozen = read(frozen_path)
    source_tree = git('rev-parse', 'HEAD^{tree}')
    prior_revision = read(PREVIOUS / 'SOURCE-IDENTITY.json')['source_revision']
    if (args.revision == prior_revision or frozen.get('source_revision') != args.revision
            or frozen.get('source_tree') != source_tree or frozen.get('source_clean') is not True):
        raise SystemExit('Source identity must identify the new clean revision and tree.')
    identity = runpy.run_path(str(REPO / 'packaging/h025/rebuild/source_identity.py'))
    snapshot = identity['source_snapshot'](REPO)
    source_digest = identity['snapshot_digest'](snapshot)
    if (snapshot['revision'] != args.revision or frozen.get('source_manifest_sha256') != source_digest
            or type(frozen.get('source_files')) is not int or frozen['source_files'] != len(snapshot['files'])):
        raise SystemExit('Frozen source identity does not match the committed source bytes.')
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    pwsh_directory = ROOT / 'build-tools/pwsh-7.4.6'
    assert (pwsh_directory / 'pwsh').is_file()
    env['PATH'] = str(pwsh_directory) + os.pathsep + env.get('PATH', '')
    resolved_pwsh = shutil.which('pwsh', path=env['PATH'])
    assert resolved_pwsh == str(pwsh_directory / 'pwsh')
    for key, value in read(PREVIOUS / 'cpu/results.json')['sanitizer_environment'].items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    worker_roles = ('core', 'nr-runtime', 'host', 'dxgi', 'd3d9', 'opengl32')
    dependent_roles = ('internal-package', 'installer-matrix')
    commands = {}
    for role in worker_roles + dependent_roles:
        previous = read(PREVIOUS / 'controllers' / (role + '.json'))
        if previous['source_revision'] != prior_revision or previous['status'] != 'passed' or previous['exit_code'] != 0:
            raise SystemExit('Prior command lacks passed source provenance: ' + role)
        commands[role] = [part.replace(str(ROOT / 'lemmylevni-profile-optimized'), str(REPO))
                          .replace(str(PREVIOUS), str(OUT))
                          .replace(prior_revision, args.revision) for part in previous['command']]
    records = OUT / 'controllers'
    records.mkdir(parents=True)
    result = dict(schema=1, source_revision=args.revision, source_tree=source_tree,
                  source_identity_sha256=frozen_sha, source_manifest_sha256=source_digest,
                  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  records=[], passed=False, runner_sha256=sha(Path(__file__)),
                  resolved_powershell=resolved_pwsh)
    def save():
        record_path.write_text(json.dumps(result, indent=2) + '\n')
    save()

    def run(role, command):
        controller_record = records / (role + '.json')
        driver = ['python3', '-B', str(CONTROLLER), '--repo', str(REPO), '--revision', args.revision,
                  '--target', role, '--record', str(controller_record), '--log', str(records / (role + '.log')),
                  '--stop-file', str(OUT / 'STOP'), '--', *command]
        with (records / (role + '.driver.log')).open('wb') as stream:
            completed = subprocess.run(driver, cwd=REPO, env=env, stdout=stream, stderr=subprocess.STDOUT)
        item = dict(role=role, exit_code=completed.returncode, controller=str(controller_record.relative_to(ROOT)))
        if controller_record.exists():
            data = read(controller_record)
            item.update(status=data['status'], seconds=data.get('elapsed_seconds'))
        print(json.dumps(item), flush=True)
        return item

    jobs = [('cpu', ['python3', '-B', str(REPO / 'packaging/v20/run_cpu.py'), '--repo', str(REPO), '--out', str(OUT / 'cpu')])]
    jobs += [(role, commands[role]) for role in worker_roles]
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(run, *job) for job in jobs]
        for future in as_completed(futures):
            result['records'].append(future.result())
            save()
    if all(item['exit_code'] == 0 and item.get('status') == 'passed' for item in result['records']):
        for role in dependent_roles:
            item = run(role, commands[role])
            result['records'].append(item)
            save()
            if item['exit_code'] != 0 or item.get('status') != 'passed':
                break
    result.update(passed=len(result['records']) == 9 and all(
        item['exit_code'] == 0 and item.get('status') == 'passed' for item in result['records']),
        finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        final_source_clean=not git('status', '--porcelain'), final_source_revision=git('rev-parse', 'HEAD'))
    result['passed'] = (result['passed'] and result['final_source_clean']
                        and result['final_source_revision'] == args.revision
                        and sha(frozen_path) == frozen_sha)
    save()
    print(json.dumps(dict(passed=result['passed'], records=len(result['records']), source_revision=args.revision)), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
