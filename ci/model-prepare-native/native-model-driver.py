#!/usr/bin/env python3
"""Run unchanged package model functions under real Windows PowerShell 5.1."""
from __future__ import annotations

import argparse
import ast
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REVISION = 'fa558cc1ae7ff4007118d5fe14b51a8e75c8d355'
TREE = '97f89f9af144b39587e6c40faa4f181b43fac191'
SPEC_SHA = '35d0225430cdd8b676410463d8183631b9fcc617a2138ffa81f8feb3b6b95696'
ORIGINAL_PINS = {
    'test_model_selection.py': '10068d42975406398fbf0cf617a77a90040d363d96bcf3a8652345e999fd707c',
    'test_model_aliases.py': '76ab0f043c75d6d30bafe817a89118107934521b309839a8623d69137d6a99bd',
    'model-selection.Tests.ps1': 'a6f0f30bde9258835be6507dc9804d082c991153ff6d961ebf7de51a97279776',
}
MODEL_PINS = {
    'small': '7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33',
    'classic': '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'int4': '22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c',
}
TOOL_PINS = {
    'extractor': 'a710f1e405ccb9de8331cb4ec0e8f037dff316d707b5102fc1667dd02c4cba79',
    'converter': '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580',
}
TOOL_NAMES = {'extractor': 'dlssnr_extract_model.exe', 'converter': 'dlssnr-int4-weights.exe'}
CLASSIC_BYTES = b'recovered classic fixture'
INT4_BYTES = b'converted int4 fixture'
BAD_BYTES = b'wrong extracted model fixture'
PARTIAL_BYTES = b'partial int4 fixture'
STDERR_SENTINEL = 'LM_NATIVE_FIXTURE_STDERR'
OWNED_NAME = "owned-fixtures-Şü [Owned] O'Neil"


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def child_environment(inherited, *, remove_module_path=True):
    """Retain the original child isolation, then remove only PS7 module-path inheritance."""
    env = dict(inherited)
    for key in list(env):
        if key.upper() == 'LOCALAPPDATA' or (remove_module_path and key.upper() == 'PSMODULEPATH'):
            del env[key]
    env.update(POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')
    return env


def module_path_environment(env):
    # Record only these diagnostic variables, never dump the complete runner environment.
    return {k: v for k, v in env.items() if k.upper() in ('PSMODULEPATH', 'WINPSMODULEPATH')}


def capability_preflight(root, out, powershell):
    """Measure the inherited/sanitized A/B with the same Python -> PS5 launch boundary."""
    known = out / 'capability-known.log'
    known.write_bytes(b'abc')
    known_sha = hashlib.sha256(b'abc').hexdigest()
    inherited = child_environment(os.environ, remove_module_path=False)
    sanitized = child_environment(os.environ)
    removed = [k for k in inherited if k not in sanitized]
    check(all(k.upper() == 'PSMODULEPATH' for k in removed) and
          {k: v for k, v in inherited.items() if k.upper() != 'PSMODULEPATH'} == sanitized,
          'Capability A/B differs beyond PSModulePath removal')
    report = {'schema': 1, 'passed': False, 'known_file': str(known), 'known_file_bytes': 3,
              'known_file_sha256': known_sha, 'parent_module_path_environment': module_path_environment(os.environ),
              'removed_keys': removed, 'r1_module_path_value_was_recorded': False,
              'difference_is_only_psmodulepath_removal': True, 'probes': []}
    for label, env in [('inherited', inherited), ('sanitized', sanitized)]:
        result = out / ('capability-' + label + '.json')
        command = [str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-STA',
                   '-File', str(root / 'child-capability.ps1'), '-KnownFile', str(known),
                   '-ExpectedSha256', known_sha, '-Result', str(result), '-ProbeLabel', label]
        timed_out = False
        try:
            run = subprocess.run(command, env=env, capture_output=True, timeout=60)
            exit_code, stdout, stderr = run.returncode, run.stdout, run.stderr
        except subprocess.TimeoutExpired as error:
            timed_out = True
            exit_code, stdout, stderr = -1, error.stdout or b'', error.stderr or b''
        write_json(out / ('capability-' + label + '.stdio.json'), {
            'stdout_base64': base64.b64encode(stdout).decode('ascii'),
            'stderr_base64': base64.b64encode(stderr).decode('ascii'),
            'stdout_sha256': hashlib.sha256(stdout).hexdigest(), 'stderr_sha256': hashlib.sha256(stderr).hexdigest()})
        (out / ('capability-' + label + '.stdout.log')).write_text(stdout.decode('utf-8', errors='replace'), encoding='utf-8')
        (out / ('capability-' + label + '.stderr.log')).write_text(stderr.decode('utf-8', errors='replace'), encoding='utf-8')
        observed, parse_error = {}, ''
        if result.is_file():
            try:
                observed = json.loads(result.read_text(encoding='utf-8-sig'))
            except (ValueError, UnicodeError) as error:
                parse_error = str(error)
        expected_module_base = str(powershell.parent / 'Modules/Microsoft.PowerShell.Utility')
        passed = (exit_code == 0 and not timed_out and not parse_error and observed.get('passed') is True and
                  observed.get('get_file_hash_available') is True and observed.get('actual_sha256') == known_sha and
                  observed.get('expected_sha256') == known_sha and observed.get('known_file_bytes') == 3 and
                  observed.get('major') == 5 and observed.get('minor') == 1 and observed.get('edition') == 'Desktop' and
                  observed.get('platform') == 'Win32NT' and observed.get('apartment') == 'STA' and
                  observed.get('localappdata_absent') is True and observed.get('console_encoding') == 'utf-8' and
                  observed.get('command_module_name') == 'Microsoft.PowerShell.Utility' and
                  observed.get('command_type') in ('Function', 'Cmdlet') and bool(observed.get('module_version')) and
                  os.path.normcase(observed.get('executable', '')) == os.path.normcase(str(powershell.resolve())) and
                  os.path.normcase(observed.get('module_base', '')) == os.path.normcase(expected_module_base) and
                  isinstance(observed.get('pid'), int) and observed['pid'] > 0)
        report['probes'].append({'label': label, 'command': command, 'exit_code': exit_code, 'timed_out': timed_out,
            'child_module_path_environment': module_path_environment(env), 'passed': bool(passed),
            'parse_error': parse_error, 'observed': observed})
    report['inherited_probe_passed'] = report['probes'][0]['passed']
    report['sanitized_probe_passed'] = report['probes'][1]['passed']
    report['diagnostic_result'] = ('inherited_failed_sanitized_passed' if not report['inherited_probe_passed'] and report['sanitized_probe_passed']
                                  else 'both_passed' if report['inherited_probe_passed'] and report['sanitized_probe_passed']
                                  else 'sanitized_capability_failed')
    # An unexpectedly healthy inherited environment is diagnostic success, not a forced failure.
    report['passed'] = report['sanitized_probe_passed'] and sha(known) == known_sha
    write_json(out / 'capability-preflight.json', report)
    return report


def load_original_contract(inputs):
    """Compile only named constant/function nodes from exact pinned source bytes."""
    inputs = Path(inputs)
    namespace = {'Path': Path, 'hashlib': hashlib, 'json': json, 'shutil': shutil,
                 'FIXTURES': inputs / 'fixtures'}
    contracts = [
        ('test_model_aliases.py', {'PINS', 'SIZES'}, {'sha'}),
        ('test_model_selection.py', {'CLASSIC', 'ALIAS', 'SMALL', 'INT4', 'SMALL_ALIAS', 'IDS', 'SHIPPED', 'INI_PINS'},
         {'prepare', 'refresh', 'opti_flag_cases', 'cases', 'put', 'fixture'}),
    ]
    selected = []
    for filename, variables, functions in contracts:
        source = inputs / filename
        raw = source.read_bytes()
        check(hashlib.sha256(raw).hexdigest() == ORIGINAL_PINS[filename], 'Original Python contract differs: ' + filename)
        text = raw.decode('utf-8')
        parsed = ast.parse(text, filename=filename)
        nodes, got_variables, got_functions = [], set(), set()
        for node in parsed.body:
            names = set()
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    names.update(x.id for x in ast.walk(target) if isinstance(x, ast.Name))
                if names & variables:
                    check(names <= variables, 'Mixed allowed/disallowed assignment')
                    got_variables.update(names)
                    nodes.append(node)
            elif isinstance(node, ast.FunctionDef) and node.name in functions:
                check(not node.decorator_list, 'Decorated fixture function is not allowed')
                got_functions.add(node.name)
                nodes.append(node)
        check(got_variables == variables and got_functions == functions, 'AST allowlist membership differs')
        for node in nodes:
            segment = ast.get_source_segment(text, node)
            selected.append({'file': filename, 'line': node.lineno, 'end_line': node.end_lineno,
                             'sha256': hashlib.sha256(segment.encode('utf-8')).hexdigest()})
        exec(compile(ast.Module(body=nodes, type_ignores=[]), 'pinned/' + filename, 'exec'), namespace)
    check(namespace['PINS'] == MODEL_PINS, 'Model pin constants differ')
    specs = namespace['cases']()
    check(len(specs) == 79 and hashlib.sha256(canonical(specs)).hexdigest() == SPEC_SHA, 'Legacy 79 specs differ')
    check(sum(s['mode'] == 'prepare' for s in specs) == 45 and sum(s['mode'] == 'refresh' for s in specs) == 34,
          'Legacy Prepare/refresh partition differs')
    return namespace, specs, selected


def additional_cases():
    old = '[Network]\nModel=old'
    def extraction(name, mode, error=None, calls=1):
        return {'name': name, 'spec': dict(name=name, mode='prepare', network=old,
                files=['dlssnr-int4.bin'], missing=None, ready=error is None, extract='explicit'),
                'tool_role': 'extractor', 'tool_mode': mode, 'expected_error': error,
                'expected_ready': error is None, 'expected_calls': calls,
                'tool_pin_enabled': calls != 0}
    def conversion(name, mode, required, error=None):
        return {'name': name, 'spec': dict(name=name, mode='prepare', network=old,
                files=['dlssnr.bin'], missing='dlssnr-int4.bin' if error else None,
                ready=error is None, converter_fails=True, int4=required),
                'tool_role': 'converter', 'tool_mode': mode, 'expected_error': error,
                'expected_ready': error is None, 'expected_calls': 1, 'tool_pin_enabled': True}
    return [
        extraction('native-extractor-stderr-success', 'extract-stderr'),
        extraction('native-extractor-exit7-valid-output', 'extract-fail-valid', 'H024.ModelExtractionFailed'),
        extraction('native-extractor-wrong-output', 'extract-bad-output', 'H024.ExtractedModelIdentity'),
        extraction('native-extractor-source-mutation', 'extract-mutate', 'H024.ModelSourceChanged'),
        extraction('native-extractor-unmapped-identity', 'extract-ok', 'H024.ExtractorIdentity', calls=0),
        conversion('native-optional-int4-partial-failure', 'convert-fail-partial', False),
        conversion('native-required-int4-success', 'convert-ok', True),
        conversion('native-required-int4-partial-failure', 'convert-fail-partial', True, 'H024.MochiUnavailable'),
    ]


def legacy_oracle(spec, exit_code, observed):
    # Preserved consumer assertions from the original main(); no platform weakening.
    expected_error = 'H024.MochiUnavailable' if spec.get('missing') else None
    passed = (exit_code == 0 and observed.get('error_code') == expected_error
              and observed.get('ready') is spec['ready'] and observed.get('ini_unchanged') is True
              and (not spec.get('missing') or spec['missing'] in observed.get('error', ''))
              and all(name in observed.get('error', '') for name in spec.get('missing_models', []))
              and observed.get('game_unchanged') is True)
    if spec['network'] == 'shipped':
        passed = passed and observed.get('shipped_profile') is True
    if spec.get('extract'):
        passed = passed and 'dlssnr.bin' in observed.get('staged_models', [])
    return bool(passed)


def verify_inputs(root, manifest):
    check(manifest['source_revision'] == REVISION and manifest['source_tree'] == TREE, 'Production identity differs')
    rows = manifest['files']
    check(len(rows) == len({r['package_path'] for r in rows}), 'Duplicate manifest path')
    observed = []
    for row in rows:
        rel = Path(row['package_path'])
        check(not rel.is_absolute() and '..' not in rel.parts, 'Unsafe manifest path')
        path = root / rel
        check(path.is_file() and not path.is_symlink(), 'Missing or linked input: ' + str(rel))
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        check(len(raw) == row['bytes'] and digest == row['sha256'], 'Pinned input differs: ' + str(rel))
        observed.append({'path': rel.as_posix(), 'bytes': len(raw), 'sha256': digest,
                         'lf': raw.count(b'\n'), 'crlf': raw.count(b'\r\n')})
    return observed


def expected_native(spec, extra, case_root):
    root = Path(case_root)
    role = extra['tool_role'] if extra else ('extractor' if spec.get('extract') else 'converter' if spec.get('converter_fails') else None)
    if not role:
        return {'calls': 0, 'role': None, 'mode': None, 'argv': [], 'input': None, 'output': None}
    mode = extra['tool_mode'] if extra else ('extract-ok' if role == 'extractor' else 'convert-fail')
    exe = root / 'package/compat-model-tools' / TOOL_NAMES[role]
    if role == 'extractor':
        source = root / ('package/nvngx_dlssnr.dll' if spec['extract'] == 'automatic' else 'source.dll')
        output_dir = root / ('extracted-models-auto' if spec['extract'] == 'automatic' else 'extracted-models')
        argv = [str(exe), str(source), str(output_dir)]
        output = output_dir / 'dlssnr.bin'
    else:
        source = root / 'models' / ('dlssnr.bin' if 'dlssnr.bin' in spec['files'] else 'CC_SILVER_AARDWOLD.bin')
        output = root / 'stage/dlssnr-amd/dlssnr-int4.bin'
        argv = [str(exe), str(source), str(root / 'package/compat-model-tools/int4'), str(output)]
    return {'calls': extra['expected_calls'] if extra else 1, 'role': role, 'mode': mode,
            'argv': argv, 'input': source, 'output': output, 'exe': exe,
            'exit_code': 7 if mode in ('extract-fail-valid', 'convert-fail', 'convert-fail-partial') else 0,
            'stderr': mode in ('extract-stderr', 'convert-fail-partial')}


def raw_file(path):
    path = Path(path)
    if not path.exists():
        return {'exists': False}
    check(path.is_file() and not path.is_symlink(), 'Observed path is not a plain file')
    return {'exists': True, 'bytes': path.stat().st_size, 'sha256': sha(path)}


def verify_native(record, events, native, observed, before, after, tool_digest):
    problems = []
    def need(ok, why):
        if not ok:
            problems.append(why)
    need(len(events) == native['calls'], 'native call count differs')
    if native['calls']:
        if len(events) != 1:
            return problems
        e = events[0]
        need(e.get('event') == 'native_model_tool' and e.get('role') == native['role'], 'native event/role differs')
        need(e.get('mode') == native['mode'], 'native mode differs')
        need(e.get('argv') == native['argv'], 'native argv differs')
        need(e.get('module') == native['argv'][0], 'native module identity differs')
        need(isinstance(e.get('pid'), int) and e['pid'] > 0 and e['pid'] != observed.get('powershell_pid'), 'native PID is invalid')
        need(e.get('exit_code') == native['exit_code'], 'native exit differs')
        need(e.get('stderr_written') is native['stderr'], 'native stderr observation differs')
        written = native['role'] == 'extractor' or native['mode'] in ('convert-ok', 'convert-fail-partial')
        need(e.get('output_written') is written, 'native output write observation differs')
        payload = (BAD_BYTES if native['mode'] == 'extract-bad-output' else CLASSIC_BYTES) if native['role'] == 'extractor' else (
            INT4_BYTES if native['mode'] == 'convert-ok' else PARTIAL_BYTES if native['mode'] == 'convert-fail-partial' else b'')
        need(e.get('output_hex') == payload.hex() and e.get('output_bytes') == len(payload),
             'native output read-back differs before consumer cleanup')
        if isinstance(e.get('output_hex'), str):
            try:
                raw_output = bytes.fromhex(e['output_hex'])
                record['native_output_before_cleanup'] = {'exists': e.get('output_written'), 'bytes': len(raw_output),
                    'sha256': hashlib.sha256(raw_output).hexdigest()}
            except ValueError:
                need(False, 'native output read-back is not valid hexadecimal')
        need(record['copied_tool']['sha256'] == tool_digest, 'fixture EXE copied bytes differ')
        need(e.get('source_mutated') is (native['mode'] == 'extract-mutate'), 'source mutation event differs')
    if native['role']:
        expected_input = before
        if native['mode'] == 'extract-mutate':
            original = b'owned extractor input'
            expected_input = {'exists': True, 'bytes': len(original) + 1, 'sha256': hashlib.sha256(original + b'!').hexdigest()}
        need(after == expected_input, 'raw input before/after differs from expected mutation contract')
    return problems


def one_case(root, out, ns, powershell, binaries, spec, extra, index):
    name = spec['name']
    with tempfile.TemporaryDirectory(prefix=f'c{index:02d}-', dir=out / OWNED_NAME) as temporary:
        case_root = Path(temporary)
        case = ns['fixture'](case_root, copy.deepcopy(spec))
        # Remove every POSIX executable substitution. Model bindings remain only explicit known sentinel hashes.
        case['pins'] = {k: v for k, v in case['pins'].items() if v in MODEL_PINS.values()}
        case['tool_bindings'] = []
        native = expected_native(spec, extra, case_root)
        copied = None
        if native['role']:
            role = native['role']
            shutil.copyfile(binaries[role], native['exe'])
            copied = {'path': str(native['exe']), **raw_file(native['exe']), 'role': role}
            if not extra or extra['tool_pin_enabled']:
                case['tool_bindings'].append({'path': str(native['exe']), 'role': role,
                                              'actual_sha256': copied['sha256'], 'vendor_pin': TOOL_PINS[role]})
        # This digest is a declared fixture output, never an automatically trusted observed output.
        if extra and extra['tool_mode'] == 'convert-ok':
            case['pins'][hashlib.sha256(INT4_BYTES).hexdigest()] = MODEL_PINS['int4']
        check(all(v in MODEL_PINS.values() for v in case['pins'].values()), 'Unexpected model-pin substitution')
        check(all(len(str(p)) < 260 for p in case_root.rglob('*')), 'This test does not claim full-product long-path support')
        write_json(case_root / 'case.json', case)
        input_before = raw_file(native['input']) if native['input'] else None
        event_file = case_root / 'native-events.jsonl'
        env = child_environment(os.environ)
        env.update(LM_NATIVE_ROOT=str(case_root), LM_NATIVE_LOG=str(event_file), LM_NATIVE_MODE=native['mode'] or 'unused')
        command = [str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-STA',
                   '-File', str(root / 'model-selection-native.Tests.ps1'),
                   '-Package', str(root / 'package'), '-CaseRoot', str(case_root)]
        timed_out = False
        try:
            run = subprocess.run(command, env=env, capture_output=True, timeout=120)
            exit_code, stdout, stderr = run.returncode, run.stdout, run.stderr
        except subprocess.TimeoutExpired as error:
            timed_out = True
            exit_code, stdout, stderr = -1, error.stdout or b'', error.stderr or b''
        # Raw base64 is text and preserves every byte even if an error is emitted in an unexpected encoding.
        write_json(out / (name + '.stdio.json'), {'stdout_base64': base64.b64encode(stdout).decode('ascii'),
                   'stderr_base64': base64.b64encode(stderr).decode('ascii'),
                   'stdout_sha256': hashlib.sha256(stdout).hexdigest(), 'stderr_sha256': hashlib.sha256(stderr).hexdigest()})
        (out / (name + '.stdout.log')).write_text(stdout.decode('utf-8', errors='replace'), encoding='utf-8')
        (out / (name + '.stderr.log')).write_text(stderr.decode('utf-8', errors='replace'), encoding='utf-8')
        observed = json.loads((case_root / 'actual.json').read_text(encoding='utf-8-sig')) if (case_root / 'actual.json').is_file() else {}
        events = [json.loads(line) for line in event_file.read_text(encoding='utf-8').splitlines()] if event_file.exists() else []
        input_after = raw_file(native['input']) if native['input'] else None
        output = raw_file(native['output']) if native['output'] else None
        int4 = raw_file(case_root / 'stage/dlssnr-amd/dlssnr-int4.bin')
        record = {'name': name, 'group': 'native-boundary' if extra else 'legacy-79', 'expected': spec,
                  'command': command, 'exit_code': exit_code, 'timed_out': timed_out, 'observed': observed,
                  'tool_events': events, 'copied_tool': copied, 'input_before': input_before,
                  'input_after': input_after, 'tool_output': output, 'staged_int4': int4,
                  'fixture_model_pin_bindings': case['pins'], 'fixture_tool_bindings': case['tool_bindings']}
        record['child_environment_policy'] = {'localappdata_absent': not any(k.upper() == 'LOCALAPPDATA' for k in env),
                                             'psmodulepath_absent_before_start': not any(k.upper() == 'PSMODULEPATH' for k in env)}
        problems = []
        if timed_out:
            problems.append('PowerShell timeout')
        if extra:
            if not (exit_code == 0 and observed.get('error_code') == extra['expected_error'] and
                    observed.get('ready') is extra['expected_ready'] and observed.get('ini_unchanged') is True and
                    observed.get('game_unchanged') is True):
                problems.append('native boundary consumer result differs')
        elif not legacy_oracle(spec, exit_code, observed):
            problems.append('original legacy consumer oracle failed')
        ps = observed.get('powershell', {})
        if not (ps.get('major') == 5 and ps.get('minor') == 1 and ps.get('edition') == 'Desktop' and
                ps.get('apartment') == 'STA' and ps.get('windows') is True and ps.get('localappdata_absent') is True and
                os.path.normcase(ps.get('executable', '')) == os.path.normcase(str(powershell.resolve())) and
                ps.get('console_encoding') == 'utf-8'):
            problems.append('child is not the requested isolated Windows PowerShell 5.1 STA process')
        if native['role']:
            problems += verify_native(record, events, native, observed, input_before, input_after, sha(binaries[native['role']]))
            if native['role'] == 'extractor':
                want = {'exists': False}
                if native['calls']:
                    data = BAD_BYTES if native['mode'] == 'extract-bad-output' else CLASSIC_BYTES
                    want = {'exists': True, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                if output != want:
                    problems.append('raw extracted output differs')
            elif native['mode'] == 'convert-ok':
                want = {'exists': True, 'bytes': len(INT4_BYTES), 'sha256': hashlib.sha256(INT4_BYTES).hexdigest()}
                if int4 != want:
                    problems.append('raw successful INT4 output differs')
                rows = [r for r in observed.get('model_receipts', []) if r.get('path') == 'dlssnr-amd/dlssnr-int4.bin']
                if len(rows) != 1 or rows[0].get('sha256') != MODEL_PINS['int4'] or rows[0].get('bytes') != len(INT4_BYTES):
                    problems.append('successful INT4 receipt differs')
            elif int4.get('exists'):
                problems.append('failed converter left a partial INT4 file')
            if native['stderr'] and STDERR_SENTINEL not in (stdout + stderr).decode('utf-8', errors='replace'):
                # Native output is deliberately captured by production; converter keeps it in its diagnostic file.
                log = case_root / 'package/int4-hazirlama.log'
                if native['role'] != 'converter' or not log.is_file() or STDERR_SENTINEL not in log.read_text(encoding='utf-8-sig'):
                    # Extractor stderr is consumed into $toolOutput without public logging; the PE event proves it was written.
                    if native['role'] != 'extractor':
                        problems.append('native stderr was not retained by converter diagnostics')
        elif events:
            problems.append('unexpected native process')
        diagnostic = case_root / 'package/int4-hazirlama.log'
        if diagnostic.is_file():
            (out / (name + '.int4.log')).write_bytes(diagnostic.read_bytes())
        record['problems'] = problems
        record['passed'] = not problems
        write_json(out / (name + '.json'), record)
        print(name + ' ' + ('PASS' if record['passed'] else 'FAIL: ' + '; '.join(problems)), flush=True)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--powershell', type=Path, required=True)
    parser.add_argument('--extractor', type=Path, required=True)
    parser.add_argument('--converter', type=Path, required=True)
    args = parser.parse_args()
    check(os.name == 'nt', 'This runner requires native Windows; no emulated success is accepted')
    root, out = args.root.resolve(), args.out.resolve()
    check(out.is_dir() and not (out / 'model-results.json').exists(), 'A fresh model evidence directory is required')
    manifest_path = root / 'source-manifest.json'
    manifest_sha = sha(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    before = verify_inputs(root, manifest)
    ns, original, allowlist = load_original_contract(root / 'inputs')
    vectors = json.loads((root / 'case-vectors.json').read_text(encoding='utf-8'))
    check(vectors['legacy'] == original and vectors['native'] == additional_cases(), 'Frozen test vectors differ')
    write_json(out / 'ast-allowlist-observed.json', allowlist)
    binary_paths = {'extractor': args.extractor.resolve(), 'converter': args.converter.resolve()}
    for role, path in binary_paths.items():
        check(path.is_file() and path.read_bytes()[:2] == b'MZ', 'Missing real Windows PE fixture: ' + role)
    owned = out / OWNED_NAME
    owned.mkdir(exist_ok=False)
    report = {'schema': 1, 'source_revision': REVISION, 'source_tree': TREE,
              'legacy_case_count': 79, 'native_boundary_case_count': 8,
              'windows_executed': True, 'powershell_51_required': True,
              'controlled_model_and_executable_hashes': True, 'actual_vendor_model_tools_executed': False,
              'vendor_weights': False, 'full_installer': False, 'full_product': False, 'gpu': False, 'game': False,
              'source_manifest_sha256': manifest_sha, 'source_hashes_before': before,
              'source_unchanged': False, 'cases': [], 'passed': False}
    write_json(out / 'model-results.json', report)
    try:
        report['capability_preflight'] = capability_preflight(root, out, args.powershell)
        write_json(out / 'model-results.json', report)
        check(report['capability_preflight']['passed'],
              'Windows PowerShell 5.1 capability preflight failed; no model cases were started')
        for i, spec in enumerate(original):
            report['cases'].append(one_case(root, out, ns, args.powershell, binary_paths, spec, None, i))
            write_json(out / 'model-results.json', report)
        for i, extra in enumerate(vectors['native'], 79):
            report['cases'].append(one_case(root, out, ns, args.powershell, binary_paths, extra['spec'], extra, i))
            write_json(out / 'model-results.json', report)
        after = verify_inputs(root, manifest)
        check(sha(manifest_path) == manifest_sha, 'Source manifest changed during execution')
        report['source_hashes_after'] = after
        report['source_unchanged'] = before == after
        report['passed'] = len(report['cases']) == 87 and all(c['passed'] for c in report['cases']) and before == after
    except Exception as error:
        report['error'] = str(error)
        raise
    finally:
        write_json(out / 'model-results.json', report)
    print(f"{sum(c['passed'] for c in report['cases'])}/87 native Windows model preparation cases passed", flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
