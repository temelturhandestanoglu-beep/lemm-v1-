#!/usr/bin/env python3
"""Explicit release test entry points; CLI fixtures are not unittest modules."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--version', choices=('1.5.5', '1.5.6', '1.5.7', '1.5.8'), default='1.5.5')
    parser.add_argument('--interleaved-shaders', type=Path,
                        help='Unchanged production shaders from the verified installed baseline')
    parser.add_argument('--baseline-156', type=Path,
                        help='Verified extracted 1.5.6 package for helper-provenance regression checks')
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=ROOT).returncode:
        raise RuntimeError('Tracked source is dirty; refusing commit-attributed test evidence')
    report = dict(schema=1, version=args.version, source_revision=revision, passed=False,
                  scope='CPU production-body and helper tests; no physical GPU or game execution.',
                  gpu_executed=False, windows_gpu_verified=False, fps_gain_verified=False, cases=[])
    env = dict(os.environ, ASAN_OPTIONS='detect_leaks=0', POWERSHELL_TELEMETRY_OPTOUT='1')
    if args.baseline_156:
        env['LEMMYLEVNI_BASE156'] = str(args.baseline_156.resolve())
    report['leak_sanitizer_enabled'] = False

    def run(name, command, *, expected_exit=0, required_output=()):
        started = time.monotonic()
        proc = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = args.out / (name + '.log')
        log.write_bytes(proc.stdout)
        decoded = proc.stdout.decode('utf-8', errors='replace')
        row = dict(name=name, command=list(map(str, command)),
                   passed=proc.returncode == expected_exit and all(s in decoded for s in required_output),
                   expected_exit=expected_exit, negative_control=expected_exit != 0,
                   exit_code=proc.returncode, seconds=round(time.monotonic()-started, 3),
                   log=log.name, log_sha256=hashlib.sha256(proc.stdout).hexdigest())
        report['cases'].append(row)
        print(name, 'PASS' if row['passed'] else 'FAIL', flush=True)
        return row['passed']

    includes = ['.', 'external/vulkan/include', 'third_party/mochizuki/windows/src/core',
                'OptiScaler/dlssnr/backend', 'OptiScaler/dlssnr/backend/mochizuki_runtime', 'OptiScaler']
    for name in ['lemmylevni_page_reset', 'lemmylevni_settings_store', 'nr_fast_single_140',
                 'mochizuki_named_profiles', 'mochizuki_profile_transaction', 'nr_optimized_baseline136',
                 'nr_replay_pass_policy155', 'nr_capture_contract_tests', 'nr_colour_guard_tests',
                 'nr_interleaved_status_155', 'nr_continuity']:
        binary = args.out / name
        if run(name + '-compile', ['g++', '-std=c++20', '-pthread', *['-I' + i for i in includes],
                                  str(ROOT / 'tests' / (name + '.cpp')), '-o', str(binary)]):
            run(name, [str(binary)])
    plain = ['xefg_upscaler_projection_145', 'pre_sr_parkable_147', 'pre_sr_recycle_reentry_145',
             'test_nr_reference_155', 'nr_capture_files_tests', 'replay_capability_139',
             'test_mochizuki_fast_admission', 'test_mochizuki_fast_status',
             'pre_sr_admission_140', 'frame_admission_140', 'performance_140', 'test_fast_person_141',
             'x86_format_140', 'xefg_frame_admission_140', 'xefg_cut_ownership_140', 'nr_hud_evidence136',
             'test_nr_live_diagnostics', 'source_continuity_140']
    cli = ['test_mochizuki_depth_155', 'test_mochizuki_guides_155', 'test_lmxxf_own_submit',
           'test_present_guide_safety', 'test_present_submission_boundary', 'test_present_submission_lifetime',
           'test_depth_freshness_141', 'test_custom_fg_runtime', 'test_fg_menu_policy', 'test_anr_routes',
           'test_nr_frame_diagnostics', 'test_nr_source_detail_lifetime', 'test_fsr30_anr_adapter',
           'test_fsr4_anr_input', 'test_nr_completion_155', 'test_xefg_lifecycle_failures',
           'test_xefg_proxy_readiness', 'test_xefg_recovery_1472', 'test_ngx_bootstrap_payload',
           'test_streamline_init_lifecycle', 'test_host_fg_switch', 'test_nr_stage_timing_140']
    if args.version in ('1.5.7', '1.5.8'):
        cli += ['test_fg_history_157', 'test_fg_history_delivery_157', 'test_fg_history_hook_157', 'test_fg_inputs_157', 'test_fg_swapchain_reuse_157', 'test_fg_surface_resample_157', 'test_fg_scenes_157', 'test_legacy_mode_isolation', 'test_child_diagnostics']
        cli += ['test_factory_ownership_157', 'test_nr_producer_oom_157', 'test_installer_stability_157',
                'test_bridge_final_release_157']
        plain += ['xefg_cut_event_140']
    if args.version == '1.5.8':
        plain.extend(['test_fg_projection158', 'test_anr_tag_state158', 'test_fg_spacing158',
                      'test_xefg_pacing158', 'test_xefg_resume158', 'test_fg_hud_alpha158',
                      'test_fg_temporal_camera158', 'test_fg_motion_scale158',
                      'xefg_streamline_input_140', 'test_xefg_guides158',
                      'test_sl_camera158', 'test_xefg_wait_handoff158', 'test_fg_camera_pose158'])
    for name in plain:
        run(name, [sys.executable, '-B', str(ROOT / 'tests' / (name + '.py'))])
    for name in cli:
        run(name, [sys.executable, '-B', str(ROOT / 'tests' / (name + '.py')), '--out', str(args.out / name)])
    if args.version in ('1.5.7', '1.5.8'):
        run('fg-surface-candidate-rejected', [sys.executable, '-B', 'tests/test_fg_scenes_157.py',
            '--candidate', '--out', str(args.out / 'fg-surface-candidate-rejected')], expected_exit=1,
            required_output=('"mode": "candidate_strict"', '"cases": 26', '"regressions": 4'))
        run('fg-warp-oracle-portable', [sys.executable, '-B', 'tests/fg_surface_warp157/check_oracle.py'])
    run('nr-ui', [sys.executable, '-B', 'tools/test-h025-fast-ui.py', '--repo', str(ROOT),
                  '--out', str(args.out / 'nr-ui')])
    if args.interleaved_shaders:
        run('nr-interleaved-stage', [sys.executable, '-B', 'tests/test_nr_interleaved_stage_155.py',
             '--shaders', str(ROOT / 'Ek-Bilesenler/RenoDX'),
             '--shaders', str(args.interleaved_shaders.resolve()),
             '--out', str(args.out / 'nr-interleaved-stage')])
    run('nr_fast_single_contract_140', [sys.executable, '-B', 'tests/nr_fast_single_contract_140.py',
                                      str(args.out / 'nr_fast_single_contract_140')])
    for context in (False, True):
        name = 'legacy-fsr-sdk-context' if context else 'legacy-fsr-sdk-dispatch'
        run(name, [sys.executable, '-B', 'tools/test-fsr-sdk141.py', *(['--context'] if context else []),
                   '--out', str(args.out / name)])
    legacy = 'OptiScaler/upscalers/legacy_fsr/'
    for name, sources in [('policy', ['policy.cpp']), ('native_guard', ['policy.cpp', 'native_guard.cpp']),
                          ('adapter141', ['policy.cpp', 'adapter141.cpp'])]:
        binary = args.out / ('legacy_fsr_' + name)
        if run('legacy-fsr-' + name + '-compile', ['g++', '-std=c++20', '-Wall', '-Wextra', '-Wpedantic',
                '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-IOptiScaler',
                *[legacy + source for source in sources], 'tests/legacy_fsr/' + name + '_tests.cpp', '-o', str(binary)]):
            run('legacy-fsr-' + name, [str(binary)])
    for mutation, assertion in [('recursive-evaluate', 'recursive acquisition inside actually leased FinalImageFrameGen'),
                                ('wrong-owner-release', 'held && owner==id')]:
        run('xefg-ownership-negative-' + mutation,
            [sys.executable, '-B', 'tests/xefg_cut_ownership_140.py', '--mutation', mutation], expected_exit=1,
            required_output=('Assertion', assertion, 'failed', 'SIGABRT'))
    run('package-builder', [sys.executable, '-B', str(ROOT / 'packaging/v155/tests/test_builder.py')])
    run('patch-builder', [sys.executable, '-B', str(ROOT / 'packaging/v155patch/tests/test_builder.py')])
    if args.version in ('1.5.6', '1.5.7', '1.5.8'):
        run('full-package-156-builder', [sys.executable, '-B', str(ROOT / 'packaging/v156/tests/test_builder.py')])
    if args.version in ('1.5.7', '1.5.8'):
        run('full-package-157-builder', [sys.executable, '-B', str(ROOT / 'packaging/v157/test_builder.py')])
    pwsh = shutil.which('pwsh')
    if not pwsh:
        report['cases'].append(dict(name='prerequisite-policy', passed=False, error='pwsh unavailable'))
    else:
        run('prerequisite-policy', [pwsh, '-NoLogo', '-NoProfile', '-File', str(ROOT / 'packaging/v155/tests/prerequisite.Tests.ps1')])
        for name in ('anr-rollback', 'anr-settings'):
            run(name, [pwsh, '-NoLogo', '-NoProfile', '-File', str(ROOT / ('packaging/v155/tests/' + name + '.Tests.ps1'))])
        run('component-status', [sys.executable, '-B', str(ROOT / 'packaging/v155/tests/test_component_status.py')])
    end_revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    report['source_unchanged'] = (end_revision == revision and
        subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=ROOT).returncode == 0)
    report['passed'] = report['source_unchanged'] and all(r['passed'] for r in report['cases'])
    (args.out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
