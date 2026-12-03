#!/usr/bin/env python3
"""A3 production-derived CPU regression and genuine 1.1.5 RED/disabled parity.

--emit-only is an explicit no-compiler preparation mode. Baseline and candidate
read separate actual source roots. The original 115 BASE and all ten whole-file
SHARED guards remain mandatory; the 68 disabled raw logs are never normalized.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile

BASE115 = 'b885f390ef6a8266ad364555c2e809855eb46ef7'
TREE115 = 'b937e4c86efee330409c3d29990e09e9afa860a1'
ORIGINAL115_BASE = 'cb755caca94290c42fbb71cdf4caa08331b8bd82'
UNIT_CASES = ('disabled_10000', 'three_windows_50', 'threshold_71_72', 'middle_window_clears',
              'settle_120_then_121', 'reset_clears_partial_streak', 'reset_preserves_latch',
              'option_engine_changes', 'ignored_10000', 'closed_predicates')
CONTEXT_CASES = ('a3-three-windows-50', 'a3-pending-10000', 'a3-producer-pending-10000',
                 'a3-missing-textures-10000', 'a3-no-depth-10000', 'a3-nr-reset',
                 'a3-nr-latched-reset', 'a3-nr-config-sync', 'a3-temporal-reset',
                 'a3-temporal-latched-reset', 'a3-provider-latched-reset',
                 'a3-owner-settle-120', 'a3-bo2-modeled-timeline')
RED_UNITS = ('three_windows_50', 'settle_120_then_121')
RED_CONTEXTS = ('a3-three-windows-50', 'a3-no-depth-10000', 'a3-nr-reset')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def snapshot(repo, ref, target):
    """Read Git objects into scratch. Never create worktrees, refs or index entries.

    All production headers are retained, plus the exact C++ extraction owners
    and source-contract files. Each compiled side therefore sees its own real
    headers rather than accidentally borrowing the candidate F5AutoFfx.h.
    """
    target.mkdir()
    selected_cpp = {'OptiScaler/Config.cpp', 'OptiScaler/dlssnr/DlssNr_Menu.cpp',
                    'OptiScaler/menu/menu_common.cpp', 'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp',
                    'OptiScaler/dlssnr/backend/LmxxfBackend.cpp'}
    keep_suffixes = {'.h', '.hpp', '.hh', '.hxx', '.inc', '.inl', '.def', '.py', '.in', '.vcxproj', '.filters'}
    process = subprocess.Popen(['git', '-C', str(repo), 'archive', ref, 'OptiScaler', 'tests'], stdout=subprocess.PIPE)
    files = 0
    try:
        with tarfile.open(fileobj=process.stdout, mode='r|') as archive:
            for member in archive:
                relative = Path(member.name)
                if not member.isfile() or (relative.suffix not in keep_suffixes and member.name not in selected_cpp):
                    continue
                if relative.is_absolute() or '..' in relative.parts:
                    raise ValueError('Unsafe Git archive member: ' + member.name)
                data = archive.extractfile(member).read()
                destination = target / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data);files += 1
    finally:
        process.stdout.close()
    if process.wait() != 0:
        raise RuntimeError('Git source snapshot failed')
    return files


def execute(command, cwd, log):
    result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=300, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    log.write_bytes(result.stdout)
    return {'command': [str(part) for part in command], 'exit_code': result.returncode,
            'log': str(log), 'sha256': digest(result.stdout)}


def compile_cases(root, rendered, names, compiler, context):
    source = Path(rendered['source']);destination = source.parent;binary = destination / 'run'
    command = [compiler, '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all']
    if context:
        command += ['-include', str(root / 'tests/host_progress_boundary_stub.h')]
    command += ['-I' + str(root / 'OptiScaler'), str(source), '-o', str(binary)]
    build = execute(command, root, destination / 'compile.log')
    cases = {}
    if build['exit_code'] == 0:
        for name in names:
            row = execute([str(binary), name], root, destination / (name + '.log'))
            row['assertion_red'] = row['exit_code'] == 1 and b'A3_ASSERT:' in Path(row['log']).read_bytes()
            cases[name] = row
            print(f'{name} exit={row["exit_code"]}', flush=True)
    return {**rendered, 'compile': build, 'cases': cases,
            'passed': build['exit_code'] == 0 and len(cases) == len(names) and
                      all(row['exit_code'] == 0 for row in cases.values())}


def contracts116(root, legacy):
    present = (root / legacy.PRESENT).read_text();helper = (root / legacy.HELPER).read_text()
    update = legacy.block(present, '    void UpdateGuideSafety(')
    original = legacy.contracts(root)
    # Keep every original 115 source contract, including its version-aware
    # actual Context integration check, and add the A3-specific contracts.
    records = list(original)
    checks = {
        'window_240': 'constexpr std::uint32_t Window = 240;' in helper,
        'settle_120': 'constexpr std::uint32_t SettleDecisions = 120;' in helper,
        'three_windows': 'constexpr std::uint32_t WindowsRequired = 3;' in helper,
        'note_reset_present': 'inline void NoteReset(State& s)' in helper,
        'existing_include_and_context_state': '#include "F5CutPrefix.h"\n#include "F5AutoFfx.h"' in present and
            'Lemmylevni::F5Auto::State f5Auto{};' in present,
        'all_engine_guard': 'return engine==1 && !Lemmylevni::F5Auto::UseFfx(f5Auto,' in
            legacy.block(present, '    bool F5Requested()'),
        'three_provider_sites': present.count('F5Requested()') == 4 and
            all(fragment in present for fragment in (
                'const bool requestF5 = !usingNative && F5Requested();',
                'cutDeadline=orderedFg && F5Requested();',
                'if(orderedFg && !usingNative && F5Requested()) {')),
        'real_depth_gate': bool(re.search(r'!sceneCut\s*&&\s*lastDepthReal\s*&&', update)),
        'actual_confidence_reasons': bool(re.search(r'const bool f5Decision\s*=\s*lastGuideSafety.reason\s*==\s*GS::Ready\s*\|\|\s*lastGuideSafety.reason\s*==\s*GS::LowConfidence', update)),
        'confidence_rejected_argument': bool(re.search(r'lastGuideSafety.reason\s*==\s*GS::LowConfidence\s*\|\|\s*lastGuideSafety.confidenceDegraded', update)),
        'counted_f5_decision': bool(re.search(r'lastGuideFrame.boundaryReason\s*==\s*FrameLifecycle::ResetReason::None\s*&&\s*f5Decision\s*,', update)),
        'transition_counter_once': update.count('Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5AutoFfx);') == 1,
        'transition_log_preserved': 'F5-AUTO-FFX:' in update,
        'existing_counter_enum_order': bool(re.search(r'Stall,\s*F5AutoFfx,\s*GlInputWait,\s*GlInputLate,(?:\s*\w+,)*\s*Count',
            (root / 'OptiScaler/telemetry/LemmylevniMeasure.h').read_text())),
        'updated_help_text_same_menu_ids': all(part in (root / 'OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text()
            for part in ('art arda üç pencerede (her biri 240 F5 kararı)', 'Sıfırlamadan sonraki 120 karar',
                         '##F5AutoFfx115', '##F5AutoFfxPercent115')),
        'temporal_hook_after_real_decision': bool(re.search(
            r'lastReset=lastBridgeReset=FrameLifecycle::TemporalController::ResetHistory\(temporalReason\);\s*'
            r'if\s*\(lastReset\)\s*Lemmylevni::F5Auto::NoteReset\(f5Auto\);', update)),
    }
    records += [{'case': name, 'passed': passed} for name, passed in checks.items()]
    return records, original


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-ref', help='Read actual source/includes from this immutable Git object into --out')
    parser.add_argument('--expect', choices=('green', 'red'), default='green')
    parser.add_argument('--baseline-results', type=Path, help='Completed genuine 1.1.5 RED results; when omitted, GREEN first runs the pinned baseline for all 68 byte comparisons')
    parser.add_argument('--emit-only', action='store_true', help='Extract/write fixtures only; no compiler or binary execution')
    parser.add_argument('--compiler', default='c++')
    args = parser.parse_args(argv);repo = args.repo.resolve();out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    # Current test helpers are the common boundary model on both sides. Actual
    # production fragments and every included production header use source_root.
    sys.path.insert(0, str(repo / 'tests'))
    import test_f5_auto_ffx115 as legacy
    import f5_auto_ffx116_fixture as fixture
    if legacy.BASE != ORIGINAL115_BASE or len(legacy.SHARED) != 10:
        raise AssertionError('Original 115 BASE/SHARED contract was changed')
    source_root = repo
    source_ref = git(repo, 'rev-parse', args.source_ref or 'HEAD').decode().strip()
    source_tree = git(repo, 'rev-parse', (args.source_ref or 'HEAD') + '^{tree}').decode().strip()
    if args.expect == 'red' and (not args.source_ref or source_ref != BASE115 or source_tree != TREE115):
        raise AssertionError('Behavioral RED requires the genuine pinned 1.1.5 source and tree')
    snapshot_files = None
    if args.source_ref:
        source_root = out / 'source'
        snapshot_files = snapshot(repo, source_ref, source_root)
    watched = legacy.PRODUCTION + legacy.SHARED
    before = {path: digest((source_root / path).read_bytes()) for path in watched}
    shared = []
    for path in legacy.SHARED:
        actual = (source_root / path).read_bytes();historical = git(repo, 'show', legacy.BASE + ':' + path)
        shared.append({'path': path, 'matches': actual == historical,
                       'actual_sha256': digest(actual), 'baseline_sha256': digest(historical)})
    if not all(row['matches'] for row in shared):
        (out / 'shared-source-failure.json').write_text(json.dumps(shared, indent=2) + '\n')
        raise AssertionError('Original unconditional 115 whole-file SHARED guard failed; no parity claim is allowed')
    legacy_cases = legacy.constant_cases(repo / 'tests/test_present_guide_safety.py')
    b1_cases = legacy.constant_cases(repo / 'tests/test_f5_pipelined_guides.py')
    if len(legacy_cases) != 50 or len(b1_cases) != 17 or len(set(legacy_cases + b1_cases)) != 67:
        raise AssertionError('Original 50 + 17 disabled case inventory changed')
    closed = legacy_cases + b1_cases + ('e2-disabled-stream',)
    baseline_execution = None
    if not args.emit_only and args.expect == 'green' and args.baseline_results is None:
        # Final-source validation must be self-contained. Never substitute a
        # candidate header or skip parity because an earlier scratch log expired.
        baseline_out = out / 'baseline-115'
        command = [sys.executable, '-B', str(Path(__file__).resolve()), '--repo', str(repo),
                   '--source-ref', BASE115, '--expect', 'red', '--out', str(baseline_out),
                   '--compiler', args.compiler]
        baseline_execution = execute(command, repo, out / 'baseline-controller.log')
        if baseline_execution['exit_code'] != 0:
            raise AssertionError('Pinned 1.1.5 behavioral RED and positive controls failed; candidate GREEN is not allowed')
        args.baseline_results = baseline_out / 'results.json'
    policy, policy_fragments = fixture.policy_source(source_root)
    context, context_fragments = fixture.context_source(source_root, repo / 'tests')
    units = fixture.write_unit(out, 'policy', policy, policy_fragments)
    contexts = fixture.write_unit(out, 'context', context, context_fragments)
    contract_rows, old_contract_rows = contracts116(source_root, legacy)
    report = {'item': 'A3', 'expect': args.expect, 'source_commit': source_ref, 'source_tree': source_tree,
              'source_root': str(source_root), 'source_ref_snapshot': bool(args.source_ref),
              'working_source_sha256': before, 'source_snapshot_files': snapshot_files,
              'baseline_execution': baseline_execution,
              'original_115_baseline': legacy.BASE, 'shared_source_checks': shared,
              'contracts116': contract_rows, 'original115_contract_observations': old_contract_rows,
              'legacy_cases_expected': 50, 'b1_cases_expected': 17, 'closed_expected': 68,
              'closed_cases': list(closed), 'unit': units, 'context': contexts,
              'prepared_only': args.emit_only, 'compile_attempted': not args.emit_only,
              'windows_executed': False, 'gpu_executed': False, 'game_executed': False,
              'scope': 'Real policy, Context safety/prepare/reset/submission/export; modeled graphics boundaries and clock.'}
    if not args.emit_only:
        report['unit'] = compile_cases(source_root, units, UNIT_CASES, args.compiler, False)
        report['context'] = compile_cases(source_root, contexts, closed + CONTEXT_CASES, args.compiler, True)
        unit_rows = report['unit']['cases'];context_rows = report['context']['cases']
        compiled = report['unit']['compile']['exit_code'] == report['context']['compile']['exit_code'] == 0
        report['closed_passed'] = all(name in context_rows and context_rows[name]['exit_code'] == 0 for name in closed)
        legacy_log = Path(context_rows['b1-legacy']['log']) if 'b1-legacy' in context_rows else None
        report['b1_legacy_exact'] = bool(legacy_log and b'legacy_export_reset_motion_depth=10111011101101111011101110111011\n' in legacy_log.read_bytes())
        if args.expect == 'red':
            # Feature assertions must fail after successful compilation. Any
            # compiler failure, UBSan crash, or unrelated missing anchor is not RED.
            report['behavioral_red'] = compiled and all(unit_rows.get(name, {}).get('assertion_red') for name in RED_UNITS) and all(
                context_rows.get(name, {}).get('assertion_red') for name in RED_CONTEXTS)
            baseline_controls = ('disabled_10000', 'option_engine_changes', 'ignored_10000', 'closed_predicates')
            baseline_context_controls = ('a3-producer-pending-10000', 'a3-missing-textures-10000')
            report['passed'] = report['behavioral_red'] and report['closed_passed'] and report['b1_legacy_exact'] and all(
                unit_rows.get(name, {}).get('exit_code') == 0 for name in baseline_controls) and all(
                context_rows.get(name, {}).get('exit_code') == 0 for name in baseline_context_controls)
        else:
            comparisons = []
            if args.baseline_results:
                baseline = json.loads(args.baseline_results.read_text())
                valid_baseline = baseline.get('source_commit') == BASE115 and baseline.get('source_tree') == TREE115 and baseline.get('behavioral_red') and baseline.get('passed')
                if not valid_baseline:
                    raise AssertionError('Comparison results are not a successful genuine 1.1.5 behavioral RED run')
                for name in closed:
                    old = baseline['context']['cases'].get(name);new = context_rows.get(name)
                    old_path = Path(old['log']) if old else None;new_path = Path(new['log']) if new else None
                    available = bool(old_path and new_path and old_path.exists() and new_path.exists())
                    equal = available and old_path.read_bytes() == new_path.read_bytes()
                    comparisons.append({'case': name, 'available': available, 'byte_equal': equal,
                                        'baseline_sha256': digest(old_path.read_bytes()) if available else None,
                                        'candidate_sha256': digest(new_path.read_bytes()) if available else None})
            report['closed_equality_115'] = comparisons
            report['passed'] = compiled and report['unit']['passed'] and report['context']['passed'] and report['b1_legacy_exact'] and all(
                row['passed'] for row in contract_rows) and len(comparisons) == 68 and all(row['byte_equal'] for row in comparisons)
    after = {path: digest((source_root / path).read_bytes()) for path in watched}
    report['source_unchanged'] = before == after
    if not args.emit_only:
        report['passed'] = report['passed'] and report['source_unchanged']
    (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'prepared_only': args.emit_only, 'compile_attempted': not args.emit_only,
                      'passed': report.get('passed'), 'source_unchanged': report['source_unchanged'],
                      'results': str(out / 'results.json')}, ensure_ascii=False))
    return 0 if args.emit_only and report['source_unchanged'] or report.get('passed') else 1


if __name__ == '__main__':
    raise SystemExit(main())
