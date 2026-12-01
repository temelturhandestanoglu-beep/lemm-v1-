#!/usr/bin/env python3
"""Execute all 53 committed CPU workflow groups on the final clean 1.1.6 source.

No dependency installation, source modification, skipped group or command replacement.
The local pinned tools were restored before the final source was frozen.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import gzip
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import shutil
import sys
import time

import yaml

sys.dont_write_bytecode = True


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def cleanup_group(group, runner_temp):
    """Preserve and verify result/log bytes outside the group before cleanup."""
    group, runner_temp = Path(group), Path(runner_temp)
    if group.is_symlink() or group.parent.resolve() != runner_temp.resolve() or not group.is_dir():
        raise RuntimeError('CPU cleanup must name one owned runner-temp group')
    evidence = load('v115_cpu_retention', Path(__file__).parents[1] / 'v115/evidence.py')
    root = runner_temp.resolve().parent
    destination = root / 'group-evidence' / group.name
    if destination.exists() or destination.is_symlink():
        raise RuntimeError('CPU retained evidence output must be new')
    sources = []
    for path in sorted(group.rglob('*'), key=lambda item: item.relative_to(group).as_posix()):
        if path.suffix.lower() in evidence.CPU_EVIDENCE_SUFFIXES:
            if path.is_symlink() or not path.resolve().is_relative_to(group.resolve()):
                raise RuntimeError('CPU result/log cannot be linked outside its owned group')
            if path.is_file():
                sources.append(path)
    destination.mkdir(parents=True)
    records = []
    for path in sources:
        relative = path.relative_to(group).as_posix()
        evidence.safe_relative(relative)
        original_bytes, original_sha = path.stat().st_size, sha(path)
        encoding = 'gzip' if original_bytes > evidence.CPU_MAX_INLINE_BYTES else 'identity'
        target = destination / ('gzip' if encoding == 'gzip' else 'plain') / relative
        if encoding == 'gzip':
            target = target.with_name(target.name + '.gz')
        target.parent.mkdir(parents=True, exist_ok=True)
        if encoding == 'gzip':
            with path.open('rb') as source, target.open('xb') as output:
                with gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0, compresslevel=6) as compressed:
                    shutil.copyfileobj(source, compressed, length=1024 * 1024)
        else:
            shutil.copyfile(path, target)
        record = dict(source=relative, path=target.relative_to(root).as_posix(),
                      sha256=sha(target), bytes=target.stat().st_size, encoding=encoding,
                      uncompressed_sha256=original_sha, uncompressed_bytes=original_bytes)
        evidence.cpu_blob(root, record)
        if path.stat().st_size != original_bytes or sha(path) != original_sha:
            raise RuntimeError('CPU result/log changed during preservation')
        records.append(record)
    manifest = dict(schema=1, group=group.name, source_directory='runner-temp/' + group.name, files=records)
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    encoding = 'gzip' if len(raw) > evidence.CPU_MAX_INLINE_BYTES else 'identity'
    manifest_path = destination / ('manifest.json.gz' if encoding == 'gzip' else 'manifest.json')
    manifest_path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0) if encoding == 'gzip' else raw)
    ref = dict(schema=1, storage_scope='release-only', file_count=len(records),
               source_bytes=sum(record['uncompressed_bytes'] for record in records),
               manifest=dict(path=manifest_path.relative_to(root).as_posix(), sha256=sha(manifest_path),
                   bytes=manifest_path.stat().st_size, encoding=encoding,
                   uncompressed_bytes=len(raw), uncompressed_sha256=hashlib.sha256(raw).hexdigest()))
    evidence.validate_cpu_retained(root, {'index': int(group.name.removeprefix('group-')), 'retained_evidence': ref})
    shutil.rmtree(group)
    return ref


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--revision', required=True, help='Full final committed revision')
    args = ap.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo) or out.exists():
        raise RuntimeError('Evidence must use a new directory outside the source checkout')
    if args.workers < 1:
        raise RuntimeError('Positive CPU worker count required')
    evidence = load('v115_cpu_evidence', repo / 'packaging/v115/evidence.py')
    guard = load('v116_source_guard', Path(__file__).with_name('source_guard.py'))
    before, tree = guard.frozen_source(repo, args.revision)
    clean = True
    identity = load('baseline_identity', repo / 'packaging/h025/rebuild/source_identity.py')
    versions = load('final_versions', repo / 'tools/pe_version.py')
    guard.release_version(repo, versions)
    header = load('final_header', repo / 'packaging/v236/release_identity.py')
    header.require_release_header(repo / 'OptiScaler/resource.h', before,
                                  version='1.1.6', release_build='release-1.1.6')
    workflow = repo / '.github/workflows/birim-testleri.yml'
    raw = workflow.read_bytes()
    steps = [s for s in yaml.safe_load(raw)['jobs']['test']['steps'] if 'run' in s]
    expected = json.loads((Path(__file__).with_name('cpu_group_ids.json')).read_text())
    actual = [dict(index=index, name=step['name']) for index, step in enumerate(steps, 1)]
    if actual != expected or len(steps) != 53:
        raise RuntimeError('Exactly all 53 canonical committed CPU group identities are required')
    out.mkdir(parents=True)
    write(out / 'source-manifest.json', before)
    (out / 'workflow.yml').write_bytes(raw)
    env = os.environ.copy()
    support = Path('/workspace/lemmylevni-tools')
    pwsh = support / 'pwsh-7.4.6'
    env.update(PYTHONDONTWRITEBYTECODE='1', ASAN_OPTIONS='detect_leaks=0', LSAN_OPTIONS='detect_leaks=0',
               POWERSHELL_TELEMETRY_OPTOUT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1',
               VSCMD_SKIP_SENDTELEMETRY='1', POWERSHELL_UPDATECHECK='Off', DOTNET_EnableDiagnostics='0',
               LEMMYLEVNI_DXC=str(support / 'windows-cross/dxc/bin/dxc'),
               LEMMYLEVNI_VULKAN_ICD=str(support / 'software-vulkan/lavapipe.json'),
               LEMMYLEVNI_TEST_VK_ICD=str(support / 'software-vulkan/lavapipe.json'),
               PWSH=str(pwsh / 'pwsh'), PATH=str(pwsh) + os.pathsep + env.get('PATH', ''))
    # Nonempty missing DXC/ICD paths suppress the workflow's dependency-download
    # fallback and expose the real unavailable dependency as an ordinary failure.
    env.pop('GITHUB_ACTIONS', None)
    environment = {k: env[k] for k in ['PYTHONDONTWRITEBYTECODE', 'ASAN_OPTIONS', 'LSAN_OPTIONS',
                                      'LEMMYLEVNI_DXC', 'LEMMYLEVNI_VULKAN_ICD',
                                      'LEMMYLEVNI_TEST_VK_ICD', 'PWSH']}
    write(out / 'environment.json', dict(recorded_utc=utc(), execution_environment=environment,
          dependencies={k: {'path': env[k], 'exists': Path(env[k]).exists()}
                        for k in ['LEMMYLEVNI_DXC', 'LEMMYLEVNI_VULKAN_ICD', 'PWSH']},
          dependency_installation=False, software_vulkan_available=True,
          note='Pinned LLVM/DXC/SDK/PowerShell/Vulkan environment restored and verified before this full run.'))
    for index, step in enumerate(steps, 1):
        (out / f'{index:02d}.sh').write_text(step['run'], encoding='utf-8')
    write(out / 'workflow-groups.json', [dict(index=i, name=s['name'], script=f'{i:02d}.sh',
          script_sha256=sha(out / f'{i:02d}.sh')) for i, s in enumerate(steps, 1)])
    exclusive = {36, 41}
    started, timestamp = time.monotonic(), utc()
    processes = {}

    def run_group(index):
        step = steps[index - 1]
        group = out / 'runner-temp' / f'group-{index:02d}'
        run_temp, temp = group / 'runner', group / 'tmp'
        run_temp.mkdir(parents=True)
        temp.mkdir()
        local_env = dict(env, RUNNER_TEMP=str(run_temp), TMPDIR=str(temp), TMP=str(temp), TEMP=str(temp))
        script, log = out / f'{index:02d}.sh', out / f'{index:02d}.log'
        begin, stamp = time.monotonic(), utc()
        print(json.dumps(dict(event='start', index=index, name=step['name']), ensure_ascii=False), flush=True)
        with log.open('wb') as stream:
            proc = subprocess.Popen(['bash', str(script)], cwd=repo, env=local_env, stdout=stream,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            processes[index] = proc
            try:
                code = proc.wait(timeout=1800)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                code = 124
                stream.write(b'\nWorkflow group exceeded the 1800-second bound.\n')
            finally:
                processes.pop(index, None)
        row = dict(index=index, name=step['name'], exit=code, seconds=round(time.monotonic() - begin, 3),
                   started_utc=stamp, finished_utc=utc(), script=script.name, script_sha256=sha(script),
                   log=log.name, log_sha256=sha(log), exclusive=index in exclusive,
                   command=['bash', str(script)], cwd=str(repo), temporary_environment={
                       k: local_env[k] for k in ['RUNNER_TEMP', 'TMPDIR', 'TMP', 'TEMP']})
        write(out / f'{index:02d}.receipt.json', row)
        row['retained_evidence'] = cleanup_group(group, out / 'runner-temp')
        write(out / f'{index:02d}.receipt.json', row)
        print(json.dumps(dict(event='complete', index=index, exit=code, seconds=row['seconds']), ensure_ascii=False), flush=True)
        return row

    rows = {}
    priority = [46, 44, 5, 24, 9, 8]
    schedule = priority + [i for i in range(1, 54) if i not in priority]
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run_group, i): i for i in schedule if i not in exclusive}
            for future in as_completed(futures):
                rows[futures[future]] = future.result()
        for i in sorted(exclusive):
            rows[i] = run_group(i)
    except BaseException:
        for proc in list(processes.values()):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        raise
    after = identity.source_snapshot(repo)
    clean_after = not subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain=v1', '--untracked-files=all'])
    ordered = [rows[i] for i in range(1, 54)]
    for i, step in enumerate(steps, 1):
        if (out / f'{i:02d}.sh').read_bytes() != step['run'].encode('utf-8'):
            raise RuntimeError(f'Workflow command content changed: {i}')
    write(out / 'source-manifest-after.json', after)
    report = dict(schema=1, source_revision=before['revision'], source_commit=before['revision'], source_tree=tree,
                  execution_root=str(out), source_root=str(repo),
                  source_manifest_sha256=identity.snapshot_digest(before),
                  source_manifest_sha256_after=identity.snapshot_digest(after),
                  source_unchanged=before == after and clean_after, source_clean_before=clean,
                  source_clean_after=clean_after, workflow_sha256=sha(workflow), workflow_path='workflow.yml', steps=ordered,
                  passed=before == after and clean_after and all(r['exit'] == 0 for r in ordered),
                  passed_groups=sum(r['exit'] == 0 for r in ordered), failed_groups=sum(r['exit'] != 0 for r in ordered),
                  skipped_groups=0, seconds=round(time.monotonic() - started, 3),
                  started_utc=timestamp, finished_utc=utc(), execution_environment=environment,
                  orchestration=dict(kind='final-pinned-workflow-runner', path=str(Path(__file__).resolve()),
                                     sha256=sha(__file__), workers=args.workers, exclusive_groups=sorted(exclusive)),
                  fixture=False, windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  scope='All 53 committed workflow groups executed locally on the final 1.1.6 source using the rebuilt pinned support environment.')
    write(out / 'results.json', report)
    print(json.dumps({k: report[k] for k in ['passed', 'passed_groups', 'failed_groups', 'source_unchanged', 'seconds']}), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
