#!/usr/bin/env python3
"""Run every committed CPU workflow group, with isolated evidence and Vulkan groups."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import os
import signal
import subprocess
import threading
import time

import yaml

from release_context import (
    Config, Context, REQUIRED_ENV, WORKFLOW, emit, release_parser, require, sha, utc, write_new,
)

TIMEOUT = 1800


def run(context):
    before = context.snapshot()
    _, base_env = context.cfg.tools_and_env()
    workflow = context.repo / WORKFLOW
    steps = [step for step in yaml.safe_load(workflow.read_bytes())['jobs']['test']['steps'] if 'run' in step]
    require(len(steps) >= context.cfg.values['minimum_workflow_steps'], 'Inherited CPU workflow groups omitted')
    workers = context.cfg.values['cpu_workers']
    by_index = {index: step for index, step in enumerate(steps, 1)}
    exclusive = {int(index): name for index, name in context.cfg.values['exclusive_cpu_steps'].items()}
    require(all(by_index.get(index, {}).get('name') == name for index, name in exclusive.items()),
            'Exclusive software Vulkan groups shifted')
    out = context.build / 'cpu'
    out.mkdir()
    temp = out / 'runner-temp'
    temp.mkdir()
    for index, step in by_index.items():
        (out / f'{index:02d}.sh').write_bytes(step['run'].encode('utf-8'))
    lock = threading.Lock()
    stopping = threading.Event()
    processes = {}
    completed = []
    active = 0
    maximum_active = 0
    started_at = utc()
    started = time.monotonic()
    emit(dict(event='cpu_start', **context.binding(), groups=len(steps), workers=workers,
              exclusive_groups=sorted(exclusive)))

    def run_group(index):
        nonlocal active, maximum_active
        script = out / f'{index:02d}.sh'
        log = out / f'{index:02d}.log'
        group = temp / f'group-{index:02d}'
        evidence, temporary = group / 'runner', group / 'tmp'
        evidence.mkdir(parents=True)
        temporary.mkdir()
        temp_env = dict(RUNNER_TEMP=str(evidence), TMPDIR=str(temporary), TMP=str(temporary), TEMP=str(temporary))
        env = {**base_env, **temp_env}
        begin, stamp = time.monotonic(), utc()
        command = ['bash', str(script)]
        emit(dict(event='cpu_group_start', index=index, name=by_index[index]['name'], started_utc=stamp))
        with log.open('xb') as stream:
            with lock:
                require(not stopping.is_set(), 'Runner interrupted before starting CPU group')
                require(index not in exclusive or not active, 'Exclusive Vulkan group overlaps another')
                process = subprocess.Popen(command, cwd=context.repo, env=env, stdout=stream,
                                           stderr=subprocess.STDOUT, start_new_session=True)
                active += 1
                maximum_active = max(active, maximum_active)
                processes[index] = process
            try:
                code = process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                stream.write(b'\nCPU group exceeded the 1800-second limit.\n')
                code = 124
            finally:
                with lock:
                    processes.pop(index)
                    active -= 1
        row = dict(index=index, name=by_index[index]['name'], exit=code, seconds=round(time.monotonic() - begin, 3),
                   script=script.name, script_sha256=sha(script), log=log.name, log_sha256=sha(log),
                   worker=threading.current_thread().name, process_id=process.pid, started_utc=stamp,
                   finished_utc=utc(), command=command, cwd=str(context.repo),
                   temporary_environment=temp_env, exclusive=index in exclusive)
        write_new(out / f'{index:02d}.receipt.json', row)
        with lock:
            completed.append(index)
        emit(dict(event='cpu_group_complete', **row))
        return row

    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix='cpu')
    rows = {}
    try:
        # Independent groups retain their original scripts and report order.
        # Start the longest observed groups first to avoid a late single-worker tail.
        priority = [46, 44, 5, 24, 9, 8]
        scheduled = priority + [index for index in by_index if index not in priority]
        require(len(scheduled) == len(by_index) and set(scheduled) == set(by_index),
                'CPU scheduling must cover every committed group exactly once')
        futures = {pool.submit(run_group, index): index for index in scheduled if index not in exclusive}
        for future in as_completed(futures):
            rows[futures[future]] = future.result()
        for index in sorted(exclusive):
            rows[index] = run_group(index)
    except BaseException:
        stopping.set()
        with lock:
            for process in processes.values():
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)

    after = context.snapshot()
    ordered = [rows[index] for index in by_index]
    for index, row in enumerate(ordered, 1):
        script, log = out / row['script'], out / row['log']
        require(script.read_bytes() == by_index[index]['run'].encode('utf-8') and
                row['script_sha256'] == sha(script) and row['log_sha256'] == sha(log),
                'Completed CPU evidence changed in group ' + str(index))
    binding = context.binding()
    report = dict(schema=1, **binding, version=context.cfg.version, source_commit=before['revision'],
                  source_unchanged=before == after,
                  source_manifest_sha256_after=context.builder.identity.snapshot_digest(after),
                  workflow_sha256=sha(workflow), steps=ordered,
                  sanitizer_environment={key: base_env.get(key) for key in ('ASAN_OPTIONS', 'LSAN_OPTIONS', 'UBSAN_OPTIONS')},
                  execution_environment={key: base_env[key] for key in REQUIRED_ENV},
                  seconds=round(time.monotonic() - started, 3),
                  passed=before == after and all(row['exit'] == 0 for row in ordered),
                  fixture=False, windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  scope='Fresh complete committed CPU workflow. Software Vulkan groups executed exclusively.',
                  orchestration=dict(kind='external-cpu-workflow-runner', path=str(Path(__file__).resolve()),
                                     sha256=sha(Path(__file__).resolve()), workers_requested=workers,
                                     maximum_concurrent_groups=maximum_active, exclusive_groups=sorted(exclusive),
                                     report_order=list(by_index), submission_order=scheduled,
                                     completion_order=completed, started_utc=started_at,
                                     finished_utc=utc(), group_timeout_seconds=TIMEOUT,
                                     prerequisites={key: dict(path=base_env[key], sha256=sha(base_env[key]))
                                                    for key in ('LEMMYLEVNI_DXC', 'LEMMYLEVNI_VULKAN_ICD')}))
    write_new(out / 'source-manifest.json', before)
    write_new(out / 'source-manifest-after.json', after)
    write_new(out / 'results.json', report)
    emit(dict(event='cpu_complete', passed=report['passed'], steps=len(ordered), **binding))
    return 0 if report['passed'] else 1


def main():
    args = release_parser(__doc__).parse_args()
    return run(Context(Config(args.config), args.revision))


if __name__ == '__main__':
    raise SystemExit(main())
