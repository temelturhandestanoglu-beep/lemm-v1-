#!/usr/bin/env python3
"""Run the seven C1-C4/version regressions on one final clean 1.1.4 source.

Default is a plan only. Historical acceptance attempts are immutable commit-bound
inputs; these final regressions do not create another acceptance attempt. No
native product build, Windows/game run or physical GPU execution is implied.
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
HERE = Path(__file__).resolve().parent
ITEMS = ['C1', 'C2', 'C3', 'C4']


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


EV = load('v114_item_source_evidence', HERE / 'evidence.py')
# The accepted inventories below contain case/input identities, not algorithms.
CASE_IDS = {'present': ['nr-300ms',
             'post-300ms',
             'shared-main-post',
             'shared-start-deadline',
             'long-4500ms',
             'cap4000-timeout',
             'runtime-low-clamp',
             'runtime-high-clamp',
             'config-missing',
             'config-low',
             'config-high',
             'config-roundtrip'],
 'measure': ['statistics_600',
             'collect_600',
             'inactive_no_lock_write',
             'deadline_false',
             'deadline_true',
             'counter_deltas',
             'interval_limit_20000',
             'menu_start_false',
             'menu_start_true',
             'menu_off_false',
             'menu_off_true',
             'dx9host_fallback',
             'start_active_noop',
             'file_failure_logs_only',
             'file_path_resolution'],
 'hooks': ['admission-no-frame',
           'admission-pending-first',
           'admission-pending-throttled',
           'admission-pending-repeat-frame',
           'admission-pending-log-boundary',
           'admission-pending-priority',
           'admission-delayed-first',
           'admission-delayed-throttled',
           'admission-delayed-ineligible-usable',
           'admission-withheld-first',
           'admission-withheld-throttled',
           'admission-ready',
           'admission-eligible-no-fg',
           'admission-ineligible-fg',
           'admission-duplicate-reason-change',
           'admission-active-count',
           'measure-default-off-count',
           'cut-ready',
           'cut-ready-suppressed-log',
           'cut-late-fence',
           'cut-late-readback',
           'cut-producer-ready',
           'cut-producer-late',
           'cut-current-scene',
           'cut-foreign-scene',
           'cut-not-ordered',
           'cut-not-f5',
           'cut-unproven',
           'cut-active-ready',
           'cut-removed-fence',
           'stall-no-present',
           'stall-below-threshold',
           'stall-snapshot-onset',
           'stall-unavailable-onset',
           'stall-snapshot-held',
           'stall-unavailable-held',
           'stall-snapshot-recovered',
           'stall-unavailable-recovered',
           'stall-snapshot-second-onset',
           'stall-unavailable-second-onset',
           'stall-active-onset',
           'stall-recovery-without-onset'],
 'status': ['formatter:disabled',
            'formatter:motion_precedence',
            'formatter:mfg_snapshot_required',
            'formatter:initial_baseline',
            'formatter:interval_and_multiple_ticks',
            'formatter:raw_differences_not_normalized',
            'formatter:off_on_reset',
            'config:missing',
            'config:false',
            'config:true',
            'config:auto',
            'config:invalid',
            'config:uppercase',
            'config:roundtrip',
            'menu:overlay_disabled',
            'menu:overlay_after_line1',
            'menu:overlay_detailed',
            'menu:overlay_motion_snapshot',
            'menu:overlay_tick_reset',
            'menu:checkbox'],
 'colour': ['nr_colour_guard_tests',
            'nr_colour_palette_tests',
            'nr_resource_lifetime',
            'nr_chroma_fidelity114',
            'C4 zero-setting actual shader output byte-identical to baseline',
            'actual paired RGB / fixed nonlinear grade',
            'dominant sky/ground repeated minorities',
            '1001 immutable-reference pan frames',
            'automatic continuous-pan initialization',
            'black/loading/single-colour rejection',
            'automatic menu/world recovery and return',
            '30/60Hz and irregular transient acquisition; 240-to-30Hz burst',
            'time-trajectory sampling agreement and explicit manual tone',
            'SDR-HDR-SDR CPU epoch and shader reacquisition',
            'source illumination/exposure and coloured light',
            'within-bin variance counterexample',
            'epoch recreation and optional recapture',
            'admission-zero unchanged image and state',
            'RGBA16F exhaustive 8/10-bit roundtrip',
            'manual lock never learns without explicit capture',
            'manual lock survives long incompatible scene and rejects invalid recapture',
            'manual 2-stop correction versus 0.25-stop cap',
            'manual recapture and model/context epoch invalidation',
            'C4 zero-setting repeat bit equality',
            'C4 full source chromaticity and corrected NR luminance',
            'C4 half-fidelity linear midpoint',
            'C4 gamut-bound luminance preservation',
            'C4 black source exact bypass',
            'C4 black NR exact bypass',
            'C4 admission-zero exact image and state bypass',
            'C4 production constant layout 36 bytes, fidelity offset 32, nine root constants, disabled '
            'shader branch'],
 'config': ['config:missing',
            'config:low',
            'config:high',
            'config:zero',
            'config:one',
            'config:half',
            'config:nan',
            'config:inf',
            'config:negative-inf',
            'config:invalid',
            'config:overflow',
            'config:roundtrip',
            'config:parsed-nan',
            'config:parsed-inf',
            'config:parsed-negative-inf',
            'config:parsed-low',
            'config:parsed-high',
            'config:parsed-half',
            'dx12:layout',
            'dx12:root',
            'dx12:upload',
            'dx12:default',
            'dx12:zero',
            'dx12:one',
            'dx12:half',
            'dx12:quarter',
            'dx12:low',
            'dx12:high',
            'dx12:nan',
            'dx12:inf',
            'dx12:negative-inf']}

SOURCE_PATHS = {'present': ['OptiScaler/Config.cpp',
             'OptiScaler/Config.h',
             'OptiScaler/diagnostics/HostProgress.h',
             'OptiScaler/dlssnr/amd/MotionEvidence.h',
             'OptiScaler/dlssnr/amd/PresentExperimental.h',
             'OptiScaler/telemetry/FramePacing.h',
             'OptiScaler/telemetry/FrameProvenance.h',
             'OptiScaler/telemetry/NrContinuity.h'],
 'measure': ['OptiScaler/Config.h',
             'OptiScaler/LogFilePath.h',
             'OptiScaler/Logger.cpp',
             'OptiScaler/State.h',
             'OptiScaler/menu/MfgTelemetryMenu.h',
             'OptiScaler/telemetry/LemmylevniMeasure.cpp',
             'OptiScaler/telemetry/LemmylevniMeasure.h',
             'OptiScaler/telemetry/MfgTelemetry.h',
             'tests/measure114.cpp.in',
             'tests/test_measure114.py'],
 'hooks': ['OptiScaler/diagnostics/TrySnapshot.h',
           'OptiScaler/dlssnr/amd/LegacyGuideSafety.h',
           'OptiScaler/dlssnr/amd/PresentExperimental.h',
           'OptiScaler/dlssnr/backend/LegacyFrameHistory.h',
           'OptiScaler/framegen/lifecycle/FrameBundle.h',
           'OptiScaler/menu/LemmylevniStall.h',
           'OptiScaler/telemetry/LemmylevniMeasure.h'],
 'status': ['OptiScaler/Config.cpp',
            'OptiScaler/Config.h',
            'OptiScaler/dlssnr/amd/LegacyGuideSafety.h',
            'OptiScaler/dlssnr/backend/LegacyFrameHistory.h',
            'OptiScaler/framegen/lifecycle/FrameBundle.h',
            'OptiScaler/menu/LemmylevniStatusLine.h',
            'OptiScaler/menu/menu_common.cpp',
            'OptiScaler/telemetry/LemmylevniMeasure.h',
            'external/simpleini/SimpleIni.h'],
 'colour': ['OptiScaler/Config.cpp',
            'OptiScaler/Config.h',
            'OptiScaler/OptiScaler.vcxproj',
            'OptiScaler/dlssnr/DlssNr_Menu.cpp',
            'OptiScaler/dlssnr/amd/NrColourGuard.hlsl',
            'OptiScaler/dlssnr/amd/NrColourGuardApplyShader.h',
            'OptiScaler/dlssnr/amd/NrColourGuardCore.h',
            'OptiScaler/dlssnr/amd/NrColourGuardDx12.h',
            'OptiScaler/dlssnr/amd/NrColourGuardPalette.h',
            'OptiScaler/dlssnr/amd/NrColourGuardReduceShader.h',
            'OptiScaler/dlssnr/amd/NrColourGuardState.h',
            'OptiScaler/dlssnr/amd/NrColourGuardTilesShader.h',
            'OptiScaler/dlssnr/amd/PresentExperimental.h',
            'OptiScaler/dlssnr/backend/LmxxfBackend.cpp',
            'OptiScaler/dlssnr/backend/LmxxfBackend.h',
            'OptiScaler/dlssnr/backend/MochizukiAppearanceKeys.inc',
            'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiColourActivity.h',
            'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiInfoBytes.h',
            'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h',
            'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h',
            'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp',
            'packaging/h025/rebuild/build-optiscaler-cross.py',
            'tests/frame_admission_140_present.h',
            'tests/nr_chroma_fidelity114.cpp',
            'tests/nr_colour_guard_tests.cpp',
            'tests/nr_colour_guard_vulkan.cpp',
            'tests/nr_colour_palette_tests.cpp',
            'tests/present_source_detail.cpp.in',
            'tools/build-nr-colour-guard-shader.py',
            'tools/test-nr-colour-guard.py'],
 'config': ['OptiScaler/Config.cpp', 'OptiScaler/Config.h', 'OptiScaler/dlssnr/amd/NrColourGuardDx12.h'],
 'version': ['OptiScaler/resource.h', 'tools/pe_version.py', 'tools/pe-version-resource.rc.in']}

BASELINE_SOURCE_SHA256 = {'OptiScaler/dlssnr/amd/PresentExperimental.h': '97298ceb3f24c0db7bfdfc95fe2acc52ee9ade97030c37fe98cb85588ffae343',
 'OptiScaler/Config.h': 'a204b0bcc72ae06e566a6159610edf4f831f8437948f9b622e3c673df9efd3f6',
 'OptiScaler/Config.cpp': '1717398b5892fb107ba55ddeac2812402d63c13fcf745dab07ec4f5d3db47f9c',
 'OptiScaler/telemetry/NrContinuity.h': '37d47c14e64748739b55f51eeb7520f379c5d55a6daa8bf21de5cba486dd0495',
 'OptiScaler/telemetry/FramePacing.h': 'e6dfee3ba22a385b4e727064c82c55f77363ad2a10f1722b18b055c4e41f0977',
 'OptiScaler/telemetry/FrameProvenance.h': '4297594ee44e1f8d7b6d2a9df18d569f7ef474c650bc26711621a5b57be09e3b',
 'OptiScaler/dlssnr/amd/MotionEvidence.h': '2ffe289df14642b92c2d8064aa72c5cd471853d4de8b7020ea70f34cc07b5aaa',
 'OptiScaler/diagnostics/HostProgress.h': '36457cfec3f39a73c7565f07093bad93a15fd56e441fa1709c86b9782f563580'}

COMMAND_NAMES = {'measure': ['declaration-only-syntax',
             'actual-measure-compile',
             'imgui-compile',
             'imgui_draw-compile',
             'imgui_tables-compile',
             'imgui_widgets-compile',
             'actual-measure-link',
             'statistics_600',
             'collect_600',
             'inactive_no_lock_write',
             'deadline_false',
             'deadline_true',
             'counter_deltas',
             'interval_limit_20000',
             'menu_start_false',
             'menu_start_true',
             'menu_off_false',
             'menu_off_true',
             'dx9host_fallback',
             'start_active_noop',
             'file_failure_logs_only',
             'file_path_resolution'],
 'colour': ['shader-closure',
            'compile-nr_colour_guard_tests',
            'nr_colour_guard_tests',
            'compile-nr_colour_palette_tests',
            'nr_colour_palette_tests',
            'compile-nr_resource_lifetime',
            'nr_resource_lifetime',
            'compile-nr_chroma_fidelity114',
            'nr_chroma_fidelity114',
            'spirv-Tiles',
            'spirv-Reduce',
            'spirv-Apply',
            'compile-vulkan',
            'software-vulkan',
            'compile-chroma-constants',
            'chroma-constants']}

STATUS_FRAGMENTS = ['config.OPTIONAL',
 'config.DECLARATION',
 'config.READ',
 'config.SAVE',
 'config.GET_BOOL',
 'config.READ_STRING',
 'config.READ_BOOL',
 'menu.OPTIONAL',
 'menu.DECLARATION',
 'menu.LEGACY_DECLARATION',
 'menu.OVERLAY',
 'menu.CHECKBOX']

VERSION_CASES = ['test_pe32_and_pe32plus_versions',
 'test_wrong_fixed_or_string_version_is_rejected',
 'test_msvc_resource_padding_is_accepted',
 'test_malformed_resource_cannot_be_accepted_by_string_search',
 'test_resource_generation_records_every_version_input',
 'test_menu_log_and_upstream_version_use_actual_header',
 'test_build_recipes_remain_valid_python']


def verified_input(ref):
    source = Path(ref.get('source', ''))
    require(source.is_absolute() and source.is_file() and not source.is_symlink(),
            'Terminal evidence must name an existing absolute regular file')
    require(re.fullmatch('[0-9a-f]{64}', str(ref.get('sha256', ''))) is not None
            and sha(source) == ref['sha256'], 'Terminal evidence hash differs: ' + str(source))
    return source


def terminal_items(terminal, repo, revision):
    require(terminal.get('schema') == 1 and not terminal.get('template_only'),
            'A completed terminal input is required; a seed is not evidence')
    items = terminal.get('items', [])
    require([x.get('id') for x in items] == ITEMS, 'Exactly ordered C1..C4 terminal decisions required')
    repo = Path(repo).resolve()
    for item in items:
        name = EV.validate_decision(item)
        require(subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor',
                                item['decision_commit'], revision], capture_output=True).returncode == 0,
                'Decision is not a final-source ancestor: ' + name)
        refs = item.get('evidence', [])
        require(isinstance(refs, list) and refs, 'Missing actual historical evidence: ' + name)
        paths = []
        for ref in refs:
            source = verified_input(ref)
            require(source.resolve().is_relative_to(repo), 'Historical input is outside committed source')
            relative = source.resolve().relative_to(repo).as_posix()
            require(relative.startswith(EV.HISTORY_ROOTS[name]), 'Historical evidence belongs to another decision: ' + name)
            require(EV.committed_hash(repo, item['decision_commit'], relative) == ref['sha256'],
                    'Historical evidence differs from its actual decision commit: ' + relative)
            paths.append(relative)
        require(len(paths) == len(set(paths)), 'Duplicate historical source paths: ' + name)
        EV.require_history_inventory(item, paths)
    return items


def test_specs(items):
    require([item.get('id') for item in items] == ITEMS, 'Exactly C1-C4 required for final regressions')
    for item in items:
        EV.validate_decision(item)
    rows = [
        ('C1', 'present-cap', 'tests/test_nr_present_cap114.py', 'present', 12),
        ('C2', 'measure', 'tests/test_measure114.py', 'measure', 15),
        ('C2', 'hooks', 'tests/test_measure_hooks114.py', 'hooks', 42),
        ('C3', 'status-line', 'tests/test_status_line114.py', 'status', 20),
        ('C4', 'colour', 'tools/test-nr-colour-guard.py', 'colour', 31),
        ('C4', 'config', 'tests/test_nr_chroma_config114.py', 'config', 31),
        ('D', 'version', 'tests/test_release_version114.py', 'version', 7),
    ]
    return [dict(item=item, name=name, script=script, format=format_, expected_cases=count,
                 result_filename='result.json' if format_ == 'status' else 'results.json')
            for item, name, script, format_, count in rows]


def command_for(spec, repo, out, args=None, python_executable=None):
    command = [python_executable or sys.executable, '-B', str(repo / spec['script'])]
    if spec['format'] != 'colour':
        command += ['--repo', str(repo)]
    command += ['--out', str(out / 'runs' / (spec['item'] + '-' + spec['name']))]
    if spec['format'] == 'present':
        command += ['--baseline-ref', EV.BASE_REVISION]
    if spec['format'] == 'colour':
        require(args is not None and args.dxc and args.icd, 'Explicit DXC and software Vulkan ICD required')
        command += ['--dxc', str(args.dxc), '--icd', str(args.icd),
                    '--baseline-chroma-zero', str(out / 'inputs/chroma-zero-baseline.bin')]
    return command


def materialize(items, repo, out):
    results = []
    for item in items:
        target = out / 'history' / item['id'];target.mkdir(parents=True)
        result = {key: item[key] for key in ('id', 'status', 'acceptance_scope', 'limitations', 'why',
                                           'summary_tr', 'acceptance_attempts', 'decision_commit')}
        result['evidence'] = []
        for index, ref in enumerate(item['evidence'], 1):
            source = verified_input(ref)
            relative = source.resolve().relative_to(Path(repo).resolve()).as_posix()
            require(relative.startswith(EV.HISTORY_ROOTS[item['id']])
                    and EV.committed_hash(repo, item['decision_commit'], relative) == ref['sha256'],
                    'Historical source binding changed before copy')
            destination = target / (f'{index:03d}-' + source.name)
            shutil.copyfile(source, destination)
            require(sha(destination) == ref['sha256'], 'Historical evidence copy differs')
            result['evidence'].append({'path': destination.relative_to(out).as_posix(), 'sha256': sha(destination),
                                      'source_path': relative, 'source_revision': item['decision_commit']})
        results.append(result)
    return results


def artifact_paths(run_dir):
    # Retain result bytes, all command logs, extracted code, summaries and shader
    # readbacks. Large compiler objects/test executables are not release payload.
    suffixes = {'.json', '.log', '.bin', '.txt', '.stdout', '.stderr', '.cpp', '.h', '.d', '.spv', '.dxil'}
    paths = []
    for path in sorted(Path(run_dir).rglob('*')):
        require(not path.is_symlink(), 'Linked final-test artifact: ' + str(path))
        if path.is_file() and path.suffix in suffixes:
            paths.append(path)
    return paths


def local_file(run_dir, value, digest=None, original_run_dir=None):
    original = original_run_dir if original_run_dir is not None else Path(run_dir).resolve()
    return EV.relocated_file(run_dir, original, value, digest)


def successful_command(row):
    require(isinstance(row, dict) and isinstance(row.get('command'), list) and row['command']
            and all(isinstance(x, str) and x for x in row['command'])
            and type(row.get('exit_code')) is int and row['exit_code'] == 0,
            'Actual test compile/execution command failed or missing')


def source_binding(format_, result, snapshot):
    source = result.get('source_sha256') if format_ != 'present' else result.get('builds', {}).get('current', {}).get('source_sha256')
    require(isinstance(source, dict) and set(source) == set(SOURCE_PATHS[format_])
            and all(re.fullmatch('[0-9a-f]{64}', str(value)) for value in source.values()),
            'Complete actual test source hash inventory required')
    if snapshot is not None:
        require(all(snapshot['files'].get(name) == value for name, value in source.items()),
                'Actual test source differs from the frozen final snapshot')
        revision_key = {'hooks': 'source_commit', 'status': 'head', 'colour': 'source_revision'}.get(format_)
        if revision_key:
            require(result.get(revision_key) == snapshot['revision'], 'Actual test source commit differs')
        test_hashes = result.get('test_sha256', {})
        for name, digest in test_hashes.items():
            relative = 'tests/' + name if format_ == 'hooks' else name
            require(snapshot['files'].get(relative) == digest, 'Actual test entry/template hash differs')


def case_id(row):
    value = row.get('case', row.get('name'))
    return row['group'] + ':' + value if 'group' in row and isinstance(value, str) else value


def parity_inventory():
    rows = []
    for budget in (-1, *range(17)):
        for flow in (0, 1):
            for main, post, elapsed in ((300, -1, 0), (80, 150, 5)):
                rows.append(('fg-unchanged', ['trace', 1, budget, 100, main, post, elapsed, flow, 1]))
    for budget in range(17):
        for main, post, elapsed in ((300, -1, 0), (80, 150, 5), (0, 0, 0)):
            rows.append(('optin-unchanged', ['trace', 0, budget, 100, main, post, elapsed, 0, 0]))
    for main, post in ((300, -1), (9000, -1), (80, 150)):
        rows.append(('cap4000-parity', ['trace', 0, -1, 4000, main, post, 0, 0, 0]))
    return rows


def validate_test_result(spec, run_dir, log, snapshot=None, original_run_dir=None):
    run_dir, log = Path(run_dir), Path(log)
    original_run_dir = EV.absolute_identity(str(original_run_dir if original_run_dir is not None else run_dir.resolve()),
                                            'original test run directory')
    artifact = lambda value, digest=None: local_file(run_dir, value, digest, original_run_dir)
    format_ = spec['format']
    result_path = run_dir / ('result.json' if format_ == 'status' else 'results.json')
    require(result_path.is_file() and not result_path.is_symlink(), 'No actual test result: ' + spec['name'])
    result = read(result_path)
    require(result.get('passed') is True, 'Actual test result failed')
    if format_ not in ('colour', 'version'):
        require(result.get('source_unchanged') is True, 'Actual test source changed')
    source_binding(format_, result, snapshot)
    metrics = {'cases': spec['expected_cases'], 'passed_cases': spec['expected_cases'], 'result_sha256': sha(result_path)}
    if format_ == 'version':
        require(result.get('tests') == 7 and all(result.get(key) == 0 for key in ('failures', 'errors', 'skipped'))
                and result.get('product_roles_built') is False, 'Seven complete CPU version cases required')
        text = artifact('tests.log').read_text()
        require(re.search(r'^Ran 7 tests in .+$', text, re.M) and re.search(r'^OK$', text, re.M)
                and not re.search(r'\b(?:FAILED|skipped|expected failure)\b', text), 'Actual version unittest log differs')
        for name in VERSION_CASES:
            require(re.search(r'^' + re.escape(name) + r' \([^\n]+\) \.\.\. ok$', text, re.M),
                    'Actual version case missing: ' + name)
        for name in ('display-compile.log', 'display-run.log', 'display-command.json'):
            artifact(name)
        return metrics
    rows = result.get('test_cases') if format_ == 'colour' else result.get('executed' if format_ == 'status' else 'cases')
    observed_ids = rows if format_ == 'colour' else [case_id(row) for row in rows] if isinstance(rows, list) else None
    require(observed_ids == CASE_IDS[format_] and len(rows) == spec['expected_cases'], 'Exact actual test case inventory differs')
    if format_ != 'colour':
        require(all(row.get('passed') is True and type(row.get('exit_code')) is int and row['exit_code'] == 0 for row in rows),
                'Actual test case failed or did not execute')
    if format_ == 'present':
        require(result.get('baseline_ref') == EV.BASE_REVISION, 'C1 exact 1.1.3 parity baseline differs')
        require(set(result.get('builds', {})) == {'current', 'baseline'}, 'Both actual C1 builds required')
        for name, build in result['builds'].items():
            successful_command(build);artifact(build.get('log', ''))
        require(result['builds']['baseline'].get('source_sha256') == BASELINE_SOURCE_SHA256,
                'C1 baseline production fragment bytes differ')
        comparisons = result.get('comparisons', [])
        require([(row.get('group'), row.get('arguments')) for row in comparisons] == parity_inventory(),
                'All 126 exact C1 parity inputs required')
        for row in comparisons:
            left, right = row.get('current', {}), row.get('baseline', {})
            require(row.get('passed') is True and type(left.get('exit_code')) is int and left['exit_code'] == 0
                    and type(right.get('exit_code')) is int and right['exit_code'] == 0
                    and isinstance(left.get('observed'), dict) and left['observed'] == right.get('observed'),
                    'C1 actual baseline observations differ')
        require(result.get('cases_passed') == 12 and result.get('cases_failed') == 0
                and result.get('comparisons_passed') == 126 and result.get('comparisons_failed') == 0,
                'C1 complete success totals differ')
        metrics['parity_comparisons'] = 126
    elif format_ == 'measure':
        require(result.get('actual_cpp_present') is True and result.get('boundary_algorithms_reimplemented') is False
                and result.get('expected_cases') == CASE_IDS[format_]
                and result.get('cases_passed') == 15 and result.get('cases_failed') == result.get('cases_not_executed') == 0,
                'Actual C2 Measure coverage incomplete')
        commands = result.get('commands', [])
        require([row.get('name') for row in commands] == COMMAND_NAMES['measure'], 'Actual Measure command inventory differs')
        for command in commands:
            successful_command(command);artifact(command.get('log', ''), command.get('log_sha256'))
        require(result.get('declaration_only_syntax', {}).get('exit_code') == 0
                and result['declaration_only_syntax'].get('behavioral_acceptance') is False,
                'Declaration-only check is not behavioral acceptance')
        require(bool(result.get('fixture_sha256')), 'Actual generated Measure fixtures missing')
        for name, digest in result['fixture_sha256'].items():artifact(name, digest)
    elif format_ == 'hooks':
        require(result.get('expected_cases') == result.get('passed_cases') == 42 and result.get('failed_cases') == 0,
                'Actual C2 counter-hook coverage incomplete')
        successful_command(result.get('build'))
        artifact('build.stdout');artifact('build.stderr')
        for row in rows:
            require(row.get('legacy_behavior_passed') is True and row.get('errors') == [], 'Actual legacy behavior/hook assertion failed')
            artifact(row['name'] + '.stdout');artifact(row['name'] + '.stderr')
        for key, name in [('cut_block', 'cut-block.cpp'), ('stall_watch', 'stall-watch.cpp'), ('compiled_unit', 'measure_hooks114.cpp')]:
            path = artifact(name)
            # The cut fragment alone is saved with one additional trailing newline.
            data = path.read_bytes()[:-1] if key == 'cut_block' else path.read_bytes()
            require(hashlib.sha256(data).hexdigest() == result.get('extraction_sha256', {}).get(key), 'Actual hook extraction hash differs')
    elif format_ == 'status':
        require(result.get('actual_production') is True and result.get('cases_expected') == result.get('passed_cases') == 20
                and result.get('errors') == [] and set(result.get('compiles', {})) == {'formatter', 'config', 'menu'},
                'Actual C3 production units/coverage incomplete')
        for command in [result.get('declaration_only_syntax'), *result['compiles'].values(), *rows]:
            successful_command(command);artifact(command.get('log', ''), command.get('log_sha256'))
        require(set(result.get('fragments', {})) == set(STATUS_FRAGMENTS), 'Actual C3 extraction inventory differs')
        for fragment in result['fragments'].values():artifact(fragment.get('path', ''), fragment.get('sha256'))
    elif format_ == 'colour':
        require(result.get('software_vulkan_executed') is True, 'Actual compiled shader did not execute on software Vulkan')
        baseline = result.get('chroma_zero_baseline', {})
        require(baseline.get('equal') is True and baseline.get('sha256') == baseline.get('actual_sha256') == EV.CHROMA_ZERO_SHA256
                and baseline.get('bytes') == EV.CHROMA_ZERO_BYTES, 'Actual pinned baseline byte comparison required')
        output = artifact('chroma-zero.bin', EV.CHROMA_ZERO_SHA256)
        require(output.stat().st_size == EV.CHROMA_ZERO_BYTES, 'Actual zero readback size differs')
        original_input = original_run_dir.parent.parent / 'inputs/chroma-zero-baseline.bin'
        require(EV.absolute_identity(baseline.get('path'), 'original shader baseline') == original_input,
                'Actual shader baseline path differs from the recorded input')
        baseline_path = EV.relocated_file(run_dir.parent.parent / 'inputs', original_input.parent,
                                          baseline['path'], EV.CHROMA_ZERO_SHA256)
        require(baseline_path.stat().st_size == EV.CHROMA_ZERO_BYTES and output.read_bytes() == baseline_path.read_bytes(),
                'Actual shader baseline differs from the copied pinned file')
        commands = result.get('commands', [])
        require([row.get('name') for row in commands] == COMMAND_NAMES['colour'], 'Actual shader command inventory differs')
        for command in commands:
            successful_command(command);artifact(command['name'] + '.log')
        require(result.get('metrics', {}).get('chroma114_cases') == 7, 'Seven actual shader chroma scenarios required')
    elif format_ == 'config':
        require(result.get('schema_status') == 'GREEN' and result.get('schema')
                and all(value is True for value in result['schema'].values())
                and result.get('cases_passed') == 31 and result.get('cases_failed') == result.get('cases_not_executed') == 0
                and set(result.get('builds', {})) == {'config', 'dx12'}, 'Actual C4 Config/root-constant coverage incomplete')
        for build in result['builds'].values():
            successful_command(build);artifact(build.get('log', ''))
    else:
        raise RuntimeError('Unknown final test result format')
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--terminal', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--dxc', type=Path, required=True)
    parser.add_argument('--icd', type=Path, required=True)
    parser.add_argument('--baseline-chroma-zero', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    repo, out, terminal_path = args.repo.resolve(), args.out.resolve(), args.terminal.resolve()
    args.dxc, args.icd = args.dxc.resolve(), args.icd.resolve()
    terminal = read(terminal_path)
    specs = test_specs(terminal.get('items', []))
    if not args.execute:
        print(json.dumps(dict(plan_only=True, product_builds=0, final_tests_executed=False,
              expected_commands=7, expected_cases=158, expected_parity_comparisons=126,
              commands=[dict(item=s['item'], name=s['name'], command=command_for(s, repo, out, args),
                             expected_cases=s['expected_cases']) for s in specs]), ensure_ascii=False, indent=2))
        return 0
    require(not out.exists() and not out.is_relative_to(repo) and not repo.is_relative_to(out),
            'Use a fresh evidence directory outside source')
    before, tree = EV.frozen_source(repo, args.revision)
    EV.release_version(repo, load('v114_final_item_versions', repo / 'tools/pe_version.py'))
    items = terminal_items(terminal, repo, args.revision)
    for spec in specs:
        require(spec['script'] in before['files'], 'Test entrypoint is not committed: ' + spec['script'])
    baseline = args.baseline_chroma_zero.resolve()
    require(baseline.is_file() and not baseline.is_symlink() and sha(baseline) == EV.CHROMA_ZERO_SHA256
            and baseline.stat().st_size == EV.CHROMA_ZERO_BYTES, 'Exact actual C4 baseline readback required')
    tool_inputs = {}
    for name, path in [('dxc', args.dxc), ('icd', args.icd)]:
        require(path.is_file() and not path.is_symlink(), 'Actual shader tool input missing: ' + name)
        tool_inputs[name] = dict(path=str(path), sha256=sha(path), bytes=path.stat().st_size)
    out.mkdir(parents=True);(out / 'inputs').mkdir()
    baseline_copy = out / 'inputs/chroma-zero-baseline.bin';shutil.copyfile(baseline, baseline_copy)
    require(sha(baseline_copy) == EV.CHROMA_ZERO_SHA256, 'Pinned baseline copy differs')
    write(out / 'source-manifest.json', before)
    shutil.copyfile(terminal_path, out / 'terminal-input.json')
    require(sha(terminal_path) == sha(out / 'terminal-input.json'), 'Terminal input changed while copying')
    historical = materialize(items, repo, out)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', ASAN_OPTIONS='detect_leaks=0', LSAN_OPTIONS='detect_leaks=0')
    rows = [];start, stamp = time.monotonic(), utc()
    for spec in specs:
        label = spec['item'] + '-' + spec['name'];log = out / (label + '.log')
        command = command_for(spec, repo, out, args)
        require(git(repo, 'rev-parse', 'HEAD').decode().strip() == args.revision
                and not git(repo, 'status', '--porcelain=v1', '--untracked-files=all'), 'Source changed before ' + label)
        began, started = time.monotonic(), utc()
        print(json.dumps(dict(event='start', item=spec['item'], name=spec['name']), ensure_ascii=False), flush=True)
        with log.open('wb') as stream:
            process = subprocess.Popen(command, cwd=repo, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=900)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL);process.wait();code = 124
                stream.write(b'\nFinal item test exceeded 900 seconds.\n')
        run_dir = out / 'runs' / label
        row = dict(item=spec['item'], name=spec['name'], command=command, cwd=str(repo),
                   source_revision=args.revision, source_tree=tree, started_utc=started, finished_utc=utc(),
                   exit_code=code, log=log.name, log_sha256=sha(log), seconds=round(time.monotonic()-began, 3),
                   script_sha256=before['files'][spec['script']], expected_cases=spec['expected_cases'])
        try:
            require(code == 0, 'Actual final test process failed')
            row.update(validate_test_result(spec, run_dir, log, before));row['passed'] = True
        except (RuntimeError, ValueError, KeyError, TypeError, OSError) as error:
            row['passed'] = False;row['validation_error'] = str(error)
        row['artifacts'] = [{'path': path.relative_to(out).as_posix(), 'sha256': sha(path)} for path in artifact_paths(run_dir)]
        write(out / (label + '.receipt.json'), row);rows.append(row)
        print(json.dumps(dict(event='complete', item=spec['item'], name=spec['name'],
                              exit_code=code, passed=row['passed'], error=row.get('validation_error'))), flush=True)
    identity = load('v114_final_item_identity', repo / 'packaging/h025/rebuild/source_identity.py')
    after = identity.source_snapshot(repo)
    clean_after = not git(repo, 'status', '--porcelain=v1', '--untracked-files=all')
    unchanged = before == after and clean_after
    write(out / 'source-manifest-after.json', after)
    after_tools = {}
    for name, record in tool_inputs.items():
        path = Path(record['path'])
        after_tools[name] = (dict(path=record['path'], sha256=sha(path), bytes=path.stat().st_size)
                             if path.is_file() and not path.is_symlink() else None)
    tools_unchanged = after_tools == tool_inputs
    write(out / 'tool-identities.json', {'before': tool_inputs, 'after': after_tools, 'unchanged': tools_unchanged})
    inputs = {name: {'path': name, 'sha256': sha(out / name)}
              for name in ('source-manifest.json', 'source-manifest-after.json', 'terminal-input.json', 'tool-identities.json')}
    report = dict(schema=1, source_revision=args.revision, source_tree=tree,
                  execution_root=str(out), source_root=str(repo), python_executable=sys.executable,
                  source_unchanged=unchanged, source_clean_before=True, source_clean_after=clean_after,
                  source_manifest_sha256=EV.snapshot_digest(before), source_manifest_sha256_after=EV.snapshot_digest(after),
                  items=historical, final_commands=rows, tool_inputs=tool_inputs, input_evidence=inputs,
                  chroma_zero_baseline={'path': baseline_copy.relative_to(out).as_posix(), 'sha256': sha(baseline_copy),
                                        'bytes': baseline_copy.stat().st_size, 'original_path': str(baseline)},
                  passed=unchanged and tools_unchanged and len(rows)==7 and all(row['passed'] for row in rows),
                  command_count=len(rows), passed_commands=sum(row['passed'] for row in rows),
                  failed_commands=sum(not row['passed'] for row in rows),
                  validated_passed_cases=sum(row.get('passed_cases', 0) for row in rows),
                  validated_parity_comparisons=sum(row.get('parity_comparisons', 0) for row in rows),
                  started_utc=stamp, finished_utc=utc(), seconds=round(time.monotonic()-start, 3),
                  fixture=False, windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  source_acceptance_is_complete=True,
                  scope='Fresh C1-C4 and version regressions, separate from their immutable historical acceptance attempts; CPU fixtures and actual shader on software Vulkan only.',
                  orchestration=dict(path=str(Path(__file__).resolve()), sha256=sha(__file__), terminal_sha256=sha(out / 'terminal-input.json')))
    destination = out / 'results.json';write(destination, report)
    if report['passed']:
        try:
            _, _, aggregate = EV.validate_items(destination, before, tree, repo)
            report['aggregate'] = aggregate
        except (RuntimeError, ValueError, KeyError, TypeError, OSError) as error:
            report['passed'] = False;report['validation_error'] = str(error)
        write(destination, report)
    print(json.dumps({key:report.get(key) for key in ('passed', 'command_count', 'passed_commands', 'failed_commands',
          'validated_passed_cases', 'validated_parity_comparisons', 'source_unchanged', 'validation_error')}, ensure_ascii=False), flush=True)
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
