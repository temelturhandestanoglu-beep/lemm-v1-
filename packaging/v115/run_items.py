#!/usr/bin/env python3
"""Final E tests: exact committed inputs, real processes, explicit result contracts."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import importlib.util
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('v115_item_evidence', HERE / 'evidence.py')
EV = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(EV)
require, sha, read, write = EV.require, EV.sha, EV.read, EV.write


def utc():
    return datetime.now(timezone.utc).isoformat()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def test_specs(items):
    config = EV.integration_config()
    require([row.get('id') for row in items] == [row['id'] for row in config['accepted_items']],
            'Final test item inventory differs from accepted decisions')
    return config['final_tests']


def command_for(spec, repo, out, args=None, python_executable=None):
    run_dir = Path(out) / 'runs' / (spec['item'] + '-' + spec['name'])
    command = [python_executable or sys.executable, '-B', str(Path(repo) / spec['script'])]
    command += [arg.format_map({'repo': str(repo), 'out': str(run_dir)}) for arg in spec['arguments']]
    require('--repo' in command and '--out' in command
            and command[command.index('--repo') + 1] == str(repo)
            and command[command.index('--out') + 1] == str(run_dir),
            'Final test must use the exact repo and its fresh owned output')
    return command


def _value(document, path):
    for key in path.split('.'):
        require(isinstance(document, dict) and key in document, 'Missing actual result field: ' + path)
        document = document[key]
    return document


def _expected(value, context):
    if isinstance(value, str) and value in ('{revision}', '{tree}'):
        require(value[1:-1] in context, 'Missing source identity in result contract')
        return context[value[1:-1]]
    return value


def validate_result_contract(result, contract, context):
    """Check independent scalar expectations plus every exact executed case ID."""
    require(isinstance(contract, dict) and contract.get('equals')
            and (contract.get('collections') or contract.get('unittest_log')),
            'Explicit final result contract required')
    for path, expected in contract['equals'].items():
        actual, expected = _value(result, path), _expected(expected, context)
        require(type(actual) is type(expected) and actual == expected, 'Actual result differs: ' + path)
    counts = {}
    for group in contract.get('collections', []):
        path = group['path']; rows = _value(result, path)
        require(type(group.get('count')) is int and group['count'] > 0
                and isinstance(rows, list) and len(rows) == group['count'], 'Executed case count differs: ' + path)
        identity, ids = group.get('identity'), group.get('ids')
        require(isinstance(identity, str) and isinstance(ids, list)
                and len(ids) == group['count'] and len(set(ids)) == len(ids)
                and [row.get(identity) for row in rows] == ids, 'Executed case identities/order differ: ' + path)
        require(isinstance(group.get('equals'), dict) and group['equals'], 'Per-case success checks required')
        for row in rows:
            for key, expected in group['equals'].items():
                actual, expected = _value(row, key), _expected(expected, context)
                require(type(actual) is type(expected) and actual == expected,
                        'Executed case failed: ' + path + '.' + str(row[identity]) + '.' + key)
        counts[path] = len(rows)
    return counts


def artifact_paths(run_dir):
    return sorted(p for p in Path(run_dir).rglob('*') if p.is_file() and not p.is_symlink()
                  and p.suffix.lower() in ('.json', '.log', '.txt', '.trace', '.out', '.bin'))


def _verify_referenced_logs(value, run_dir, original_run_dir):
    if isinstance(value, dict):
        if isinstance(value.get('log'), str):
            digest = value.get('log_sha256', value.get('sha256'))
            require(isinstance(digest, str), 'Executed command log has no digest')
            EV.relocated_file(run_dir, original_run_dir, value['log'], digest)
        for child in value.values(): _verify_referenced_logs(child, run_dir, original_run_dir)
    elif isinstance(value, list):
        for child in value: _verify_referenced_logs(child, run_dir, original_run_dir)


def validate_unittest_log(result, spec, run_dir):
    """Bind summary-only version results to the actual complete unittest output."""
    names = spec.get('cases')
    require(isinstance(names, list) and names and len(set(names)) == len(names)
            and all(isinstance(name, str) and name.startswith('test_') for name in names),
            'Exact unittest case inventory required')
    path = Path(run_dir) / EV.safe_relative(spec.get('path', ''))
    require(path.is_file() and not path.is_symlink(), 'Actual unittest log is missing')
    text = path.read_text()
    actual = re.findall(r'^(test_[A-Za-z0-9_]+) \([^\n]+\) \.\.\. ok$', text, re.M)
    require(actual == names and result.get('tests') == len(names)
            and all(type(result.get(key)) is int and result[key] == 0 for key in ('failures', 'errors', 'skipped'))
            and re.search(r'^Ran ' + str(len(names)) + r' tests in .+$', text, re.M)
            and re.search(r'^OK$', text, re.M)
            and not re.search(r'\b(?:FAILED|skipped|expected failure)\b', text),
            'Actual complete unittest log differs')
    return len(names)


def validate_test_result(spec, run_dir, log, snapshot=None, original_run_dir=None, tree=None):
    run_dir = Path(run_dir); result_path = run_dir / EV.safe_relative(spec['result_filename'])
    require(result_path.is_file() and not result_path.is_symlink(), 'Actual final result is missing')
    result = read(result_path)
    context = {'revision': snapshot['revision'], 'tree': tree} if snapshot is not None else {}
    counts = validate_result_contract(result, spec['contract'], context)
    if spec['contract'].get('unittest_log'):
        counts['unittest_log'] = validate_unittest_log(result, spec['contract']['unittest_log'], run_dir)
    _verify_referenced_logs(result, run_dir, original_run_dir or run_dir)
    return {'result_sha256': sha(result_path), 'collection_counts': counts, 'actual_result_contract_verified': True}


def terminal_items(terminal, repo, revision):
    config = EV.integration_config(); items = terminal.get('items', [])
    require(terminal.get('schema') == 1 and not terminal.get('template_only'), 'Completed terminal input required')
    require([row.get('id') for row in items] == [row['id'] for row in config['accepted_items']],
            'Terminal decisions differ from accepted items')
    decisions = {row['id']: row for row in config['accepted_items']}
    for item in items:
        name = EV.validate_decision(item)
        require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor',
                item['decision_commit'], revision], capture_output=True).returncode == 0, 'Decision is not a final ancestor')
        paths = []
        for ref in item.get('evidence', []):
            source = Path(ref['source'])
            require(source.is_absolute() and source.is_file() and not source.is_symlink()
                    and source.resolve().is_relative_to(repo) and sha(source) == ref['sha256'], 'Historical input changed')
            relative = source.resolve().relative_to(repo).as_posix()
            require(relative.startswith(decisions[name]['history_root'].rstrip('/') + '/')
                    and EV.committed_hash(repo, item['decision_commit'], relative) == ref['sha256'],
                    'Historical evidence differs from its actual decision commit')
            paths.append(relative)
        EV.require_history_inventory(item, paths)
    return items


def materialize(items, repo, out):
    copied = []
    for item in items:
        target = out / 'history' / item['id']; target.mkdir(parents=True)
        row = {key: item[key] for key in ('id', 'status', 'acceptance_scope', 'limitations', 'why',
                                        'summary_tr', 'acceptance_attempts', 'decision_commit')}
        row['evidence'] = []
        for index, ref in enumerate(item['evidence'], 1):
            source = Path(ref['source']); destination = target / (f'{index:03d}-' + source.name)
            shutil.copyfile(source, destination)
            require(sha(destination) == ref['sha256'], 'Historical evidence changed while copying')
            row['evidence'].append(dict(path=destination.relative_to(out).as_posix(), sha256=ref['sha256'],
                source_path=source.resolve().relative_to(repo).as_posix(), source_revision=item['decision_commit']))
        copied.append(row)
    return copied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--terminal', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(); repo, out = args.repo.resolve(), args.out.resolve()
    EV.integration_config()
    terminal = read(args.terminal); specs = test_specs(terminal.get('items', []))
    if not args.execute:
        print(json.dumps({'plan_only': True, 'product_builds': 0, 'final_tests_executed': False,
                          'commands': [command_for(spec, repo, out) for spec in specs]}, indent=2)); return 0
    require(not out.exists() and not out.is_relative_to(repo) and not repo.is_relative_to(out),
            'Final evidence needs a new directory outside source')
    before, tree = EV.frozen_source(repo, args.revision)
    EV.release_version(repo, EV.load('v115_final_versions', repo / 'tools/pe_version.py'))
    require(before['files'].get('packaging/v115/integration.json') == sha(HERE / 'integration.json'),
            'Integration config is not committed in this exact source')
    items = terminal_items(terminal, repo, args.revision)
    require(all(spec['script'] in before['files'] for spec in specs), 'Final test entrypoint is not committed')
    out.mkdir(parents=True); write(out / 'source-manifest.json', before)
    shutil.copyfile(args.terminal, out / 'terminal-input.json')
    historical = materialize(items, repo, out); rows, receipts = [], {}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', ASAN_OPTIONS='detect_leaks=0', LSAN_OPTIONS='detect_leaks=0')
    start, stamp = time.monotonic(), utc()
    for spec in specs:
        label = spec['item'] + '-' + spec['name']; log = out / (label + '.log')
        command = command_for(spec, repo, out)
        require(git(repo, 'rev-parse', 'HEAD').decode().strip() == args.revision
                and not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'), 'Source changed before test')
        began, started = time.monotonic(), utc()
        with log.open('wb') as stream:
            proc = subprocess.Popen(command, cwd=repo, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            try: code = proc.wait(timeout=900)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL); proc.wait(); code = 124
        row = dict(item=spec['item'], name=spec['name'], command=command, cwd=str(repo), source_revision=args.revision,
                   source_tree=tree, started_utc=started, finished_utc=utc(), exit_code=code, log=log.name,
                   log_sha256=sha(log), seconds=round(time.monotonic()-began, 3), script_sha256=before['files'][spec['script']])
        run_dir = out / 'runs' / label
        try:
            require(type(code) is int and code == 0, 'Actual final test process failed')
            row['result_validation'] = validate_test_result(spec, run_dir, log, before, tree=tree); row['passed'] = True
        except (RuntimeError, ValueError, KeyError, TypeError, OSError) as error:
            row.update(passed=False, validation_error=str(error))
        row['artifacts'] = [dict(path=p.relative_to(out).as_posix(), sha256=sha(p)) for p in artifact_paths(run_dir)]
        receipt = out / (label + '.receipt.json'); write(receipt, row); receipts[label] = sha(receipt); rows.append(row)
        print(json.dumps({'item': spec['item'], 'passed': row['passed'], 'exit_code': code}), flush=True)
    after, after_tree = EV.frozen_source(repo, args.revision); write(out / 'source-manifest-after.json', after)
    unchanged = before == after and tree == after_tree
    report = dict(schema=1, passed=unchanged and all(row['passed'] for row in rows), fixture=False,
                  source_revision=args.revision, source_tree=tree, source_unchanged=unchanged,
                  source_clean_before=True, source_clean_after=True, source_root=str(repo), execution_root=str(out),
                  python_executable=sys.executable, source_manifest_sha256=EV.snapshot_digest(before),
                  source_manifest_sha256_after=EV.snapshot_digest(after), integration_sha256=sha(HERE / 'integration.json'),
                  items=historical, commands=rows, receipt_sha256=receipts, failed_commands=sum(not r['passed'] for r in rows),
                  started_utc=stamp, finished_utc=utc(), seconds=round(time.monotonic()-start, 3),
                  windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  input_evidence={name: dict(path=name, sha256=sha(out / name)) for name in
                                  ('source-manifest.json', 'source-manifest-after.json', 'terminal-input.json')})
    write(out / 'results.json', report)
    print(json.dumps({'passed': report['passed'], 'failed_commands': report['failed_commands']}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
