#!/usr/bin/env python3
"""Execute production pre-SR submit/consumer with scalar command and runtime doubles."""
from pathlib import Path
import os, subprocess, tempfile, argparse
ROOT=Path(__file__).resolve().parents[1]
def between(text,start,end):
    p=text.index(start);return text[p:text.index(end,p)]
def function(text,start):
    p=text.index(start);b=text.index('{',p);depth=1
    for i in range(b+1,len(text)):
        depth+=(text[i]=='{')-(text[i]=='}')
        if not depth:return text[p:i+1]
    raise ValueError(start)
parser=argparse.ArgumentParser();parser.add_argument('--mutation',choices=['legacy-capability','recorded-pointer','pass-mismatch','fifo-skip','duplicate-gap','stale-gap-consume','lost-runtime-reset','require-timing-info']);parser.add_argument('--baseline',action='store_true');args=parser.parse_args()
bridge=(ROOT/'OptiScaler/dlssnr/amd/AmdBridge.cpp').read_text()
backend=(ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
runtime=(ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
assert 'RecordGame(' in bridge, 'pre-SR must record private work on owned native lists'
assert 'AdmittedModel(preparedIdentity, proof, inputAt)' in bridge
with tempfile.TemporaryDirectory() as d:
    temp=Path(d)
    (temp/'runtime.inc').write_text(between(runtime,'        bool actualReset=job.reset;\n        if (runtime->reno) {','        const float prepEv = runtime->RecordMeter')+between(runtime,'        const uint32_t actualResetReasons=job.resetReasons |','        const MochizukiTiming::Identity timingIdentity')+between(runtime,'        if (call == hooks.dropSubmitAt)','        ++frames;'))
    (temp/'reno.inc').write_text(function(runtime,'    bool RecordReno('))
    stage=(ROOT/'third_party/mochizuki/windows/src/core/nr_renodx.cpp').read_text()
    (temp/'stage-skip.inc').write_text(function(stage,'        if (v6 && transfer <= 0.f && color <= 0.f)'))
    driver=(ROOT/'tests/frame_admission_140.cpp').read_text()
    (temp/'runtime-driver.inc').write_text(driver[:driver.index('constexpr int LMXXF_NR_OK=0;')])
    (temp/'game-submit.inc').write_text(function(backend,'bool LmxxfBackend::SubmitGameLists('))
    (temp/'record.inc').write_text(function(backend,'ID3D12Resource* LmxxfBackend::FinishRecord(').replace('LmxxfBackend::','Recorder::')+'\n'+function(backend,'void LmxxfBackend::ListRecycled(').replace('LmxxfBackend::','Recorder::'))
    api_header=(ROOT/'OptiScaler/dlssnr/backend/lmxxf_runtime/LmxxfNrApi.h').read_text()
    (temp/'runtime-cancel.inc').write_text(function(api_header,'    enum LmxxfNrJobState')+';\n'+
        function(runtime,'int32_t CancelUnsubmitted(')+'\n'+function(runtime,'int32_t ResetHistory('))
    hooks=(ROOT/'OptiScaler/dlssnr/submission/SubmissionHooks.h').read_text()
    (temp/'expanded.inc').write_text(between(hooks,'struct BatchNotifications','// Expand proxies in a batch')+
        function(hooks,'inline slxefg::RecordingBook::Batch CaptureSlSubmission(')+
        function(hooks,'inline void CompleteSlSubmission(')+function(hooks,'struct LogicalUseSubmission103')+';\n'+function(hooks,'inline void ExecuteExpanded('))
    cut=(ROOT/'OptiScaler/dlssnr/backend/LmxxfEvaluateCut.h').read_text()
    (temp/'cut.inc').write_text(between(cut,'using EnqueueHipFn','// QI for ILogicalCommandList')+between(cut,'inline void SetPendingEnqueue(','struct EnqueueDiagnostic'))
    # The historical negative control is optional; current-source regression tests
    # must also work in shallow/release clones without that ancient object.
    if args.baseline:
        baseline=subprocess.check_output(['git','show','8b720cd5ebcdc04dab464af78d8e2bf61f375932:OptiScaler/dlssnr/amd/AmdBridge.cpp'],cwd=ROOT,text=True)
        (temp/'legacy-effects.inc').write_text(between(baseline,'    if (replacement && personWanted && personReady)','    if (neuralTimer)'))
    pool=(ROOT/'OptiScaler/dlssnr/amd/PreSrGameSubmission.h').read_text()
    stage_header=(ROOT/'OptiScaler/dlssnr/amd/ExplicitStage.h').read_text()
    (temp/'explicit-stage.inc').write_text(function(stage_header,'struct ExplicitStage')+';')
    run = function(bridge, 'static bool Run(ID3D12GraphicsCommandList*')
    (temp/'stage-serial.inc').write_text(run.split('    std::lock_guard frameGuard(frameMutex);\n',1)[1].split('    DlssNr::Backend::LmxxfProbe::CurrentEvidence()',1)[0])
    (temp/'stage-duplicate.inc').write_text(function(pool,'    bool HasStageRecording('))
    (temp/'reset.inc').write_text(between(bridge,'    event.sourceResetKnown = params->Get(NVSDK_NGX_Parameter_Reset, &reset)','    params->Get(NVSDK_NGX_Parameter_MV_Scale_X'))
    (temp/'runtime-pending-reset.inc').write_text(between(runtime.split('            s->infoWhite.store(white, std::memory_order_relaxed);',1)[1],'            if (mf.vk)','            {std::lock_guard stats(s->statsMutex);'))
    (temp/'runtime-reset.inc').write_text(between(backend,'    // mochizuki has a switch of its own.','    if(ownLists && !Lmxxf()'))
    guides=(ROOT/'OptiScaler/dlssnr/backend/MochizukiGuides.h').read_text()
    (temp/'runtime-depth-format.inc').write_text(function(guides,'    static bool RuntimeTakesDepth('))
    (temp/'foveation-jitter.inc').write_text(function(bridge,'        if (jitterHistory && haveFoveationJitter'))
    (temp/'pool-methods.inc').write_text('\n'.join(function(pool,anchor) for anchor in ('    template<class F> void Each(', '    static bool Reusable(', '    static bool Done(', '    bool Quiescent()', '    bool Begin(', '    void Submitting(', '    void Submitted(', '    void Recycled(')))
    person=(ROOT/'OptiScaler/dlssnr/person/PersonPartition.h').read_text()
    (temp/'person-proof.inc').write_text(function(person,'    void RequireSubmissionProof(')+'\n'+function(person,'    void CancelRecorded('))
    (temp/'source-flags.inc').write_text(between(bridge,'    auto haveFlags = params->Get(NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags','    // NGX applies the exposure'))
    consumer=between(bridge,'                    const auto& preparedIdentity=deferred->identity;','                });')
    (temp/'game-consumer.inc').write_text(consumer)
    if args.mutation=='fifo-skip':
        target=temp/'OptiScaler/dlssnr/amd/PreSrSubmissionState.h';target.parent.mkdir(parents=True)
        state=(ROOT/'OptiScaler/dlssnr/amd/PreSrSubmissionState.h').read_text()
        state=state.replace('#include "FoveationLifetime.h"','#include "'+str(ROOT/'OptiScaler/dlssnr/amd/FoveationLifetime.h')+'"')
        assert 'return ready(next);' in state
        target.write_text(state.replace('return ready(next);','return ready(next)||ready((next+1)%count)||ready((next+2)%count);'))
    elif args.mutation=='require-timing-info':
        game=temp/'game-submit.inc'
        game.write_text(game.read_text().replace('MOCHIZUKI_NR_INFO_COLOUR_BYTES','sizeof proof'))
        relative=Path('OptiScaler/dlssnr/amd/PresentContinuity.h')
        target=temp/relative
        target.parent.mkdir(parents=True)
        state=(ROOT/relative).read_text().replace('MOCHIZUKI_NR_INFO_COLOUR_BYTES','sizeof(MochizukiNrInfo)')
        for name in ('NrSourceDetailLifetime.h','../backend/mochizuki_runtime/MochizukiNrControls.h'):
            state=state.replace(f'#include "{name}"',f'#include "{(ROOT/relative.parent/name).resolve()}"')
        target.write_text(state)
    elif args.mutation:
        file,before,after={
          'stale-gap-consume':('game-consumer.inc','if(stageGapReset && stageGap==stageHistoryGap)stageHistoryAcceptedGap=stageGap;','if(stageGapReset)stageHistoryAcceptedGap=stageHistoryGap;'),
          'lost-runtime-reset':('runtime-pending-reset.inc','s->resetPending.Request(MochizukiCompletion::NoMotion |\n                    (info->reset ? MochizukiCompletion::HostFrame : 0u));','s->resetPending.Request(0);'),
          'duplicate-gap':('stage-serial.inc','    ++runSerial;',''),
          'legacy-capability':('game-submit.inc','(api->getFeatures() & MOCHIZUKI_NR_FEATURE_OBSERVED_WORK)','true'),
          'recorded-pointer':('game-consumer.inc','NrDiag::ModelAdmission(applyModel,epoch==preSrEpoch,\n                        AmdPresentExperimental::AdmittedModel(preparedIdentity, proof, inputAt))','(deferred->result ? NrDiag::Reason::Admitted : NrDiag::Reason::ProofUnavailable)'),
          'pass-mismatch':('game-consumer.inc','preSrHistory.passes==proof->fast_real_passes &&','true &&'),
        }[args.mutation]
        p=temp/file;s=p.read_text();assert before in s;p.write_text(s.replace(before,after)+('    ++runSerial;\n' if args.mutation=='duplicate-gap' else ''))
    exe=temp/'pre-sr'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie','-pthread',*(['-DPRE_SR_LEGACY_BASELINE'] if args.baseline else []),'-I',str(temp),'-I',str(ROOT),'-I',str(ROOT/'tests'),'-I',str(ROOT/'tests/sl_native103_shims'),'-I',str(ROOT/'external/vulkan/include'),str(ROOT/'tests/pre_sr_admission_140.cpp'),'-o',str(exe)],check=True)
    subprocess.run([exe],check=True)
