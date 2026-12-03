#!/usr/bin/env python3
"""Run real guide ownership, recording, signal and export sections without a Windows/GPU runtime."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from test_lmxxf_own_submit import idle_queue_tracking

HF4_CASES = ('split-ready', 'split-f5', 'split-pending', 'split-signal-failure', 'split-current-cut',
             'split-other-queue', 'split-other-fence', 'split-other-epoch', 'split-other-list',
             'split-other-frame', 'split-other-depth', 'split-no-snapshot-fallback')
CASES = HF4_CASES + ('foreign-gl-guide-reader', 'record-stamp', 'signal-before-registration', 'completed-recovery', 'unsafe-keeps-nr',
         'unknown-keeps-nr', 'current-cut', 'pipelined-delayed','pipelined-completed','native-pair-skips-f5','cross-queue-present-cycle', 'source-reset', 'generation-reset',
         'configuration-reset', 'owned-bypass-deferred', 'foreign-bypass', 'refused-nr-keeps-guides',
         'unsubmitted-discard', 'possibly-submitted-retained', 'submit-exception-retained', 'signal-failure', 'ffx-compatibility', 'ffx-depth-transition',
         'both-export-gates','enqueue-rejected-guides-covered','observed-clock',
         'export-source-identity','upscaled-guide-resources','signal-fence-identity','native-guide-export','guide-layout-reset','daniel-guides-only','daniel-declined-no-forward',
         'daniel-consumer-failed-before-submit','wrong-guide-identity-recovery','scene-cut-and-missing-resources','frame-guide-stage','daniel-present-transfer')


def block(text, marker, start=0):
    begin = text.index(marker, start)
    opening = text.index('{', begin)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[begin:end]


def guide_export_types(text):
    """Keep the real diagnostic declarations with every extracted Guides body."""
    marker = 'enum class GuideExportResult'
    if marker not in text:
        return ''
    start = text.index(marker)
    return text[start:text.index('struct Context;', start)]


def sections(text):
    frame = text.index('    bool Frame(ID3D12Resource* back,')
    prepare = block(text, '    GuideFrame PrepareGuides(')
    prepare = prepare[prepare.index('        const auto config = Config::Instance();'):].rsplit('}', 1)[0]
    submission_start = text.index('        const auto frameSignal=', frame)
    submission_end = text.index('        if (!stopped)', submission_start)
    history = text.index('        struct HistoryGuard {', frame)
    history_end = text.index('historyGuard{*this,source};', history) + len('historyGuard{*this,source};')
    attempt_start = text.index('        if (!pipelined', text.index('// Held only once GPU work reads it:', frame))
    attempt_end = text.index('        if (postLut', attempt_start)
    render = text.index('inline bool Render(')
    resource = text.index('inline bool RenderResource(')
    return {
        'guides': (block(text, 'struct Guides\n')+';').replace('ComPtr<','Ptr<'),
        'source_sdr': re.search(r'const bool sourceSdr\s*=[^;]+;', text[frame:]).group(),
        'fast_sdr': re.search(r'f\.danielEncodedSdr\s*=[^;]+;', text[frame:]).group(),
        'snapshot': guide_export_types(text) + ((block(text, 'struct GuideSafetySnapshot') + ';') if 'struct GuideSafetySnapshot' in text else
                    text[text.index('using GuideSafetySnapshot='):].split(';', 1)[0] + ';'),
        'export_observation_field': 'GuideExportObservation lastGuideExport{};' if guide_export_types(text) else '',
        'begin_guide_budget': text[text.index('        const int waitBudget=guides', frame):
                                  text.index('        const auto frameGrant=', frame)],
        'remaining_budget': block(text, '    unsigned RemainingGuideBudget() const'),
        'snapshot_wait': (block(text, '    struct SnapshotWaitEvent') + ' snapshotWait;\n' +
                          block(text, '    UINT64 ObserveSnapshotCompletion('))
                         if '    struct SnapshotWaitEvent' in text else '',
        'select_owner': block(text,'inline bool Follow('),
        'reset': block(text, '    void ResetGuideHistory('),
        'copy_snapshots': block(text,'    void CopyGuideSnapshot(') + '\n' + block(text,'    bool RecordGuideSnapshots('),
        'last_export': block(text,'inline Guides LastGuides()'),
        'estimate': block(text,'    void PublishGuideEstimate(') +
                    ('\n' + block(text,'    bool PreviewDx12OrderedFrame(') if '    bool PreviewDx12OrderedFrame(' in text else ''),
        'layout': block(text, '    bool ObserveGuideLayout('),
        'advance': block(text, '    void AdvanceSourceEpoch()'),
        'neural_reset': block(text, '    void InvalidateNeuralHistory()'),
        'residual_reset': block(text, '    void InvalidateResidualHistory()'),
        'follow': block(text, '    void FollowGuideSource(') if '    void FollowGuideSource(' in text else
                  '    void FollowGuideSource(DlssNr::LegacyFrame::SourceStamp) {}',
        'bypass': block(text, '    void BypassSource('),
        'update': block(text, '    void UpdateGuideSafety(') if '    void UpdateGuideSafety(' in text else '',
        'recording_guard': block(text, '    struct GuideRecordingGuard') + ';'
                           if '    struct GuideRecordingGuard' in text else
                           '    struct GuideRecordingGuard {Context& owner;bool mayBeSubmitted=false;};',
        'auto_ffx_include': '#include \"dlssnr/amd/F5AutoFfx.h\"\n#define HAS_F5_AUTO_FFX115' if '#include \"F5AutoFfx.h\"' in text else '',
        'auto_ffx_members': (re.search(r'^[ \t]*Lemmylevni::F5Auto::State f5Auto\{\};', text, re.M).group() + '\n' +
                             block(text, '    bool F5Requested()')) if '    bool F5Requested()' in text else '',
        'cut_deadline': re.search(r'cutDeadline=orderedFg[^;]+;', text).group(),
        'cut_prefix_condition': re.search(r'if\((orderedFg && !usingNative && (?:Config::Instance\(\)->LegacyFlowEngine\.value_or_default\(\)==1|F5Requested\(\)))\) \{', text).group(1),
        'prepare': prepare,
        'flow_validity': re.search(r'const bool valid = flowFrames\+\+ >= \d+;',
                                   block(text, '    bool RecordFlow(')).group(),
        'submission': text[submission_start:submission_end],
        'inline_finish': block(text, '        if (!producer) {', text.index('// This inline consumer', frame)),
        'submission_attempt': text[attempt_start:attempt_end],
        'history_guard': text[history:history_end],
        'fsr_guard': block(text, '        struct FsrFinish{', frame) + ' fsrFinish{legacyFsr};',
        'swap_export': block(text, '        if (guides && !context->stopped', render),
        'resource_export': block(text, '        if (guides && !context->stopped', resource),
    }


def main(cases=CASES):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--hf4', action='store_true')
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--case', action='append', dest='selected_cases')
    parser.add_argument('--deterministic-host-timing', action='store_true')
    parser.add_argument('--present', type=Path, help='Compare the same assertions with a prior production header')
    args = parser.parse_args()
    selected=args.selected_cases or (HF4_CASES if args.hf4 else cases)
    root = args.repo.resolve()
    out = args.out.resolve(); out.mkdir(parents=True, exist_ok=False)
    source = args.present or root / 'OptiScaler/dlssnr/amd/PresentExperimental.h'
    before = source.read_bytes(); text = before.decode()
    body = sections(text)
    if 'MotionEvidence::FgConsumer' in text:
        body['fg_test_reader'] = ('const auto fgReader=MotionEvidence::FgConsumer::On<Fence>(reader);'
                                  'GuideReadLease scope;auto* fgLease=externalLease?externalLease:&scope;')
        body['cross_queue_reuse'] = block(text, '        if(crossQueueMotion) {')
        prefix = root / 'OptiScaler/dlssnr/amd/F5CutPrefix.h'
        if prefix.exists():
            value=prefix.read_text()
            body['cut_methods']='\n'.join(block(value,x) for x in
                ('    HRESULT Submit(', '    template<class Remaining> LegacyGuideSafety::Completion Observe(', '    bool Count(',
                 '    std::uint64_t ReadyCount()', '    std::uint64_t LateCount()'))

    flow = root / 'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp'
    body['f5_safety'] = block(flow.read_text(), 'LegacyGuideSafety::Decision F5LegacyFlow::Safety(').replace(
        'F5LegacyFlow::Safety(', 'Safety(')

    # The real elapsed-time arithmetic uses the same controllable monotonic clock at both calls.
    for name in ('remaining_budget', 'snapshot_wait'):
        body[name] = body[name].replace('Lemmylevni::NrContinuity::CpuNowNs()', 'NC::CpuNowNs()')
    backend=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    header=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.h').read_text()
    body['backend']=block(backend, 'bool LmxxfBackend::SubmitOwnLists(').replace('LmxxfBackend::SubmitOwnLists(', 'Backend::SubmitOwnLists(', 1)
    body['idle_tracking']=idle_queue_tracking(backend, header)
    body['backend_types']='\n'.join(re.search(pattern,header).group() for pattern in [r'using BeforeOwnConsumer = [^;]+;',r'struct OwnSubmission \{[^}]+\};',r'using FinishOwnConsumer = [^;]+;'])
    body['backend_decl']=re.search(r'bool SubmitOwnLists\([^;]+;',header).group()
    fixture = Path(__file__).with_name('present_guide_safety_fixture.cpp.in').read_text()
    addon = Path(__file__).with_name('f5_auto_ffx115_present.cpp.in')
    fixture = fixture.replace('// @@E2_ADDITIVE_CASES@@', addon.read_text())
    if args.deterministic_host_timing:
        fixture = '#define FIXTURE_DETERMINISTIC_HOST_TIMING\n' + fixture
    from test_f5_preparation_hf6 import immediate_preparation
    fixture = fixture.replace("// @IMMEDIATE_PREPARATION@", immediate_preparation(root, "Device"))
    for name, section in body.items():
        fixture = fixture.replace('// @@PRODUCTION_' + name.upper() + '@@', section)
        (out / (name + '.cpp.txt')).write_text(section + '\n')
    if 'fg_test_reader' in body:
        fixture = '#define B1_ADMISSION_COUNTERS\n' + fixture
    if 'guideSubmitted' in body['history_guard']:
        fixture = '#define HAS_GUIDE_SUBMISSION_FLAG\n' + fixture
    if 'observedTick' in body['snapshot'] or 'LegacyGuideSafety::Snapshot' in body['snapshot']:
        fixture = '#define HAS_GUIDE_OBSERVED_TICK\n' + fixture
    unit, binary = out / 'present-guide-safety.cpp', out / 'present-guide-safety'
    unit.write_text(fixture)
    command = ['c++', '-include', str(root/'tests/host_progress_boundary_stub.h'), '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I' + str(root / 'OptiScaler'), str(unit), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    records = []
    if build.returncode == 0:
        for case in selected:
            run = subprocess.run([str(binary), case], capture_output=True, text=True)
            record = {'case': case, 'exit_code': run.returncode, 'output': run.stdout + run.stderr}
            records.append(record); (out / (case + '.log')).write_text(record['output'])
            print(case, 'exit=' + str(run.returncode), record['output'].strip(), flush=True)
    else:
        print(build.stderr)
    report = {'passed': build.returncode == 0 and len(records) == len(selected) and all(r['exit_code'] == 0 for r in records),
              'compile_command': command, 'compile_exit_code': build.returncode,
              'source_sha256': hashlib.sha256(before).hexdigest(), 'source_unchanged': source.read_bytes() == before,
              'deterministic_host_timing': args.deterministic_host_timing,
              'production_sections': list(body),
              'section_sha256': {name: hashlib.sha256(value.encode()).hexdigest() for name, value in body.items()},
              'cases': records, 'windows_executed': False, 'gpu_executed': False, 'provider_executed': False,
              'scope': 'Actual Context guide sections and both public export branches; GPU/provider boundaries modeled.'}
    (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return 0 if report['passed'] and report['source_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
