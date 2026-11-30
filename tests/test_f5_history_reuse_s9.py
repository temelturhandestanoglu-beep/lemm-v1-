#!/usr/bin/env python3
"""Read-only source extraction and actual-body F5 lifecycle cost reproduction.

No production file is changed. Native D3D/Win32 boundaries are deterministic spies.
The optical producer's rendered output is modeled; Init/reset/caller control flow
and the real F5 copy-shader compiler/PSO calls are taken from production verbatim.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
from test_lmxxf_own_submit import idle_queue_tracking


def block(text, marker):
    start = text.index(marker)
    if '(' in marker:
        paren = text.index('(', start)
        depth, close = 1, paren + 1
        while depth:
            depth += (text[close] == '(') - (text[close] == ')')
            close += 1
        brace = text.index('{', close)
    else:
        brace = text.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    root, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = {
        'context': 'OptiScaler/dlssnr/amd/PresentExperimental.h',
        'f5': 'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp',
        'f5_header': 'OptiScaler/dlssnr/amd/F5LegacyFlow.h',
        'flow_header': 'OptiScaler/legacy_motion/motion/OpticalFlow_Dx12.h',
        'trust_header': 'OptiScaler/legacy_motion/motion/TrustMask_Dx12.h',
        'guide_shader': 'OptiScaler/dlssnr/amd/F5GuideCopy.h',
        'flow_cpp': 'OptiScaler/legacy_motion/motion/OpticalFlow_Dx12.cpp',
        'scene_header': 'OptiScaler/legacy_motion/motion/SceneCut_Dx12.h',
        'scene_cpp': 'OptiScaler/legacy_motion/motion/SceneCut_Dx12.cpp',
        'backend_cpp': 'OptiScaler/dlssnr/backend/LmxxfBackend.cpp',
        'backend_header': 'OptiScaler/dlssnr/backend/LmxxfBackend.h',
    }
    originals = {k: (root/v).read_bytes() for k, v in paths.items()}
    src = {k: v.decode() for k, v in originals.items()}
    sections = {}
    for key, marker in {
        'WAIT_POST': '    bool WaitForPost(',
        'WAIT': '    bool WaitForFrame(',
        'ADVANCE': '    void AdvanceSourceEpoch(',
        'RESIDUAL': '    void InvalidateResidualHistory(',
        'RESET': '    void ResetGuideHistory(',
        'FOLLOW': '    void FollowGuideSource(',
        'BYPASS': '    void BypassSource(',
        'SIZE': '    void ResetSize(',
    }.items():
        sections[key] = block(src['context'], marker)
    neural_reset = '    void InvalidateNeuralHistory('
    sections['NEURAL_RESET'] = block(src['context'], neural_reset) if neural_reset in src['context'] else ''
    sections['GUIDE_GUARD'] = block(src['context'], '    struct GuideRecordingGuard')+';'
    prepare = block(src['context'], '    GuideFrame PrepareGuides(')
    sections['PREPARE_SELECTION'] = prepare[prepare.index('        const auto config = Config::Instance();'):].rsplit('}', 1)[0]
    frame = block(src['context'], '    bool Frame(ID3D12Resource* back,')
    start = frame.index('        struct HistoryGuard {')
    end = frame.index('historyGuard{*this,source};', start) + len('historyGuard{*this,source};')
    sections['HISTORY_GUARD'] = frame[start:end]
    start = frame.index('        namespace Pacing=Lemmylevni::FramePacing;')
    end = frame.index('        const bool useLayers=', start)
    sections['ADMISSION'] = frame[start:end]
    sections['F5_CLASS'] = block(src['f5_header'], 'class F5LegacyFlow {') + ';'
    # Observation hooks only: expose state and count object construction/destruction.
    sections['F5_CLASS'] = sections['F5_CLASS'].replace('class F5LegacyFlow {',
        'class F5LegacyFlow {\npublic:\n    F5LegacyFlow(){++counts.created;}\n    ~F5LegacyFlow(){++counts.destroyed;}\n', 1)
    sections['COUNTER_VIEW'] = block(src['f5'], 'D3D12_UNORDERED_ACCESS_VIEW_DESC CounterView(')
    for key, marker in {
        'F5_INIT_SAFETY': 'bool F5LegacyFlow::InitSafety(',
        'F5_INIT': 'bool F5LegacyFlow::Init(',
        'F5_SUBMITTED': 'bool F5LegacyFlow::Submitted(',
        'F5_POLL': 'bool F5LegacyFlow::PollSafety(',
        'F5_READ_CUT': 'bool F5LegacyFlow::ReadSceneCut(',
        'F5_RESET': 'void F5LegacyFlow::Reset(',
    }.items():
        sections[key] = block(src['f5'], marker)
    sections['FLOW_RESET'] = block(src['flow_header'], '    void Reset()')
    sections['TRUST_RESET'] = block(src['trust_header'], '    void Reset()')

    for key,marker in {'FLOW_TEX':'    struct Tex','FLOW_CONSTANTS':'    struct Constants','FLOW_SETTINGS':'    struct Settings'}.items():
        sections[key]=block(src['flow_header'],marker)+';'
    for key,marker in {
        'FLOW_CREATE':'bool OpticalFlowDx12::CreateTexture(',
        'FLOW_RELEASE':'void OpticalFlowDx12::ReleaseTextures(',
        'FLOW_SIZE':'bool OpticalFlowDx12::EnsureSize(',
        'FLOW_TRANSITION':'void OpticalFlowDx12::Transition(',
        'FLOW_PASS':'void OpticalFlowDx12::Pass(',
        'FLOW_DISPATCH':'bool OpticalFlowDx12::Dispatch(',
    }.items():sections[key]=block(src['flow_cpp'],marker)
    for key, marker in [('SCENE_TEX', '    struct Tex'), ('SCENE_CONSTANTS', '    struct Constants')]:
        sections[key] = block(src['scene_header'], marker) + ';'
    for key, marker in [('SCENE_TRANSITION', 'void SceneCutDx12::Transition('),
                        ('SCENE_PASS', 'void SceneCutDx12::Pass('),
                        ('SCENE_DETECT', 'bool SceneCutDx12::Detect(')]:
        sections[key] = block(src['scene_cpp'], marker).replace('SceneCutDx12::', '', 1)
    sections['FLAG_BARRIER'] = block(src['f5'], 'void Barrier(')
    sections['FLAG_COPY'] = block(src['f5'], 'if (auto flag=flow_.SceneCutFlag())')
    fc=src['flow_cpp'];start=fc.index('constexpr uint32_t kDescriptorsPerPass');end=fc.index('// The shaders are compiled',start)
    sections['FLOW_NAMESPACE_CONSTANTS']=fc[start:end]
    sections['BACKEND_SUBMIT']=block(src['backend_cpp'],'bool LmxxfBackend::SubmitOwnLists(')
    sections['IDLE_TRACKING']=idle_queue_tracking(src['backend_cpp'], src['backend_header'])
    sections['BACKEND_TYPES']='\n'.join(re.search(pattern,src['backend_header']).group() for pattern in [
        r'using BeforeOwnConsumer = [^;]+;',r'struct OwnSubmission \{[^}]+\};',r'using FinishOwnConsumer = [^;]+;'])
    sections['BACKEND_DECL']=re.search(r'bool SubmitOwnLists\([^;]+;',src['backend_header']).group()
    t=src['context'];start=t.index('guideWork.mayBeSubmitted=true;');end=t.index('bool neuralTimingAccepted=false;',start)
    sections['SUBMIT_BEGIN']=t[start:end]
    sections['SUBMIT_FAILURE']=block(t,'        if (!guideSubmissionProven)')
    start=t.index('const auto frameSignal=',end);end=t.index('if(guideSubmissionProven && useF5',start)
    sections['SUBMIT_SIGNAL']=t[start:end]
    end2=t.index('        if(guideSubmissionProven && lastGuideFrame.serial',end)
    sections['SUBMIT_GUIDE_ASSOCIATION']=t[end:end2]
    from f5_auto_ffx_fixture import render
    template = render(Path(__file__).with_name('f5_history_reuse_s9_fixture.cpp.in').read_text(), src['context'])
    from test_f5_preparation_hf6 import immediate_preparation
    template = template.replace("// @IMMEDIATE_PREPARATION@", immediate_preparation(root, "::ID3D12Device"))
    for k, v in sections.items():
        template = template.replace('// @'+k+'@', v)
        (out/(k.lower()+'.production.txt')).write_text(v+'\n')
    if '// @' in template:
        raise RuntimeError('Unreplaced production placeholder')
    unit, binary = out/'reproduction.cpp', out/'reproduction'
    unit.write_text(template)
    command = ['c++', '-include', str(root/'tests/host_progress_boundary_stub.h'), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-pthread',
        '-I'+str(root/'OptiScaler'), str(unit), '-o', str(binary)]
    c = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(c.stdout+c.stderr)
    cases = [('optical-cut-prefix', 0),
        ('steady', 0), ('direct-reset-retains-ready', 0),
        ('pending-no-recreation', 0), ('source-change-control', 0),
        ('post-pending-no-recreation', 0), ('generation-change-control', 0),
        ('missing-source-identity-control', 0), ('missing-source-generation-control', 0),
        ('dimension-reset-control', 0), ('dimension-reset-pending', 0),
        ('signature-depth-reset-control', 0), ('unsubmitted-recording-destroys', 0),
        ('failed-init-recreated-after-bypass', 0),
        ('failed-init-reset-cannot-retry', 0),
        ('queue-busy-reuses-pipeline', 0), ('bridge-bypass-reuses-pipeline', 0),
        ('submission-initial-refusal-rebuild',0),('submission-initial-refusal-barriers',0),
        ('submission-warmed-refusal-rebuild',0),('submission-refusal-awaits-fence',0),
        ('submission-enqueue-refused-both-lists-retain',0),
        ('submission-partial-quarantine',0),('submission-final-signal-quarantine',0),
    ]
    records = []
    if c.returncode == 0:
        runtime_env = dict(os.environ)
        for case, expected in cases:
            r = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=20, env=runtime_env)
            (out/(case+'.log')).write_text(r.stdout+r.stderr)
            behavior_match = r.returncode==expected
            records.append(dict(case=case, exit_code=r.returncode, expected_exit_code=expected,
                                matched_expected=behavior_match, output=r.stdout+r.stderr))
            print(case, 'exit='+str(r.returncode), 'expected='+str(expected), (r.stdout+r.stderr).strip())
    else:
        print(c.stderr)
    manifest = {
        'compile_command': command, 'compile_exit_code': c.returncode, 'cases': records,
        'passed': c.returncode==0 and len(records)==len(cases) and all(r['matched_expected'] for r in records),
        'source_hashes': {paths[k]: sha(v) for k, v in originals.items()},
        'extracted_section_hashes': {k: sha(v.encode()) for k, v in sections.items()},
        'source_unchanged': all((root/paths[k]).read_bytes()==v for k, v in originals.items()),
        'sanitizers': {'compiled': 'address,undefined', 'ASAN_OPTIONS': os.environ.get('ASAN_OPTIONS'), 'LSAN_OPTIONS': os.environ.get('LSAN_OPTIONS')},
        'windows_executed': False, 'gpu_executed': False, 'game_frequency_proven': False,
        'scope': 'Actual Context reset/follow/bypass/size/fence/admission and submission boundaries; actual backend SubmitOwnLists; actual F5 Init/Reset/readback/submission; actual OpticalFlow CreateTexture/ReleaseTextures/EnsureSize/Transition/Pass/Dispatch/Reset. Driver command execution and shader computation are boundary doubles; actual queued barriers are checked against creation/execution state. F5 remaining Record/trust/scene detector and Init internals remain modeled.',
        'measured_counts': 'Real F5 copy D3DCompile/CreateComputePipelineState/CreateRootSignature/CreateDescriptorHeap/CreateCommittedResource calls hit deterministic spies; no GPU latency is measured. Optical/trust Init counts are separate boundary calls, not their internal PSO counts.',
    }
    (out/'results.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return 0 if manifest['passed'] and manifest['source_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
