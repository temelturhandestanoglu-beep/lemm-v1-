#!/usr/bin/env python3
"""Run one unmodified build with a task-local stop file and durable provenance."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def write_record(path, record):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    temporary.replace(path)


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--revision', required=True)
parser.add_argument('--target', required=True)
parser.add_argument('--record', type=Path, required=True)
parser.add_argument('--log', type=Path, required=True)
parser.add_argument('--stop-file', type=Path, required=True)
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command
if command and command[0] == '--':
    command = command[1:]
if not command:
    parser.error('A build command is required after --')
repo = args.repo.resolve()
revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
status = subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain'], text=True)
if revision != args.revision or status:
    raise SystemExit('Build refused: source revision differs or working tree is not clean')
if args.stop_file.exists():
    raise SystemExit('Build refused: stop file already exists')
for output in [args.record, args.log]:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise SystemExit('Build refused: evidence output already exists: ' + str(output))
env = os.environ.copy()
env['PYTHONDONTWRITEBYTECODE'] = '1'
record = {
    'target': args.target,
    'source_revision': revision,
    'source_tree': subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD^{tree}'], text=True).strip(),
    'command': command,
    'cwd': str(repo),
    'log': str(args.log.resolve()),
    'stop_file': str(args.stop_file.resolve()),
    'start_utc': utc_now(),
    'python_dont_write_bytecode': True,
    'controller_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'status': 'starting',
}
write_record(args.record, record)
start = time.monotonic()
cancelled = False
stop_signal = None


def request_stop(signum, _frame):
    global stop_signal
    stop_signal = signum


signal.signal(signal.SIGINT, request_stop)
signal.signal(signal.SIGTERM, request_stop)
with args.log.open('wb') as log:
    process = subprocess.Popen(command, cwd=repo, env=env, stdout=log,
                               stderr=subprocess.STDOUT, start_new_session=True)
    record.update(status='running', process_group_id=process.pid)
    write_record(args.record, record)
    print('START', args.target, revision, flush=True)
    while process.poll() is None:
        if args.stop_file.exists() or stop_signal is not None:
            cancelled = True
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            break
        time.sleep(1)
    exit_code = process.wait()
record.update(status='cancelled' if cancelled else ('passed' if exit_code == 0 else 'failed'),
              exit_code=exit_code, elapsed_seconds=round(time.monotonic() - start, 3),
              end_utc=utc_now(), cancellation_requested=cancelled,
              stop_signal=stop_signal)
write_record(args.record, record)
print('FINISH', args.target, record['status'], exit_code, flush=True)
if exit_code and not cancelled:
    print(args.log.read_text(errors='replace')[-18000:])
sys.exit(130 if cancelled else exit_code)
