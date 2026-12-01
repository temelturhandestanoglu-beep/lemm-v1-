#!/usr/bin/env python3
"""Native production SL table tests and extracted legacy defect reproduction."""
import pathlib, subprocess, tempfile, sys
from test_sl_tag_inventory116 import run_inventory
ROOT=pathlib.Path(__file__).resolve().parents[1]
def function(text, signature):
    start=text.index(signature); brace=text.index('{',start); depth=1; end=brace+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}'); end+=1
    return text[start:end]
def run(code,args=()):
    with tempfile.TemporaryDirectory() as td:
        source=pathlib.Path(td)/'test.cpp'; exe=pathlib.Path(td)/'test';source.write_text(code)
        subprocess.run(['g++','-std=c++20','-O2','-ffast-math','-Wall','-Wextra','-Werror','-pthread','-I',str(ROOT/'tests/sl_native103_shims'),'-I',str(ROOT),'-I',str(ROOT/'OptiScaler'),str(source),'-o',str(exe)],check=True)
        return subprocess.run([str(exe),*args],timeout=20).returncode
if '--baseline' in sys.argv:
    old=subprocess.check_output(['git','show','666b52b0f695e9a3054d7170a0a5d69ba7cc9c99:OptiScaler/inputs/FG/Streamline_Inputs.cpp'],cwd=ROOT,text=True)
    code='''#include <cstdint>
#include <mutex>
#include <cassert>
#define LOG_TRACE(...) ((void)0)
struct IFGFeature { uint64_t count=1; void SetFrameCount(uint64_t n){count=n;} };
struct State { IFGFeature fg; static State& Instance(){static State s;return s;} IFGFeature* CurrentFG(){return &fg;} };
struct Sl_Inputs {std::mutex _frameBoundaryMutex;bool _isFrameFinished=false;uint32_t _lastPresentFrameId=0;void markPresent(uint64_t);};
'''+function(old,'void Sl_Inputs::markPresent')+'''
int main(){Sl_Inputs s;s.markPresent(100);assert(State::Instance().fg.count==1 && "game token must not overwrite local source serial");}
'''
    rc=run(code);print('baseline child exit',rc,flush=True)
    sys.exit(0 if rc==0 else 1)
if '--fix3-f2' in sys.argv or '--fix2-f1' in sys.argv or any(arg.startswith('--fix1-i') for arg in sys.argv):
    production=(ROOT/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
    body=production[production.index('struct Sl_Inputs::ModernState'):]
    hooks=(ROOT/'OptiScaler/hooks/Streamline_Hooks.cpp').read_text()
    hook=function(hooks,'sl::Result StreamlineHooks::hkslSetTag(').replace('State::Instance().slFGInputs','(*activeInput)')
    fixture=(ROOT/'tests/xefg_streamline_input_140_fix1.inc').read_text().replace('PRODUCTION_GLOBAL_HOOK',hook)
    which='5' if '--fix3-f2' in sys.argv else ('4' if '--fix2-f1' in sys.argv else next(arg[-1] for arg in sys.argv if arg.startswith('--fix1-i')))
    sys.exit(run('#include "tests/xefg_streamline_input_140_runtime.h"\n'+body+'\n'+fixture,[which]))
rc=run((ROOT/'tests/xefg_streamline_input_140.cpp').read_text())
if rc: sys.exit(rc)
production=(ROOT/'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
body=production[production.index('struct Sl_Inputs::ModernState'):]
code='#include "tests/xefg_streamline_input_140_runtime.h"\n'+body+'\n'+(ROOT/'tests/xefg_streamline_input_140_adapter.inc').read_text()
rc=run(code)
if rc:sys.exit(rc)
xefg=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
header=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.h').read_text()
seam=function(xefg,'bool XeFG_Dx12::SetSourceInfiniteDepth(')
note=function(header,'void NoteSdkIdAttempt(')
code='''#include <cassert>
#include <shared_mutex>
#include <mutex>
#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#define BUFFER_COUNT 4
struct XeFG_Dx12{uint64_t _admissionEpoch=1,_frameCount=1;uint32_t _sdkIdHighWatermark=0;std::shared_mutex _resourceMutex[4];xefg::SlotAdmission _admissionSlots[4];
NOTE
bool SetSourceInfiniteDepth(const xefg::FrameKey&,bool);};
'''.replace('NOTE',note)+seam+'''
int main(){XeFG_Dx12 f;xefg::FrameKey key{1,1,1,100};auto& slot=f._admissionSlots[1];slot.key=key;slot.tagged=xefg::Depth|xefg::Motion;
 assert(f.SetSourceInfiniteDepth(key,true)&&slot.infinite);auto old=key;++old.epoch;assert(!f.SetSourceInfiniteDepth(old,false)&&slot.infinite);
 slot.attempted=true;assert(!f.SetSourceInfiniteDepth(key,false)&&slot.infinite);slot.attempted=false;++f._frameCount;assert(f.SetSourceInfiniteDepth(key,false));
 f._frameCount+=BUFFER_COUNT;assert(!f.SetSourceInfiniteDepth(key,true));
 f.NoteSdkIdAttempt(100);f.NoteSdkIdAttempt(0);f.NoteSdkIdAttempt(99);assert(f._sdkIdHighWatermark==100);f.NoteSdkIdAttempt(UINT32_MAX);assert(f._sdkIdHighWatermark==UINT32_MAX);
}
'''
rc=run(code)
if rc:sys.exit(rc)
assert '_sdkIdHighWatermark = 0' not in function(xefg,'void XeFG_Dx12::ResetPublishedState(')
assert xefg.count('_sdkIdHighWatermark = 0')==1
assert '_sdkIdHighWatermark = 0' in function(xefg,'bool XeFG_Dx12::CreateSwapchainContext(')
print('PASS actual exact constants completion / source-stale-attempted guards / SDK attempt watermark and reset boundary')
if rc:sys.exit(rc)
hooks=(ROOT/'OptiScaler/hooks/Streamline_Hooks.cpp').read_text()
bodies='\n'.join(function(hooks,sig) for sig in ['sl::Result StreamlineHooks::hkslSetTag(', 'sl::Result StreamlineHooks::hkslSetTagForFrame(', 'sl::Result StreamlineHooks::hkslSetConstants('])
fixture=(ROOT/'tests/xefg_streamline_input_140_hooks.inc').read_text().replace('PRODUCTION_BODIES',bodies)
rc=run(fixture)
if rc:sys.exit(rc)
print('PASS actual SL hooks: original calls/results, RR probes before scoped metadata, null/backbuffer, quirk-skip, legacy and other-provider routes')
if rc:sys.exit(rc)
submission=(ROOT/'OptiScaler/dlssnr/submission/SubmissionHooks.h').read_text()
bodies='\n'.join(function(submission,sig) for sig in ['inline slxefg::RecordingBook::Batch CaptureSlSubmission(', 'inline void CompleteSlSubmission(', 'inline void ExecuteExpanded(', 'inline void WINAPI hkExecuteCommandLists('])
bodies=bodies.replace('inline void ExecuteExpanded(',function(submission,'struct LogicalUseSubmission103')+';\ninline void ExecuteExpanded(',1)
fixture=(ROOT/'tests/xefg_streamline_input_140_submission.inc').read_text().replace('PRODUCTION_BODIES',bodies)
depth_submission=(ROOT/'OptiScaler/dlssnr/amd/DepthSubmission.h').read_text()
fixture=fixture.replace('PRODUCTION_PHYSICAL_EXECUTE',function(depth_submission,'inline void PhysicalExecute('))
fixture=fixture.replace('PRODUCTION_TEMPORAL_PHYSICAL_SCOPE',function(depth_submission,'class TemporalPhysicalScope104')+';')
rc=run(fixture)
if rc:sys.exit(rc)
print('PASS actual existing execute seams: unsplit forwarding once, split success/failure, direct queue, passive observer owners retained')
hook=function(hooks,'sl::Result StreamlineHooks::hkslSetTag(').replace('State::Instance().slFGInputs','(*activeInput)')
fixture=(ROOT/'tests/xefg_streamline_input_140_fix1.inc').read_text().replace('PRODUCTION_GLOBAL_HOOK',hook)
rc=run('#include "tests/xefg_streamline_input_140_runtime.h"\n'+body+'\n'+fixture,['0'])
sys.exit(rc or run_inventory())
