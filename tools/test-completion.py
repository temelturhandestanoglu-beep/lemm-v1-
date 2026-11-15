#!/usr/bin/env python3
"""Lemmylevni 1.4.1 geliştirme kaynağının taşınabilir doğrulamalarını toplar.

Taşınabilir CPU ve yazılım Vulkan sınamalarını çalıştırır. DXC verilirse NR
kaynak ayrıntısı HLSL bayt kodunu, glslang verilirse Method4 SPIR-V bayt kodunu
yeniden derleyerek doğrular. Windows DLL/EXE derlemesi, gerçek ETW kaydı, oyun,
fiziksel GPU, FPS ve görüntü kalitesi ayrı sınamalardır.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
SOURCE_SUFFIXES = {'.c', '.cc', '.cpp', '.h', '.hpp', '.hlsl', '.glsl', '.comp', '.spv',
                   '.in', '.inc', '.py', '.ps1', '.cmd', '.bat', '.json', '.vcxproj', '.cmake', '.props'}
SKIP_DIRS = {'.git', '__pycache__', '.superpowers', 'release-evidence', 'release-reports'}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def source_snapshot():
    hashes = {}
    for folder, directories, names in os.walk(ROOT):
        directories[:] = sorted(d for d in directories if d not in SKIP_DIRS)
        for name in sorted(names):
            path = Path(folder) / name
            if path.suffix.lower() not in SOURCE_SUFFIXES and name != 'CMakeLists.txt':
                continue
            if path.is_symlink():
                raise RuntimeError('Kaynak özeti sembolik bağlantıyı sessizce izlemez: ' + str(path))
            with path.open('rb') as stream:
                hashes[path.relative_to(ROOT).as_posix()] = hashlib.file_digest(stream, 'sha256').hexdigest()
    canonical = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
    return {'sha256': hashlib.sha256(canonical).hexdigest(), 'files': hashes}


def shader_snapshot(directory):
    hashes = {}
    for path in sorted(directory.glob('*.spv')):
        with path.open('rb') as stream:
            hashes[path.name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return hashes


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=2, choices=range(1, 5))
    parser.add_argument('--dxc', type=Path, help='NR üretim HLSL/bayt kodu doğrulaması için açık DXC yolu')
    parser.add_argument('--glslang', type=Path, help='Fast Method4 SPIR-V derlemesini karşılaştırmak için sabitlenmiş glslang yolu')
    parser.add_argument('--shaders', type=Path, required=True, help='Teslim edilecek RenoDX SPIR-V dizini')
    args = parser.parse_args()
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error('--out kaynak ağacının dışında olmalıdır.')
    if out.exists() and any(out.iterdir()):
        parser.error('Kanıtlar üzerine yazılmaz; boş veya yeni --out dizini seçin.')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'tmp').mkdir()
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(out / 'tmp'))
    # Each entry runs its actual production-body or portable-production tests.
    # Native SDK/COM/OS boundaries remain the explicitly documented doubles.
    suites = [
        ('appearance', ['tests/test_appearance.py', '--out', str(out/'appearance/evidence')], {}),
        ('film-lut', ['tests/test_film_lut.py', '--out', str(out/'film-lut/evidence')], {}),
        ('lut-looks', ['tests/test_lut_looks.py', '--out', str(out/'lut-looks/evidence')], {}),
        ('lut-submission', ['tests/test_lut_submission.py', '--out', str(out/'lut-submission/evidence')], {}),
        ('nr-source-detail', ['tests/test_nr_source_detail.py', '--out', str(out/'nr-source-detail/evidence')], {}),
        ('nr-source-detail-lifetime', ['tests/test_nr_source_detail_lifetime.py', '--out', str(out/'nr-source-detail-lifetime/evidence')], {}),
        ('present-source-detail', ['tests/test_present_source_detail.py', '--out', str(out/'present-source-detail/evidence')], {}),
        ('present-submission-lifetime', ['tests/test_present_submission_lifetime.py', '--out', str(out/'present-submission-lifetime/evidence')], {}),
        ('present-submission-boundary', ['tests/test_present_submission_boundary.py', '--out', str(out/'present-submission-boundary/evidence')], {}),

        ('nr-source-detail-shader-build', ['tests/test_nr_source_detail_shader_build.py', '--out', str(out/'nr-source-detail-shader-build/evidence'), *(['--dxc', str(args.dxc.resolve())] if args.dxc else [])], {}),
        ('dynamic-mfg', ['tests/test_dynamic_mfg.py', '--out', str(out/'dynamic-mfg/evidence')], {}),
        ('diagnostic-report', ['tests/test_diagnostic_report.py', '--out', str(out/'diagnostic-report/evidence')], {}),
        ('crashsnap', ['tests/test_crashsnap.py', '--out', str(out/'crashsnap/evidence')], {}),
        ('logical-list', ['tests/test_logical_list_lifetime.py', '--out', str(out/'logical-list/evidence')], {}),
        ('fast-single-140', ['tests/test_nr_fast_single_140.py', '--out', str(out/'fast-single-140/evidence'), '--prep-shaders', str(args.shaders.resolve().parent/'runtime'),
                             *(['--glslang', str(args.glslang.resolve())] if args.glslang else [])], {}),
        ('stage-timing-140', ['tests/test_nr_stage_timing_140.py', '--out', str(out/'stage-timing-140/evidence')], {}),
        ('model-identity', ['tools/test-model-identity.py', '--out', str(out/'model-identity/evidence')], {}),
        ('model-getinfo', ['tests/test_mochizuki_fast_status.py'], {'H025_FAST_TEST_OUT': str(out/'model-getinfo/evidence')}),
        ('mfg-telemetry', ['tools/test-mfg-telemetry.py', '--out', str(out/'mfg-telemetry/evidence')], {}),
        ('foveation', ['tools/test-foveation.py', '--out', str(out/'foveation/evidence/results.json')], {}),
        ('present-frame', ['tests/test_foveation_present.py', '--out', str(out/'present-frame/evidence')], {}),
        ('guide-submit', ['tests/test_present_guide_safety.py', '--out', str(out/'guide-submit/evidence')], {}),
        ('f5-guide', ['tests/test_f5_guide_safety.py', '--out', str(out/'f5-guide/evidence')], {}),
        ('residual', ['tests/test_residual_rejection.py', '--out', str(out/'residual/evidence')], {}),
        ('residual-lifetime', ['tests/test_present_stabilizer_lifecycle.py', '--out', str(out/'residual-lifetime/evidence')], {}),
        ('legacy-modes', ['tests/test_legacy_mode_isolation.py', '--out', str(out/'legacy-modes/evidence')], {}),
        ('own-submit', ['tests/test_lmxxf_own_submit.py', '--out', str(out/'own-submit/evidence')], {}),
        ('xefg-lifecycle', ['tests/test_xefg_lifecycle_failures.py', '--out', str(out/'xefg-lifecycle/evidence')], {}),
        ('child-diagnostics', ['tests/test_child_diagnostics.py', '--out', str(out/'child-diagnostics/evidence')], {}),
        ('child-mfg-141', ['tests/test_child_mfg_evidence.py', '--out', str(out/'child-mfg-141/evidence')], {}),
        ('depth-freshness-141', ['tests/test_depth_freshness_141.py', '--out', str(out/'depth-freshness-141/evidence')], {}),
        ('fast-person-141', ['tests/test_fast_person_141.py'], {}),
        ('presentation-observer', ['tests/test_presentation_observer.py', '--out', str(out/'presentation-observer/evidence')], {}),
        ('turkish-ui', ['tools/test-turkish-ui.py', '--out', str(out/'turkish-ui/evidence')], {}),
        ('packaging-python', ['-m', 'unittest', 'discover', '-s', 'packaging/v11/tests', '-p', 'test_*.py', '-v'], {}),
        ('installer-entrypoints', ['packaging/v11/tests/entrypoints.py', '--output', str(out/'installer-entrypoints/evidence')], {}),
    ]
    # These are standalone production-body/native drivers, not pytest imports.
    # Each appears exactly once here; historical argparse drivers remain above.
    for name in ["frame_admission_140", "pre_sr_admission_140", "performance_140",
                 "source_continuity_140",
                 "stage_routing_140", "swapchain_hooks_140", "swapchain_interfaces_140",
                 "swapchain_queue_idle_140", "x86_format_140", "xefg_cut_event_140",
                 "xefg_cut_ownership_140", "xefg_frame_admission_140", "xefg_streamline_input_140",
                 "xefg_tv_cadence_140", "xefg_display_cadence_140", "xell_checked_140",
                 "xefg_tv_owner_140", "xefg_tv_transitions_140", "xefg_tv_present_140", "xefg_tv_policy_140",
                 "replay_capability_139", "nr_capture_files_tests"]:
        suites.append((name, [f"tests/{name}.py"], {}))
    for variant in ("release", "generation", "alias"):
        suites.append((f"swapchain-lifetime-{variant}", ["tests/swapchain_lifetime_140.py", f"--{variant}"], {}))
    suites.append(("renodx-sdr-software-vulkan", ["tests/renodx_sdr_copy_140.py", "--shaders", str(args.shaders.resolve()), "--out", str(out/"renodx-sdr-software-vulkan/evidence"), "--sanitize-ownership"], {}))
    suites.append(("native-137", ["tools/test-native-139.py"], {}))
    for name in ["nr_admission_snapshot", "nr_resource_mutations", "nr_transient_route",
                 "nr_transient_lifecycle", "nr_transient_images", "d3d9_readback", "d3d9_prefetch",
                 "nr_vram_replacement136", "nr_hud_evidence136", "nr_layers_link136", "upstream_137"]:
        suites.append((name, [f"tests/{name}.py"], {"TMPDIR": "/tmp"} if name == "upstream_137" else {}))
    suites.append(("pytest-current", ["-m", "pytest", "-q", "tests/test_nr_profile135.py",
        "tests/test_h024_source_identity.py", "tests/test_mochizuki_fast_admission.py",
        "packaging/h024/rebuild-tools/test_restore_h024.py", "packaging/h024/rebuild-tools/test_assemble_current_h024.py"], {}))
    suites.append(("pytest-retirement", ["-m", "pytest", "-q", "tests/test_retirement_stats.py", "tests/test_retirement_producer_compatibility.py"], {}))
    suites.append(("amd-source-identity", ["tests/test_amd_graphics_source_identity.py", "--verifier", "packaging/h024/rebuild-tools/verify-h024-build.py", "--out", str(out/"amd-source-identity/evidence")], {}))
    for name in ["test_h026_pending_settings", "test_h027_mochi_asi", "test_h027_save_settings", "test_xefg_proxy_readiness"]:
        suites.append((name, [f"tests/{name}.py", "--repo", str(ROOT), "--out", str(out/name/"evidence")], {}))
    suites.append(("colour-137", ["tools/test-nr-colour-guard.py", "--out", str(out/"colour-137/evidence"),
                                "--icd", "/usr/lib/chromium/vk_swiftshader_icd.json",
                                *(["--dxc", str(args.dxc.resolve())] if args.dxc else [])], {}))
    shader_directory = args.shaders.resolve()
    prep_directory = shader_directory.parent / 'runtime'
    before = source_snapshot()
    write_json(out/'source-before.json', before)
    report = {
        'schema': 1, 'started_utc': utc_now(), 'source': str(ROOT),
        'source_state': 'working_tree', 'source_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'source_fingerprint': before['sha256'],
        'source_files_hashed': len(before['files']), 'shader_input_directory': str(shader_directory),
        'shader_input_sha256': shader_snapshot(shader_directory),
        'runtime_shader_input_directory': str(prep_directory),
        'runtime_shader_input_sha256': shader_snapshot(prep_directory),
        'fast_single_shader_check': 'pinned_rebuild' if args.glslang else 'source_and_binary_hashes', 'suites': [],
        'native_windows_build': 'not_run', 'hlsl_build': 'not_run',
        'real_etw_capture': 'not_run', 'real_gpu_game_tests': 'not_run',
        'release_ready': False,
        'scope': 'Taşınabilir CPU hesapları, üretim gövdesi sınır testleri, yazılım Vulkan ve ImGui CPU çizimi. '
                 'SDK/COM/işletim sistemi sınırları ilgili sınamalarda kontrollü test nesneleridir.',
    }

    def run_suite(entry):
        name, arguments, overrides = entry
        destination = out/name
        destination.mkdir(exist_ok=True)
        command = [sys.executable, *arguments]
        row = {'name': name, 'command': command, 'cwd': str(ROOT),
               'environment_overrides': overrides, 'started_utc': utc_now()}
        start = time.monotonic()
        print('BAŞLADI', name, flush=True)
        try:
            with (destination/'driver.log').open('w', encoding='utf-8') as log:
                result = subprocess.run(command, cwd=ROOT, env={**env, **overrides},
                                        stdout=log, stderr=subprocess.STDOUT, timeout=900)
            row['exit_code'] = result.returncode
        except (OSError, subprocess.TimeoutExpired) as error:
            row.update(exit_code=None, error=str(error))
        row['log_sha256'] = hashlib.sha256((destination/'driver.log').read_bytes()).hexdigest()
        row['elapsed_seconds'] = round(time.monotonic()-start, 3)
        row['finished_utc'] = utc_now()
        row['status'] = 'passed' if row['exit_code'] == 0 else 'failed'
        text = (destination/'driver.log').read_text(encoding='utf-8', errors='replace')
        totals = re.findall(r'Ran (\d+) tests? in ', text)
        skipped = re.findall(r'OK \(skipped=(\d+)\)', text)
        if totals:
            row['unittest_methods'] = int(totals[-1])
        skipped += re.findall(r'(\d+) skipped', text)
        if skipped:
            row['skipped_methods'] = int(skipped[-1])
            if row['status'] == 'passed':
                row['status'] = 'passed_with_skips'
        if row['exit_code'] != 0 and ('No module named' in text or 'command not found' in text or 'No such file or directory' in text):
            row.update(status='missing_dependency', skip_reason='Required tool or module unavailable; inspect driver log')
        if name == 'renodx-sdr-software-vulkan' and row['status'] == 'passed':
            vulkan_logs = [destination/'evidence/legacy.log', destination/'evidence/owned.log']
            if any(p.exists() and 'look_fallback skipped:' in p.read_text(errors='replace') for p in vulkan_logs):
                row.update(status='passed_with_skips', skipped_methods=1,
                           skip_reason='Active-look case exceeds software Vulkan 128-byte push-constant limit')
        detail = destination/'evidence/results.json'
        if detail.exists():
            payload = json.loads(detail.read_text(encoding='utf-8'))
            if isinstance(payload, dict) and payload.get('status') == 'skipped_missing_dependency':
                row.update(status='skipped_missing_dependency', skip_reason=payload.get('reason'),
                           prepared_but_not_executed=payload.get('cases_prepared'))
        write_json(destination/'invocation.json', row)
        print('BİTTİ', name, row['status'], row['elapsed_seconds'], flush=True)
        return row

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(run_suite, entry) for entry in suites]
        for future in as_completed(pending):
            report['suites'].append(future.result())
            write_json(out/'results.json', report)
    after = source_snapshot()
    write_json(out/'source-after.json', after)
    shader_inputs_unchanged = (shader_snapshot(shader_directory) == report['shader_input_sha256'] and
                               shader_snapshot(prep_directory) == report['runtime_shader_input_sha256'])
    report.update(finished_utc=utc_now(), shader_input_unchanged=shader_inputs_unchanged, source_unchanged=before == after,
                  executed_checks_passed=all(row['exit_code'] == 0 for row in report['suites']),
                  all_requested_checks_executed=all(row['status'] == 'passed' for row in report['suites']))
    report['suites'].sort(key=lambda row: next(i for i, entry in enumerate(suites) if entry[0] == row['name']))
    shader_suite = next(row for row in report['suites'] if row['name'] == 'nr-source-detail-shader-build')
    report['hlsl_build'] = 'nr_source_detail_cs_6_0_verified' if shader_suite['status'] == 'passed' else 'not_verified'
    write_json(out/'results.json', report)
    print(json.dumps({key: value for key, value in report.items() if key != 'suites'}, ensure_ascii=False, indent=2))
    return 0 if report['all_requested_checks_executed'] and report['source_unchanged'] and report['shader_input_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
