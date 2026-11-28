#!/usr/bin/env python3
"""Replay the real XeFG batch ledger, hook publication and AntiLag2 consumer.

This catches short/empty groups being attributed to the requested multiplier,
latest marker, or a retired epoch. SDK/D3D calls are replaced at their external
boundaries; production capture, receipt checks, overlap scope, batch mutation,
selection and AntiLag2 classification remain real. No GPU timing is implied.

The legacy-API adapter keeps the old revision compilable and behaviorally RED.
It does not repair the old hook or emulate the new epoch/lookup implementation.

The default suite checks SDK batch attribution. Use --probe-producer-roles to
check explicit producer observations against AntiLag2 independently of late or
short SDK counts. The pinned native ABI adapter has separate receipt tests.
No intercepted Windows event or display is simulated.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def block(text, signature):
    start = text.index(signature)
    left = text.index('{', start)
    depth = 0
    for end in range(left, len(text)):
        depth += (text[end] == '{') - (text[end] == '}')
        if depth == 0:
            return text[start:end + 1]
    raise ValueError(signature)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--case', action='append', dest='cases', help='Run only the named scenario(s).')
    parser.add_argument('--probe-producer-roles', action='store_true',
                        help='Run only the explicit producer-role boundary probes.')
    args = parser.parse_args()
    if args.cases and args.probe_producer_roles:
        parser.error('--case and --probe-producer-roles select different case sets')
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        'input': 'OptiScaler/low_latency/input/input_common.cpp',
        'input_header': 'OptiScaler/low_latency/input/input_common.h',
        'hooks': 'OptiScaler/hooks/FG_Hooks.cpp',
        'consumer': 'OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp',
        'provider': 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp',
    }
    source = {key: (repo / name).read_text() for key, name in paths.items()}
    current_api = 'struct XeFGBatchStatusTicket' in source['input_header']
    start = source['input'].index('namespace\n{\nstruct XeFGBatch')
    end = source['input'].index('} // namespace', start) + len('} // namespace')
    fragments = {'ledger': source['input'][start:end]}
    for name in ('fg_output_present', 'xefg_marker'):
        fragments[name] = block(source['input'], 'void InputCommon::' + name + '(')
    fragments['consumer'] = block(source['consumer'], 'void AntiLag2::set_async_marker(')
    hook = source['hooks']
    seed_support = 'void RecordSdkReset(' in (repo/'OptiScaler/framegen/xefg/XeFGCutContinuity.h').read_text()
    if seed_support:
        start = hook.index('    // How many frames XeFG sends to its presenter')
        end = hook.index('\n    if (result == S_OK)', start)
        fragments['hook'] = hook[start:end]
        # Also replay the old acknowledgement when it precedes the query.
        prior_ack = re.search(r'    if \(auto\* xefg=dynamic_cast<XeFG_Dx12\*>\(fg\); xefg!=nullptr && nativeSourceLease==fg\)'
                              r'\s+xefg->AcknowledgeFinalImage\([^;]+;', hook[:start])
        if prior_ack:
            fragments['hook'] = prior_ack.group() + '\n' + fragments['hook']
        fragments['provider_ack'] = block(source['provider'], 'void XeFG_Dx12::AcknowledgeFinalImage(')
    else:
        fragments['hook'] = block(hook, 'if (xefgContext != nullptr)')
    fragments['capture'] = next(line.strip() for line in source['hooks'].splitlines()
                                if 'xefgTicket = xefg->CapturePresentTicket(xefgSource)' in line)
    if current_api:
        ticket = block(source['input_header'], 'struct XeFGBatchStatusTicket') + ';'
        methods = '''
    static XeFGBatchStatusTicket capture_xefg_batch_status(uint32_t);
    static bool xefg_present_status(XeFGBatchStatusTicket, uint32_t);
'''
        fragments['capture_api'] = block(source['input'],
            'InputCommon::XeFGBatchStatusTicket InputCommon::capture_xefg_batch_status(')
        fragments['status_api'] = block(source['input'], 'bool InputCommon::xefg_present_status(')
        capture_match = re.search(r'xefgBatchStatusTicket\s*=\s*InputCommon::capture_xefg_batch_status\([^;]+;',
                                  source['hooks'])
        if capture_match is None:
            raise ValueError('Current ticket API has no actual hook capture assignment')
        fragments['capture'] += '\n' + capture_match.group(0)
        adapter = ''
    else:
        ticket = 'struct XeFGBatchStatusTicket { uint64_t epoch=0; uint32_t sdkId=0; };'
        methods = '''
    static void xefg_present_status(uint64_t, uint32_t);
    static XeFGBatchStatusTicket capture_xefg_batch_status(uint32_t id) { return {1,id}; }
    static bool xefg_present_status(XeFGBatchStatusTicket, uint32_t);
'''
        fragments['status_api'] = block(source['input'], 'void InputCommon::xefg_present_status(')
        adapter = r'''
// Signature adapter only: the real old receiver still interprets this as a
// before-marker ID. Snapshotting merely supplies the new bool return to tests.
bool InputCommon::xefg_present_status(XeFGBatchStatusTicket ticket,uint32_t count) {
    const auto before=LedgerSnapshot();
    xefg_present_status(static_cast<uint64_t>(ticket.sdkId),count);
    return before!=LedgerSnapshot();
}
'''
    for name, signature in (
        ('provider_capture', 'XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource& source)'),
        ('provider_receipt', 'bool XeFG_Dx12::QualifyPresentReceipt('),
        ('provider_publication', 'bool XeFG_Dx12::PublishPresentStatus('),
        ('provider_telemetry', 'void XeFG_Dx12::PublishTelemetryPresent('),
    ):
        fragments[name] = block(source['provider'], signature)
    production_order = ['ledger', 'fg_output_present', 'xefg_marker', 'status_api']
    if current_api:
        production_order += ['capture_api']
    production_order += ['consumer', 'provider_capture', 'provider_receipt',
                         'provider_publication', 'provider_telemetry']
    if 'void XeFG_Dx12::ObserveInputPresent103(' in source['provider']:
        fragments['provider_inputs'] = block(source['provider'], 'void XeFG_Dx12::ObserveInputPresent103(')
        production_order += ['provider_inputs']
    if seed_support:
        production_order += ['provider_ack']
    fixture_path = repo / 'tests/xefg_batch_status.cpp.in'
    fixture = fixture_path.read_text()
    replacements = {
        '// @ticket@': ticket,
        '// @methods@': methods,
        '// @production@': '\n\n'.join(fragments[key] for key in production_order),
        '// @legacy_adapter@': adapter,
        '// @capture@': fragments['capture'],
        '// @hook@': fragments['hook'],
    }
    for token, value in replacements.items():
        fixture = fixture.replace(token, value)
    cpp, executable = out / 'fixture.cpp', out / 'fixture'
    cpp.write_text(fixture)
    command = ['g++', '-include', str(repo/'tests/host_progress_boundary_stub.h'), '-std=c++20', '-O1', '-g', '-fsanitize=undefined',
               '-fno-sanitize-recover=all', '-pthread',
               '-I' + str(repo / 'OptiScaler'),
               '-I' + str(repo / 'external/xess/inc/xess_fg'),
               str(cpp), '-o', str(executable)]
    if seed_support:
        command.insert(1, '-DHAS_RESET_SEEDS')
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    cases = args.cases or [
        'full_groups', 'marker_inside_present', 'marker_before_capture',
        'warning_short_group', 'provider_error_count', 'empty_group',
        'older_exact_batch', 'out_of_order_counts', 'stale_epoch_reused_id',
        'invalid_ticket', 'missing_batch', 'unmarked_zero_id', 'zero_sdk_id',
        'query_failure', 'missing_query', 'outer_failure', 'foreign_receipt',
        'stale_admission', 'stale_context', 'unprepared_receipt',
        'overlap', 'malformed_count', 'negative_accepted_count',
        'captured_bound_accept', 'captured_bound_reject',
    ]
    if args.probe_producer_roles:
        cases = ['producer_full_early', 'producer_short_early', 'producer_original_early',
                 'producer_debug_generated_early', 'producer_full_late', 'producer_original_late',
                 'producer_unknown', 'producer_no_batch', 'producer_no_xell']
    elif seed_support and not args.cases:
        cases += ['reset_seed_success', 'reset_seed_short_warning', 'reset_seed_disabled',
                  'reset_seed_disabled_continuity', 'reset_seed_id_mismatch', 'reset_seed_runtime_error',
                  'reset_seed_missing_status', 'reset_seed_query_failure', 'reset_seed_missing_query',
                  'reset_seed_missing_context', 'reset_seed_overlap', 'reset_seed_stale_status',
                  'reset_seed_foreign_receipt', 'reset_seed_foreign_observation',
                  'reset_seed_zero_count', 'reset_seed_multiple_frames']
    results = {}
    if compiled.returncode == 0:
        for case in cases:
            ran = subprocess.run([str(executable), case], capture_output=True, text=True)
            (out / (case + '.log')).write_text(ran.stdout + ran.stderr)
            results[case] = {'exit_code': ran.returncode,
                             'summary': (ran.stdout + ran.stderr).strip()}
            print(f'{"PASS" if ran.returncode == 0 else "FAIL"} {case}')
    else:
        print(compiled.stdout + compiled.stderr)
    report = {
        'passed': compiled.returncode == 0 and all(v['exit_code'] == 0 for v in results.values()),
        'compile_exit_code': compiled.returncode,
        'current_ticket_api': current_api,
        'command': command,
        'cases': results,
        'source_sha256': {str(paths[key]): hashlib.sha256(value.encode()).hexdigest()
                          for key, value in source.items()},
        'fragment_sha256': {key: hashlib.sha256(value.encode()).hexdigest()
                            for key, value in fragments.items()},
        'fixture_template_sha256': hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
        'role_probe': any(case.startswith('producer_') for case in cases),
        'producer_reference_sha256': 'ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27',
        'gpu_executed': False,
        'limits': ['SDK events are controlled inputs, not observations of proprietary provider scheduling.',
                   'Explicit producer-role inputs exercise the consumer; separate native adapter tests verify ABI mapping.',
                   'No Windows driver stall or physical display FPS is measured.'],
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
