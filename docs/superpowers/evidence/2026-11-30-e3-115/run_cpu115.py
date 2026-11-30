#!/usr/bin/env python3
"""Run the unchanged 53 CPU workflow groups on a recorded in-progress worktree.

This is per-item regression evidence, not a final clean-release source attestation.
The final D runner separately checks the frozen committed release identity.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import yaml


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def snapshot(repo):
    git = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args])
    names = set(git('ls-files', '-z').split(b'\0'))
    names.update(git('ls-files', '--others', '--exclude-standard', '-z').split(b'\0'))
    names.discard(b'')
    files = {}
    for raw in sorted(names):
        name = raw.decode()
        path = repo / name
        if path.is_symlink():
            raise RuntimeError('Source symlink: ' + name)
        files[name] = sha(path) if path.is_file() else None
    return dict(head=git('rev-parse', 'HEAD').decode().strip(),
                head_tree=git('rev-parse', 'HEAD^{tree}').decode().strip(),
                status=git('status', '--porcelain=v1', '--untracked-files=all').decode(),
                files=files)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--stage', required=True)
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.exists() or out.is_relative_to(repo):
        raise RuntimeError('New external output directory required')
    before = snapshot(repo)
    workflow = repo / '.github/workflows/birim-testleri.yml'
    steps = [s for s in yaml.safe_load(workflow.read_bytes())['jobs']['test']['steps'] if 'run' in s]
    expected = json.loads((repo / 'packaging/v114/cpu_group_ids.json').read_text())
    actual = [dict(index=i, name=s['name']) for i, s in enumerate(steps, 1)]
    if actual != expected or len(steps) != 53:
        raise RuntimeError('The unchanged 53 canonical group identities are required')
    out.mkdir(parents=True)
    before_digest = hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest()
    write(out / 'groups.json', actual)
    (out / 'workflow.yml').write_bytes(workflow.read_bytes())
    support = Path('/workspace/lemmylevni-tools')
    env = dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE='1', ASAN_OPTIONS='detect_leaks=0',
               LSAN_OPTIONS='detect_leaks=0', POWERSHELL_TELEMETRY_OPTOUT='1',
               DOTNET_CLI_TELEMETRY_OPTOUT='1', VSCMD_SKIP_SENDTELEMETRY='1',
               POWERSHELL_UPDATECHECK='Off', DOTNET_EnableDiagnostics='0',
               LEMMYLEVNI_DXC=str(support / 'windows-cross/dxc/bin/dxc'),
               LEMMYLEVNI_VULKAN_ICD=str(support / 'software-vulkan/lavapipe.json'),
               LEMMYLEVNI_TEST_VK_ICD=str(support / 'software-vulkan/lavapipe.json'),
               PWSH=str(support / 'pwsh-7.4.6/pwsh'))
    env['PATH'] = str(support / 'pwsh-7.4.6') + os.pathsep + env.get('PATH', '')
    env.pop('GITHUB_ACTIONS', None)
    write(out / 'environment.json', {k: env[k] for k in ('ASAN_OPTIONS', 'LSAN_OPTIONS',
          'LEMMYLEVNI_DXC', 'LEMMYLEVNI_VULKAN_ICD', 'LEMMYLEVNI_TEST_VK_ICD', 'PWSH')})
    exclusive = {36, 41, 46}
    started = time.monotonic()

    def run(index):
        step = steps[index - 1]
        work = out / 'runner-temp' / f'group-{index:02d}'
        temp = work / 'tmp'; temp.mkdir(parents=True)
        runner = work / 'runner'; runner.mkdir()
        local = dict(env, RUNNER_TEMP=str(runner), TMPDIR=str(temp), TMP=str(temp), TEMP=str(temp))
        script, log = out / f'{index:02d}.sh', out / f'{index:02d}.log'
        script.write_text(step['run'])
        began = time.monotonic()
        print(json.dumps(dict(event='start', index=index, name=step['name']), ensure_ascii=False), flush=True)
        with log.open('wb') as stream:
            process = subprocess.Popen(['bash', str(script)], cwd=repo, env=local,
                                       stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=1800)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL); process.wait(); code = 124
        row = dict(index=index, name=step['name'], exit=code,
                   seconds=round(time.monotonic() - began, 3), script=script.name,
                   script_sha256=sha(script), log=log.name, log_sha256=sha(log),
                   command=['bash', str(script)], cwd=str(repo), exclusive=index in exclusive)
        removed = 0
        for generated in work.rglob('*'):
            if generated.is_file() and not generated.is_symlink() and generated.suffix.lower() not in ('.json','.log','.txt','.csv','.sh'):
                generated.unlink(); removed += 1
        row['generated_files_removed'] = removed
        write(out / f'{index:02d}.receipt.json', row)
        print(json.dumps(dict(event='complete', index=index, exit=code, seconds=row['seconds'])), flush=True)
        return row

    priority = [46, 44, 5, 24, 9, 8]
    schedule = priority + [i for i in range(1, 54) if i not in priority]
    rows = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run, i): i for i in schedule if i not in exclusive}
        for future in as_completed(futures):
            rows[futures[future]] = future.result()
    for index in sorted(exclusive):
        rows[index] = run(index)
    after = snapshot(repo)
    after_digest = hashlib.sha256(json.dumps(after,sort_keys=True).encode()).hexdigest()
    ordered = [rows[i] for i in range(1, 54)]
    report = dict(source_tree=before['head_tree'], changed_files=[p for p in sorted(set(before['files'])|set(after['files'])) if before['files'].get(p)!=after['files'].get(p)], stage=args.stage, kind='in-progress-worktree-regression',
                  passed=before == after and all(r['exit'] == 0 for r in ordered),
                  passed_groups=sum(r['exit'] == 0 for r in ordered), failed_groups=sum(r['exit'] != 0 for r in ordered),
                  skipped_groups=0, source_unchanged=before == after, source_head=before['head'],
                  source_manifest_sha256=before_digest,
                  source_manifest_sha256_after=after_digest,
                  workflow_sha256=sha(workflow), steps=ordered, workers=args.workers,
                  seconds=round(time.monotonic() - started, 3), finished_utc=datetime.now(timezone.utc).isoformat(),
                  final_release_attestation=False, windows_executed=False, physical_gpu_executed=False,
                  game_executed=False, runner_sha256=sha(__file__))
    write(out / 'results.json', report)
    print(json.dumps({k: report[k] for k in ('stage', 'passed', 'passed_groups', 'failed_groups', 'source_unchanged', 'seconds')}), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
