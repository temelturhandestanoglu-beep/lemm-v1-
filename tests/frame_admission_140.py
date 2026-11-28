#!/usr/bin/env python3
"""CPU execution of production observed-work publication and owned-list ordering.
API doubles stand in for command recording/queues; no hardware execution claim.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--mutation',choices=['planned-count','legacy-capability','pass-mismatch'])
args=parser.parse_args()
ROOT = Path(__file__).resolve().parents[1]
RUNTIME = (ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
def between(text, start, end):
    p=text.index(start)
    return text[p:text.index(end,p)]
def function(text, start):
    p=text.index(start); b=text.index('{',p); depth=1
    for i in range(b+1,len(text)):
        depth+=(text[i]=='{')-(text[i]=='}')
        if not depth:return text[p:i+1]
    raise ValueError(start)
with tempfile.TemporaryDirectory() as d:
    temp=Path(d)
    branches=between(RUNTIME,'        bool actualReset=job.reset;\n        if (runtime->reno) {','        const float prepEv = runtime->RecordMeter')
    publish=between(RUNTIME,'        if (call == hooks.dropSubmitAt)','        ++frames;')
    reset_observation=between(RUNTIME,'        const uint32_t actualResetReasons=job.resetReasons |','        const MochizukiTiming::Identity timingIdentity')
    (temp/'runtime.inc').write_text(branches+reset_observation+publish)
    (temp/'reno.inc').write_text(function(RUNTIME,'    bool RecordReno('))
    (temp/'retire.inc').write_text(function(RUNTIME,'int32_t Retire('))
    stage=(ROOT/'third_party/mochizuki/windows/src/core/nr_renodx.cpp').read_text()
    (temp/'stage-skip.inc').write_text(function(stage,'        if (v6 && transfer <= 0.f && color <= 0.f)'))
    present=(ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    start=present.index('const bool colourSupported=')
    colour=present[start:present.index(';',start)+1]
    (temp/'colour.inc').write_text(colour)
    (temp/'decision.inc').write_text(between(present,'            modelAdmitted=applyModel', '            if (foveated'))
    (temp/'consumer.inc').write_text(between(present,'            if (modified && applyModel','            if (record && mochizuki)'))
    (temp/'quarantine.inc').write_text(between(present,'        if (frameSubmissionUnconfirmed)\n','        const auto completed = fence'))
    backend=(ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    (temp/'submit.inc').write_text(function(backend,'bool LmxxfBackend::SubmitOwnLists('))
    if args.mutation:
        file, before, after = {
            'planned-count': ('runtime.inc','job.fastPlan, observedPasses,','job.fastPlan, job.controls.passes,'),
            'legacy-capability': ('submit.inc','(api->getFeatures()&MOCHIZUKI_NR_FEATURE_OBSERVED_WORK)','true'),
            'pass-mismatch': ('consumer.inc','residualHistory.passes == proof->fast_real_passes &&','true &&'),
        }[args.mutation]
        target=temp/file;source=target.read_text()
        assert before in source, 'mutation anchor must exist'
        target.write_text(source.replace(before,after))
    exe=temp/'admission'
    subprocess.run([os.environ.get('CXX','g++'),'-include',str(ROOT/'tests/host_progress_boundary_stub.h'),'-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie','-I',str(temp),'-I',str(ROOT),'-I',str(ROOT/'external/vulkan/include'),str(ROOT/'tests/frame_admission_140.cpp'),'-o',str(exe)],check=True)
    subprocess.run([exe],check=True)
