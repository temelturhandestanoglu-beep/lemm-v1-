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
    parser.add_argument('--version', choices=('1.5.5', '1.5.6', '1.5.7', '1.5.8', '1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'), default='1.5.5')
    parser.add_argument('--interleaved-shaders', type=Path,
                        help='Unchanged production shaders from the verified installed baseline')
    parser.add_argument('--baseline-156', type=Path,
                        help='Verified extracted 1.5.6 package for helper-provenance regression checks')
    parser.add_argument('--extended', action='store_true',
                        help='Also run the maintained portable/graphics/lifetime regressions outside the release subset')
    parser.add_argument('--tools-root', type=Path, help='Pinned compiler and PowerShell directory for --extended')
    parser.add_argument('--runtime-shaders', type=Path, help='Verified runtime prep shader directory for --extended')
    parser.add_argument('--fast-single-glslang', type=Path,
                        help='Pinned glslang 16.5.0 compiler used by the Method4 shader manifest')
    args = parser.parse_args()
    if args.extended and (not args.tools_root or not args.runtime_shaders or not args.interleaved_shaders or not args.fast_single_glslang):
        parser.error('--extended requires --tools-root, --runtime-shaders, --interleaved-shaders and --fast-single-glslang')
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=ROOT).returncode:
        raise RuntimeError('Tracked source is dirty; refusing commit-attributed test evidence')
    report = dict(schema=1, version=args.version, source_revision=revision, passed=False,
                  scope='CPU production-body and helper tests; no physical GPU or game execution.',
                  gpu_executed=False, windows_gpu_verified=False, fps_gain_verified=False, cases=[], not_applicable=[])
    env = dict(os.environ, ASAN_OPTIONS='detect_leaks=0', POWERSHELL_TELEMETRY_OPTOUT='1')
    if args.baseline_156:
        env['LEMMYLEVNI_BASE156'] = str(args.baseline_156.resolve())
    if args.extended:
        toolroot = args.tools_root.resolve()
        pwsh_path = toolroot / 'pwsh-7.4.6/pwsh'
        dxc = toolroot / 'windows-cross/dxc/bin/dxc'
        glslang = toolroot / 'glslang/bin/glslangValidator'
        env.update(CROSS_TOOLS=str(toolroot / 'windows-cross'), H024_PWSH=str(pwsh_path),
                   ANR_PWSH=str(pwsh_path), STABILITY_PWSH=str(pwsh_path), TMPDIR='/tmp')
        env['PATH'] = os.pathsep.join([str(pwsh_path.parent), str(glslang.parent), env.get('PATH', '')])
        env['LD_LIBRARY_PATH'] = os.pathsep.join([str(dxc.parent.parent / 'lib'),
            str(toolroot / 'windows-cross/usr/lib'), env.get('LD_LIBRARY_PATH', '')])
        report['extended'] = True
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
    if args.version in ('1.5.7', '1.5.8', '1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        cli += ['test_fg_history_157', 'test_fg_history_delivery_157', 'test_fg_history_hook_157', 'test_fg_inputs_157', 'test_fg_swapchain_reuse_157', 'test_fg_surface_resample_157', 'test_fg_scenes_157', 'test_legacy_mode_isolation', 'test_child_diagnostics']
        cli += ['test_factory_ownership_157', 'test_nr_producer_oom_157', 'test_installer_stability_157',
                'test_bridge_final_release_157']
        plain += ['xefg_cut_event_140']
    if args.version in ('1.5.8', '1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        plain.extend(['test_fg_projection158', 'test_anr_tag_state158', 'test_fg_spacing158',
                      'test_xefg_pacing158', 'test_xefg_resume158', 'test_fg_hud_alpha158',
                      'test_fg_temporal_camera158', 'test_fg_motion_scale158',
                      'xefg_streamline_input_140', 'test_xefg_guides158',
                      'test_sl_camera158', 'test_xefg_wait_handoff158', 'test_fg_camera_pose158',
                      'test_fg_hud_lifetime158', 'test_anr_hud_tag158'])
    if args.version in ('1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        cli.append('test_bridge_anr_shortcut')
    if args.version in ('1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        plain += ['test_anr_camera159', 'test_anr_depth159', 'test_anr_tag_extent159',
                  'test_anr_resource_lifetime159', 'test_anr_vk_ngx_region159', 'test_anr_dispatch_token159',
                  'test_xefg_blocking_flags159', 'test_fg_source_timing159',
                  'test_fg_sc_recording159', 'test_rui_region159', 'test_rui_pipeline159']
    if args.version in ('1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        plain += ['test_anr_bridge_markers', 'test_dlssg_output_rate',
                  'test_xefg_host_session', 'test_bridge_msaa_depth',
                  'xell_checked_140', 'xefg_tv_cadence_140']
        cli += ['test_bridge_menu_mouse', 'test_overlay_1471', 'test_f5_guide_safety',
                'test_mochi_presented_telemetry', 'test_dynamic_mfg',
                'test_bridge_xell_sleep', 'test_anr_guide_hold', 'test_foveation_present',
                'test_f5_continuity']
    if args.version in ('1.6.2', '1.6.3'):
        plain += ['test_depth_crossing_recovery', 'test_release_source162',
                  'test_native_guides162_vulkan_evidence']
        cli += ['test_bridge_copy_162', 'test_bridge_deferred_162', 'test_bridge_recovery_162',
                'test_bridge_host_proxy_162', 'test_native_guides162', 'test_canvas_lifetime162',
                'test_frame_drop_trace', 'test_bridge_trace_162']
    if args.version == '1.6.3':
        plain += ['test_release_source163', 'test_f5_smooth_bytecode163']
        cli += ['test_dlssg_present_packets', 'test_dlssg_present_intervals', 'test_smooth_region163',
                'test_game_test_report']
    if args.extended:
        plain += ['d3d9_prefetch', 'd3d9_readback', 'nr_admission_snapshot', 'nr_layers_link136',
                  'nr_resource_mutations', 'nr_transient_images', 'nr_transient_lifecycle',
                  'nr_transient_route', 'nr_vram_replacement136', 'stage_routing_140',
                  'swapchain_hooks_140', 'swapchain_interfaces_140', 'swapchain_queue_idle_140',
                  'upstream_137', 'xefg_display_cadence_140', 'xefg_tv_owner_140',
                  'xefg_tv_policy_140', 'xefg_tv_present_140', 'xefg_tv_transitions_140',
                  'log_reconfigure', 'test_completion_evidence', 'test_fsr_admission_1472']
        # Historical installer contracts are reported separately when retired.
        # Missing implementation is not counted as a successful test.
        for name, source in [('test_anr_installer', 'packaging/anr147/installer.ps1'),
                             ('test_stability_installer_1472', 'packaging/stability1472/installer.ps1')]:
            if (ROOT / source).is_file():
                plain.append(name)
            else:
                report['not_applicable'].append(dict(name=name, missing_source=source,
                    reason='Retired installer contract has no implementation in this source tree.'))
        cli += ['test_appearance', 'test_child_mfg_evidence', 'test_crashsnap',
                'test_diagnostic_report', 'test_film_lut', 'test_logical_list_lifetime',
                'test_lut_looks', 'test_lut_submission', 'test_nr_source_detail',
                'test_present_source_detail', 'test_present_stabilizer_lifecycle',
                'test_residual_rejection', 'test_presentation_observer', 'test_proxy_resize_1472',
                'test_custom_fg_display_count']
    for name in plain:
        run(name, [sys.executable, '-B', str(ROOT / 'tests' / (name + '.py'))])
    for name in cli:
        extra = ['--mutations'] if name == 'test_canvas_lifetime162' else []
        run(name, [sys.executable, '-B', str(ROOT / 'tests' / (name + '.py')),
                   '--out', str(args.out / name), *extra])
    if args.version in ('1.6.2', '1.6.3'):
        binary = args.out / 'bridge-copy-policy-162'
        if run('bridge-copy-policy-162-compile', ['g++', '-std=c++20', '-O1', '-fsanitize=undefined',
                '-fno-sanitize-recover=all', '-IOptiScaler', 'tests/bridge_copy_policy_162.cpp', '-o', str(binary)]):
            run('bridge-copy-policy-162', [str(binary)])
        run('native-guides-negative-controls', [sys.executable, '-B', 'tests/test_native_guides162_mutations.py',
            '--replay', str(args.out / 'test_native_guides162'), '--exports', str(args.out / 'test_present_guide_safety'),
            '--out', str(args.out / 'native-guides-negative-controls')])
    if args.version in ('1.5.7', '1.5.8', '1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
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
    if args.version in ('1.5.6', '1.5.7', '1.5.8', '1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        run('full-package-156-builder', [sys.executable, '-B', str(ROOT / 'packaging/v156/tests/test_builder.py')])
    if args.version in ('1.5.7', '1.5.8', '1.5.9', '1.5.9.1', '1.6.0', '1.6.1', '1.6.2', '1.6.3'):
        run('full-package-157-builder', [sys.executable, '-B', str(ROOT / 'packaging/v157/test_builder.py')])
    if args.version in ('1.6.1', '1.6.2', '1.6.3'):
        run('full-package-161-builder', [sys.executable, '-B', str(ROOT / 'packaging/v161/test_builder.py')])
    if args.version in ('1.6.2', '1.6.3'):
        run('full-package-162-builder', [sys.executable, '-B', str(ROOT / 'packaging/v162/test_builder.py')])
    if args.version == '1.6.3':
        run('full-package-163-builder', [sys.executable, '-B', str(ROOT / 'packaging/v163/test_builder.py')])
    pwsh = shutil.which('pwsh', path=env.get('PATH'))
    if not pwsh:
        report['cases'].append(dict(name='prerequisite-policy', passed=False, error='pwsh unavailable'))
    else:
        run('prerequisite-policy', [pwsh, '-NoLogo', '-NoProfile', '-File', str(ROOT / 'packaging/v155/tests/prerequisite.Tests.ps1')])
        for name in ('anr-rollback', 'anr-settings'):
            run(name, [pwsh, '-NoLogo', '-NoProfile', '-File', str(ROOT / ('packaging/v155/tests/' + name + '.Tests.ps1'))])
        run('component-status', [sys.executable, '-B', str(ROOT / 'packaging/v155/tests/test_component_status.py')])
        if args.version in ('1.6.0', '1.6.1', '1.6.2', '1.6.3'):
            run('fg-fps-installer', [sys.executable, '-B', 'packaging/fgfps20261115/test-installer.py',
                '--pwsh', pwsh, '--out', str(args.out / 'fg-fps-installer')])
    if args.extended:
        for name in ('test_h026_pending_settings', 'test_h027_mochi_asi', 'test_h027_save_settings'):
            run(name, [sys.executable, '-B', str(ROOT / 'tests' / (name + '.py')),
                '--repo', str(ROOT), '--out', str(args.out / name)])
        run('pytest-extra', [sys.executable, '-B', '-m', 'pytest', '-q',
            'tests/test_h024_source_identity.py', 'tests/test_nr_profile135.py',
            'tests/test_retirement_stats.py', 'tests/test_retirement_producer_compatibility.py'])
        for variant in ('release', 'generation', 'alias'):
            run('swapchain-lifetime-' + variant,
                [sys.executable, '-B', 'tests/swapchain_lifetime_140.py', '--' + variant])
        run('nr-source-detail-shader-build', [sys.executable, '-B', 'tests/test_nr_source_detail_shader_build.py',
            '--dxc', str(dxc), '--out', str(args.out / 'nr-source-detail-shader-build')])
        run('amd-source-identity', [sys.executable, '-B', 'tests/test_amd_graphics_source_identity.py',
            '--verifier', 'packaging/h024/rebuild-tools/verify-h024-build.py', '--pwsh', str(pwsh_path),
            '--cxx', shutil.which('g++'), '--out', str(args.out / 'amd-source-identity')])
        run('renodx-sdr-software-vulkan', [sys.executable, '-B', 'tests/renodx_sdr_copy_140.py',
            '--shaders', str(ROOT / 'Ek-Bilesenler/RenoDX'), '--sanitize-ownership',
            '--out', str(args.out / 'renodx-sdr-software-vulkan')])
        run('nr-fast-single-vulkan', [sys.executable, '-B', 'tests/test_nr_fast_single_140.py',
            '--prep-shaders', str(args.runtime_shaders.resolve()), '--glslang', str(args.fast_single_glslang.resolve()),
            '--out', str(args.out / 'nr-fast-single-vulkan')])
        for name in ('test-model-identity', 'test-mfg-telemetry', 'test-turkish-ui'):
            run(name, [sys.executable, '-B', 'tools/' + name + '.py', '--out', str(args.out / name)])
        run('foveation', [sys.executable, '-B', 'tools/test-foveation.py',
            '--out', str(args.out / 'foveation' / 'results.json')])
        run('nr-colour-software-vulkan', [sys.executable, '-B', 'tools/test-nr-colour-guard.py',
            '--icd', '/usr/lib/chromium/vk_swiftshader_icd.json', '--dxc', str(dxc),
            '--out', str(args.out / 'nr-colour-software-vulkan')])
        run('native-137', [sys.executable, '-B', 'tools/test-native-139.py'])
        if args.version in ('1.6.2', '1.6.3'):
            for negative in (False, True):
                name = 'native-guides-software-vulkan' + ('-negative' if negative else '')
                run(name, [sys.executable, '-B', 'tests/test_native_guides162_vulkan.py',
                    '--dxc', str(dxc), '--out', str(args.out / name), *(['--negative-scale'] if negative else [])])
        if args.version == '1.6.3':
            run('test_smooth_region163_vulkan', [sys.executable, '-B', 'tests/test_smooth_region163_vulkan.py',
                '--dxc', str(dxc), '--icd', '/usr/lib/chromium/vk_swiftshader_icd.json',
                '--out', str(args.out / 'test_smooth_region163_vulkan')])
        # Scheduler timing is isolated here; do not run this invocation alongside a DLL build.
        run('fg-spacing-wallclock', [sys.executable, '-B', 'tests/fg_spacing_wallclock159.py',
            '--repo', str(ROOT), '--repeats', '64', '--fps', '15', '30', '60', '--multiplier', '2', '4'])
    end_revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    report['source_unchanged'] = (end_revision == revision and
        subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=ROOT).returncode == 0)
    report['physical_gpu_executed'] = False
    report['software_vulkan_executed'] = any('vulkan' in r['name'] and r['passed'] for r in report['cases'])
    if args.extended:
        report['scope'] = 'CPU production replay, installer logic under PowerShell/Linux and software Vulkan dispatch; no physical Windows/GPU/game execution.'
    report['passed'] = report['source_unchanged'] and all(r['passed'] for r in report['cases'])
    (args.out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
