#!/usr/bin/env python3
"""Run retained 1.1.3 item tests on one final clean source and bind terminal evidence.

Default is a plan only. This runner does not perform another B-item acceptance
attempt, revive a rolled-back change, build native product roles, or infer game
results. Historical acceptance and final-source regression results remain separate.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ITEMS = ['B' + str(i) for i in range(1, 8)]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def utc():
    return datetime.now(timezone.utc).isoformat()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def verified_input(ref):
    source = Path(ref.get('source', ''))
    require(source.is_absolute() and source.is_file() and not source.is_symlink(),
            'Terminal evidence must name an existing absolute regular file')
    require(re.fullmatch('[0-9a-f]{64}', str(ref.get('sha256', ''))) is not None
            and sha(source) == ref['sha256'], 'Terminal evidence hash differs: ' + str(source))
    return source


def terminal_items(terminal, repo, revision):
    require(terminal.get('schema') == 1 and not terminal.get('template_only'),
            'A completed terminal input is required; the seed is not evidence')
    items = terminal.get('items', [])
    require([x.get('id') for x in items] == ITEMS, 'Exactly ordered B1..B7 terminal decisions required')
    for item in items:
        name = item['id']
        require(item.get('status') in ('applied', 'rolled_back'), 'Pending terminal decision: ' + name)
        require(item.get('acceptance_scope') in ('full', 'partial'), 'Missing acceptance scope: ' + name)
        limits = item.get('limitations')
        require(isinstance(limits, list) and all(isinstance(s, str) and s.strip() for s in limits)
                and bool(limits) == (item['acceptance_scope'] == 'partial'), 'Invalid limitations: ' + name)
        require(item['status'] != 'rolled_back' or item['acceptance_scope'] == 'partial',
                'A rollback cannot claim full acceptance: ' + name)
        require(all(isinstance(item.get(k), str) and item[k].strip() for k in ('summary_tr', 'why')),
                'Missing terminal rationale: ' + name)
        require(type(item.get('acceptance_attempts')) is int and 1 <= item['acceptance_attempts'] <= 2,
                'At most two historical acceptance attempts: ' + name)
        commit = item.get('decision_commit', '')
        require(re.fullmatch('[0-9a-f]{40}', commit) is not None, 'Missing decision commit: ' + name)
        require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', commit, revision],
                               capture_output=True).returncode == 0, 'Decision is not a final-source ancestor: ' + name)
        require(isinstance(item.get('evidence'), list) and item['evidence'], 'Missing evidence: ' + name)
        for ref in item['evidence']:
            verified_input(ref)
        if item['status'] == 'rolled_back':
            verified_input(item.get('rollback_source', {}))
    return items


def test_specs(items):
    # The list names real committed test entrypoints. No arbitrary success-only
    # command from the terminal JSON can stand in for an applied item's tests.
    specs = {
        'B1': [('pipelined', 'tests/test_f5_pipelined_guides.py', False, [], 17, 'cases')],
        'B2': [('late-answer', 'tests/test_dx9_late_113.py', True, [], 18, 'cases')],
        'B3': [('copy-completion', 'tests/test_dx9_copy_113.py', True, [], 23, 'cases')],
        'B5': [('pacing-option', 'tests/test_xefg_pacing_option113.py', True, [], 3, 'cases'),
               ('inventory', 'tests/test_pacing_inventory113.py', True, [], 9, 'cases')],
        'B7': [('mit-dependencies', 'tests/test_mochi_ffx_license113.py', True, [], 2, 'cases'),
               ('carrier-isolation', 'tests/test_daniel_carrier_isolation.py', True, [], 24, 'cases'),
               ('standalone-carrier', 'tests/test_daniel_carrier_isolation.py', True, ['--standalone'], 1, 'cases'),
               ('official-provenance', 'tests/test_mochi110_source.py', False, [], 3, 'unittest')],
    }
    selected = []
    for item in items:
        if item.get('status') != 'applied':
            continue
        name = item['id']
        if name == 'B6':
            count = item.get('final_case_count')
            require(type(count) is int and count > 0, 'B6 final test case count must be supplied after freeze')
            rows = [('child-ring', 'tests/test_gl_child_ring113.py', True, [], count, 'cases')]
        else:
            require(name in specs, 'No retained-test contract exists for ' + name)
            rows = specs[name]
        selected.extend(dict(item=name, name=label, script=script, repo_argument=repo_arg,
                             extra=extra, expected_cases=count, format=format_)
                        for label, script, repo_arg, extra, count, format_ in rows)
    return selected


def command_for(spec, repo, out):
    command = [sys.executable, '-B', str(repo / spec['script'])]
    if spec['repo_argument']:
        command += ['--repo', str(repo)]
    if spec['format'] != 'unittest':
        command += ['--out', str(out / 'runs' / (spec['item'] + '-' + spec['name']))]
    return command + spec['extra']


def tree_entries(repo, revision):
    raw = git(repo, 'ls-tree', '-rz', '--full-tree', revision)
    records = {}
    for record in raw.split(b'\0'):
        if not record:
            continue
        prefix, path = record.split(b'\t', 1)
        mode, kind, blob = prefix.decode('ascii').split()
        records[path.decode('utf-8')] = dict(mode=mode, kind=kind, object=blob)
    return records, raw


def verify_rollback(repo, item, destination, historical):
    # Compare the decision point, not the later final tree. B5 can legitimately
    # edit Config after B4 was exactly restored to its B3 parent.
    original = read(historical)
    baseline = original.get('base_revision', original.get('base_commit', ''))
    require(re.fullmatch('[0-9a-f]{40}', baseline or '') is not None,
            'Rollback evidence has no exact pre-item revision: ' + item['id'])
    require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', baseline,
                            item['decision_commit']], capture_output=True).returncode == 0,
            'Rollback baseline is not a decision ancestor')
    before, before_raw = tree_entries(repo, baseline)
    decision, decision_raw = tree_entries(repo, item['decision_commit'])
    differences = [name for name, entry in before.items() if decision.get(name) != entry]
    removed = original.get('new_tests_removed', [])
    require(isinstance(removed, list) and all(isinstance(p, str) and p for p in removed),
            'Invalid rollback removed-test inventory')
    still_present = [name for name in removed if name in decision]
    historical_count = original.get('base_tracked_file_count')
    if historical_count is not None:
        require(historical_count == len(before), 'Historical rollback tree count differs')
    proof = dict(item=item['id'], passed=not differences and not still_present,
                 revert_verified=not differences and not still_present,
                 verified_utc=utc(), decision_commit=item['decision_commit'], base_revision=baseline,
                 base_tree=git(repo, 'rev-parse', baseline + '^{tree}').decode().strip(),
                 decision_tree=git(repo, 'rev-parse', item['decision_commit'] + '^{tree}').decode().strip(),
                 base_tracked_file_count=len(before), mismatches=differences, removed_tests_present=still_present,
                 base_ls_tree_sha256=hashlib.sha256(before_raw).hexdigest(),
                 decision_ls_tree_sha256=hashlib.sha256(decision_raw).hexdigest(),
                 historical_report_sha256=sha(historical),
                 algorithm='Compare every pre-item Git tree entry (path, mode, object kind and blob) at the recorded rollback decision commit; verify rejected new tests absent. Later item changes are outside this historical comparison.')
    write(destination, proof)
    require(proof['passed'], 'Rollback tree was not exactly restored: ' + item['id'])
    return proof


def materialize(items, repo, out):
    results = []
    for item in items:
        target = out / 'history' / item['id']
        target.mkdir(parents=True)
        result = {key: item[key] for key in ('id', 'status', 'acceptance_scope', 'limitations', 'why',
                                            'summary_tr', 'acceptance_attempts', 'decision_commit')}
        result['evidence'] = []
        for index, ref in enumerate(item['evidence'], 1):
            source = verified_input(ref)
            destination = target / (f'{index:02d}-' + source.name)
            shutil.copyfile(source, destination)
            require(sha(destination) == ref['sha256'], 'Historical evidence copy differs')
            result['evidence'].append({'path': destination.relative_to(out).as_posix(), 'sha256': sha(destination)})
        if item['status'] == 'rolled_back':
            historical = verified_input(item['rollback_source'])
            original = target / 'original-rollback.json'
            shutil.copyfile(historical, original)
            result['evidence'].append({'path': original.relative_to(out).as_posix(), 'sha256': sha(original)})
            proof = target / 'verified-rollback.json'
            verify_rollback(repo, item, proof, historical)
            result['rollback'] = {'path': proof.relative_to(out).as_posix(), 'sha256': sha(proof)}
        results.append(result)
    return results


def validate_test_result(spec, run_dir, log):
    if spec['format'] == 'unittest':
        text = log.read_text(errors='replace')
        match = re.search(r'^Ran (\d+) tests? in .+$', text, re.M)
        require(match is not None and int(match.group(1)) == spec['expected_cases']
                and re.search(r'^OK$', text, re.M) is not None, 'Expected full provenance unittest result missing')
        return {'cases': int(match.group(1)), 'passed_cases': int(match.group(1))}
    result_path = run_dir / 'results.json'
    require(result_path.is_file() and not result_path.is_symlink(), 'No actual test result: ' + spec['name'])
    result = read(result_path)
    for key in ('passed', 'source_unchanged'):
        require(key not in result or result[key] is True, 'Test result failed: ' + key)
    for key in ('compile_exit_code', 'process_exit_code'):
        require(key not in result or result[key] == 0, 'Test result failed: ' + key)
    cases = result.get('cases')
    require(isinstance(cases, list) and len(cases) == spec['expected_cases'], 'Test case inventory differs')
    for row in cases:
        if 'exit_code' in row:
            require(type(row['exit_code']) is int and row['exit_code'] == 0, 'Test case failed')
        else:
            require(row.get('passed') is True, 'Test case success absent')
    return {'cases': len(cases), 'passed_cases': len(cases), 'result_sha256': sha(result_path)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--revision', required=True)
    ap.add_argument('--terminal', type=Path, required=True, help='Complete real terminal evidence, not the seed')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--execute', action='store_true', help='Run only after all B decisions and the clean D commit')
    args = ap.parse_args()
    repo, out, terminal_path = args.repo.resolve(), args.out.resolve(), args.terminal.resolve()
    terminal = read(terminal_path)
    if not args.execute:
        specs = test_specs(terminal.get('items', []))
        print(json.dumps(dict(plan_only=True, product_builds=0, final_tests_executed=False,
              terminal_complete=not terminal.get('template_only') and len(terminal.get('items', [])) == 7
                 and all(x.get('status') in ('applied', 'rolled_back') for x in terminal.get('items', [])),
              pending_items=[x.get('id') for x in terminal.get('items', []) if x.get('status') not in ('applied', 'rolled_back')],
              commands=[dict(item=s['item'], name=s['name'], command=command_for(s, repo, out),
                             expected_cases=s['expected_cases']) for s in specs]), ensure_ascii=False, indent=2))
        return 0
    require(not out.exists() and not out.is_relative_to(repo), 'Use a fresh evidence directory outside source')
    evidence = load('v113_final_item_gate', repo / 'packaging/v113/evidence.py')
    before, tree = evidence.frozen_source(repo, args.revision)
    versions = load('v113_final_item_versions', repo / 'tools/pe_version.py')
    evidence.release_version(repo, versions)
    items = terminal_items(terminal, repo, args.revision)
    specs = test_specs(items)
    require(specs, 'No actual retained-item tests selected')
    for spec in specs:
        require(spec['script'] in before['files'], 'Test entrypoint is not committed: ' + spec['script'])
    out.mkdir(parents=True)
    write(out / 'source-manifest.json', before)
    shutil.copyfile(terminal_path, out / 'terminal-input.json')
    require(sha(terminal_path) == sha(out / 'terminal-input.json'), 'Terminal input changed while copying')
    historical = materialize(items, repo, out)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', ASAN_OPTIONS='detect_leaks=0', LSAN_OPTIONS='detect_leaks=0')
    rows = []
    start, started_utc = time.monotonic(), utc()
    for spec in specs:
        label = spec['item'] + '-' + spec['name']
        log = out / (label + '.log')
        command = command_for(spec, repo, out)
        require(git(repo, 'rev-parse', 'HEAD').decode().strip() == args.revision
                and not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'),
                'Source changed before ' + label)
        began, stamp = time.monotonic(), utc()
        print(json.dumps(dict(event='start', item=spec['item'], name=spec['name']), ensure_ascii=False), flush=True)
        with log.open('wb') as stream:
            process = subprocess.Popen(command, cwd=repo, env=env, stdout=stream,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=900)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                code = 124
                stream.write(b'\nFinal item test exceeded 900 seconds.\n')
        row = dict(item=spec['item'], name=spec['name'], command=command, cwd=str(repo),
                   source_revision=args.revision, source_tree=tree, started_utc=stamp, finished_utc=utc(),
                   exit_code=code, log=log.name, log_sha256=sha(log), seconds=round(time.monotonic()-began, 3),
                   script_sha256=before['files'][spec['script']], expected_cases=spec['expected_cases'])
        try:
            require(code == 0, 'Actual final item test process failed')
            row.update(validate_test_result(spec, out / 'runs' / label, log))
            row['passed'] = True
        except (RuntimeError, ValueError, KeyError) as error:
            row['passed'] = False
            row['validation_error'] = str(error)
        receipt = out / (label + '.receipt.json')
        write(receipt, row)
        item_evidence = next(item['evidence'] for item in historical if item['id'] == spec['item'])
        item_evidence.append({'path': receipt.relative_to(out).as_posix(), 'sha256': sha(receipt)})
        actual_result = out / 'runs' / label / 'results.json'
        if actual_result.is_file() and not actual_result.is_symlink():
            item_evidence.append({'path': actual_result.relative_to(out).as_posix(), 'sha256': sha(actual_result)})
        rows.append(row)
        print(json.dumps(dict(event='complete', item=spec['item'], name=spec['name'],
                              exit_code=code, passed=row['passed'], seconds=row['seconds'])), flush=True)
    identity = load('v113_final_item_identity', repo / 'packaging/h025/rebuild/source_identity.py')
    after = identity.source_snapshot(repo)
    clean_after = not git(repo, 'status', '--porcelain=v1', '--untracked-files=all')
    unchanged = before == after and clean_after
    write(out / 'source-manifest-after.json', after)
    report = dict(schema=1, source_revision=args.revision, source_tree=tree,
                  source_unchanged=unchanged, source_clean_before=True, source_clean_after=clean_after,
                  source_manifest_sha256=evidence.snapshot_digest(before),
                  source_manifest_sha256_after=evidence.snapshot_digest(after),
                  items=historical, final_commands=rows,
                  passed=unchanged and all(row['passed'] for row in rows),
                  command_count=len(rows), passed_commands=sum(row['passed'] for row in rows),
                  failed_commands=sum(not row['passed'] for row in rows),
                  validated_passed_cases=sum(row.get('passed_cases', 0) for row in rows),
                  started_utc=started_utc, finished_utc=utc(), seconds=round(time.monotonic()-start, 3),
                  fixture=False, windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  source_acceptance_is_complete=all(x['acceptance_scope'] == 'full' for x in historical),
                  scope='Final-source regression commands for retained B items. Historical partial acceptance and rolled-back B4 remain explicit; passing this report does not imply all original B1–B7 acceptance criteria were fulfilled.',
                  orchestration=dict(path=str(Path(__file__).resolve()), sha256=sha(__file__),
                                     terminal_sha256=sha(out / 'terminal-input.json')))
    destination = out / 'results.json'
    write(destination, report)
    if report['passed']:
        _, _, aggregate = evidence.validate_items(destination, before, tree, repo)
        report['aggregate'] = aggregate
        write(destination, report)
        evidence.validate_items(destination, before, tree, repo)
    print(json.dumps({k: report[k] for k in ('passed', 'command_count', 'passed_commands', 'failed_commands',
                                           'validated_passed_cases', 'source_unchanged', 'seconds')}, ensure_ascii=False), flush=True)
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
