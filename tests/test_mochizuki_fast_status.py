"""Execute production GetInfo, early PrepareFrame exits and Vulkan-submit tail.

The GPU cannot be constructed in this test. Only device metadata and driver
return values are substituted; the status publishing and ABI-copy bodies are
extracted verbatim from production. No GPU or image-quality claim.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'


def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth = 0
    for token in re.finditer(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|[{}]', source[brace:], re.S):
        if token.group() == '{':
            depth += 1
        elif token.group() == '}':
            depth -= 1
            if depth == 0:
                return source[start:brace + token.end()]
    raise ValueError('unterminated production function ' + signature)


COMMON = r'''
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiInfoBytes.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStageTiming.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiCompletion.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h"
#include "OptiScaler/dlssnr/backend/LemmylevniFastStatus.h"
#include "OptiScaler/dlssnr/backend/lmxxf_runtime/LmxxfNrApi.h"
#include <array>
#include <bit>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
using DlssNr::MochizukiFast::Telemetry;
using MochizukiInfo::Bytes;
unsigned failures=0;
void check(bool ok,const char* message){std::printf("%s %s\n",ok?"PASS":"FAIL",message);failures+=!ok;}
int32_t Fail(int32_t code,const char*){return code;}
void SetError(const char*){}
uint64_t GetTickCount64(){return 1000;}
nr::lemmy_fast::Settings request(){nr::lemmy_fast::Settings s;s.on=true;return s;}
'''


class Status(unittest.TestCase):
    def run_fixture(self, name, source, expected=0):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(os.environ.get('H025_FAST_TEST_OUT', temp))
            folder.mkdir(parents=True, exist_ok=True)
            path, exe = folder / (name + '.cpp'), folder / name
            path.write_text(source)
            compile_result = subprocess.run(['g++', '-std=c++20', '-pthread', '-Wall', '-Wextra', '-Werror',
                '-I' + str(ROOT), str(path), '-o', str(exe)], capture_output=True, text=True)
            (folder / (name + '-compile.log')).write_text(compile_result.stdout + compile_result.stderr)
            self.assertEqual(compile_result.returncode, 0, 'HARNESS COMPILE ERROR: ' + compile_result.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            (folder / (name + '-run.log')).write_text(run.stdout + run.stderr)
            self.assertEqual(run.returncode, expected, run.stdout + run.stderr)

    def test_actual_get_info_preserves_older_abi_and_publishes_the_latest_frame(self):
        source = RUNTIME.read_text()
        code = COMMON + r'''
constexpr unsigned kHistorySamples=64;
struct Session {
    Telemetry fastTelemetry;
    DlssNr::MochizukiModel::Telemetry modelTelemetry;
    bool infoBuilding=false,failed=false;
    unsigned infoFrameWidth=1920,infoFrameHeight=1080,infoModelWidth=1920,infoModelHeight=1080,infoMaxPasses=3;
    unsigned motionRefused=0,historyCount=0,dispatches=30,infoReno=1;
    uint64_t frames=10,historyBits=0;
    float infoBuildSeconds=1,infoPrepEv=0,infoWhite=1;
    struct {bool rdna3=false,rdna3Aco=false;} vk;
    std::mutex errorMutex;char lastError[256]{};
    std::mutex statsMutex;MochizukiTiming::Window timingWindow;bool deviceLost=false;MochizukiCompletion::Telemetry<3> completion;
''' + function(source, '    void NetworkMs(') + function(source, '    void TimingInfo(') + r'''
};
namespace nr {struct Counter{unsigned load()const{return 0;}};Counter g_build_stage,g_build_pipes_done,g_build_pipes_total;}
''' + function(source, 'int32_t GetInfo(') + r'''
int main(){
    Session s;int runtime;auto plan=nr::lemmy_fast::plan(request(),3,&runtime,true);plan.note_recorded(true);
    auto generation=s.fastTelemetry.Begin(1000,123);s.fastTelemetry.Request(generation,request());
    s.fastTelemetry.Submitted(generation,plan,1,1000,true);
    const std::pair<unsigned,unsigned> cases[]={{4,4},{47,44},{55,48},{63,60},{319,64},{320,320},
        {351,348},{352,352},{355,352},{356,356},{359,356},{360,360},{364,364},{368,368},{372,368},
        {376,376},{380,376},{384,384},{388,384},{392,392},{395,392},{396,396},{400,400},
        {407,400},{408,408},{424,424},{491,424},{492,492},{559,492},{560,560},{564,564},
        {568,568},{575,568},{576,576},{584,584},{592,592},{600,600},{607,600},{608,608},{615,608},{616,616},{623,620},{624,624},{640,640},{671,664},{672,672},{719,712},{720,720},{727,724},{728,728},{731,728},{732,732},{735,732},{736,736},{800,800},{839,836},{840,840},{841,840},{844,844},{847,844},{848,848},{851,848},{852,852},{855,852},{856,856},{900,856}};
    for(auto [capacity,written]:cases){
        struct Buffer {MochizukiNrInfo info;unsigned char guard[128];} buffer;
        std::memset(&buffer,0xA5,sizeof buffer);buffer.info.struct_size=capacity;
        check(GetInfo(&s,&buffer.info)==LMXXF_NR_OK,"actual GetInfo accepts prefix capacity");
        check(buffer.info.struct_size==written,"actual GetInfo reports only whole historical/extended fields");
        const auto* bytes=reinterpret_cast<const unsigned char*>(&buffer);
        bool untouched=true;for(size_t i=written;i<sizeof buffer;++i)untouched&=bytes[i]==0xA5;
        check(untouched,"partial field and caller canary bytes remain unchanged");
        if(written>=352){
            using namespace DlssNr::LemmylevniFastStatus;
            check(Evaluate(request(),&buffer.info,true,true,1001).kind==(written>=392?Kind::Submitted:Kind::LegacyRuntime),
                  "reader requires complete extension before reporting submission");
        }
    }
    auto newer=s.fastTelemetry.Begin(1002,124);s.fastTelemetry.Block(newer,MOCHIZUKI_NR_FAST_UNSUPPORTED_INPUT,1002);
    s.fastTelemetry.Submitted(generation,plan,1,1003,true);
    MochizukiNrInfo latest{};latest.struct_size=sizeof latest;GetInfo(&s,&latest);
    check(latest.fast_frame_id==124&&latest.fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE&&latest.fast_real_passes==0,
          "GetInfo exposes latest refused frame instead of an older late success");
    nr::identity::LoadedModel loaded;s.modelTelemetry.Install(loaded,1920,1080,1920,1080,2);
    s.modelTelemetry.PrepareSettings({});MochizukiNrInfo metadata{};s.modelTelemetry.CopyTo(metadata);
    MochizukiTiming::Identity key{1,metadata.model_generation,metadata.model_settings_generation,1920,1080,2,3,0,true};
    s.timingWindow.Select(key);s.timingWindow.Add({key,7,124,9,1.5f,2.5f,true,true});
    for(unsigned i=0;i<10;++i){latest={};latest.struct_size=sizeof latest;GetInfo(&s,&latest);
        check(latest.stage_samples==1&&latest.bridge_samples==1&&latest.timing_completed_serial==9&&
              latest.timing_frame==124&&latest.timing_passes==2&&latest.timing_flags==3,
              "GetInfo publishes unique completed Stage/bridge identity without re-sampling");
        check(latest.gpu_ms_median==0&&latest.gpu_ms_p95==0,"legacy network duration remains unknown");}
    MochizukiCompletion::Identity completeId{1,7,124,metadata.model_generation,metadata.model_settings_generation,9};
    s.completion.Prepared(completeId,MochizukiCompletion::HostFrame,true);
    s.completion.Submitted(0,completeId,MochizukiCompletion::HostFrame,true);
    check(!s.completion.Complete(0,false,1004),"failed fence does not publish a completion");
    check(s.completion.Complete(0,true,1005),"successful existing fence publishes a completion");
    s.timingWindow=MochizukiTiming::Window{}; // timestamp queries/window unavailable
    GetInfo(&s,&latest);
    check(!latest.timing_flags && latest.completed_frame==124 && latest.completed_job==7 &&
          latest.completed_serial==9 && (latest.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED),
          "actual GetInfo completion identity survives missing timestamp queries");
    check(latest.prepared_reset_mask==MochizukiCompletion::HostFrame &&
          latest.completed_reset_mask==MochizukiCompletion::HostFrame,"actual GetInfo retains exact prepared/completed reset reasons");
    s.deviceLost=true;GetInfo(&s,&latest);check(!latest.timing_flags&&!latest.stage_samples&&
        !(latest.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED),"lost device hides stale completions");
    s.deviceLost=false;s.modelTelemetry.SettingsChanged();s.modelTelemetry.PrepareSettings({});GetInfo(&s,&latest);
    check(!latest.timing_flags&&!latest.stage_samples,"new prepared settings hide old completed class");
    return failures?1:0;
}
'''
        self.run_fixture('get-info', code)
        # Removing publication is a real regression that the executed consumer must catch.
        self.run_fixture('mutation-missing-publication', code.replace('s->fastTelemetry.CopyTo(info);', ''), 1)

    def test_actual_prepare_early_exits_clear_previous_submission(self):
        source = RUNTIME.read_text()
        full = function(source, 'int32_t PrepareFrameImpl(')
        prefix = full[:full.index("            // The frame's valid extent:")]
        tail = full[full.index('    s->PublishMemoryAdmissionStatus(memoryAdmissionRefused ? g_lastError : "");'):]
        production = (prefix + '            (void)prepareOnly;\n            return int32_t(LMXXF_NR_UNAVAILABLE);\n        });\n' +
                      tail + function(source, 'int32_t PrepareFrame('))
        code = COMMON + r'''
struct D3D12_RESOURCE_DESC{unsigned Format=1;};
struct ID3D12Resource{D3D12_RESOURCE_DESC desc;D3D12_RESOURCE_DESC GetDesc(){return desc;}};
struct Format{unsigned vk;};Format ColourFormat(unsigned f){return {f};}bool NeedsBlitCheck(unsigned){return false;}
std::string DataDirectory(){return "fixture";}std::string RootUtf8(const std::string& s){return s;}
namespace lemmy {struct Settings{nr::lemmy_fast::Settings fast;int interleaved=0,interleavedPreset=1;bool InterleavedOn()const{return false;}};struct File{void SetPath(const std::string&){}Settings Poll(){return {request()};}};File& TheFile(){static File file;return file;}}
const char* g_lastError="";
struct Session {Telemetry fastTelemetry;struct{bool device=true;}vk;bool failed=false;std::string memoryStatus;void PublishMemoryAdmissionStatus(const char* text){memoryStatus=text;}void FreeBuried(bool){}void DiscardRecoveryEvidence(){}bool Blittable(unsigned){return true;}};
template<class Fn>int32_t Guard(Session* s,Fn&& fn){return s->failed?LMXXF_NR_UNAVAILABLE:fn();}
''' + production + r'''
int main(){
    Session s;int runtime;auto p=nr::lemmy_fast::plan(request(),3,&runtime,true);p.note_recorded(true);
    auto prime=[&]{auto g=s.fastTelemetry.Begin(999,99);s.fastTelemetry.Request(g,request());s.fastTelemetry.Submitted(g,p,1,999,true);};
    auto assertBlocked=[&](unsigned reason){MochizukiNrInfo info{};s.fastTelemetry.CopyTo(info);
        check(info.fast_state==MOCHIZUKI_NR_FAST_UNAVAILABLE&&info.fast_reason==reason&&!info.fast_real_passes,
              "actual early exit replaces old Fast success with its reason");};
    LmxxfNrJob job{};job.struct_size=sizeof job;LmxxfNrFrameInfo frame{};frame.struct_size=sizeof frame;
    ID3D12Resource colour;frame.color=&colour;frame.color_width=1920;frame.color_height=1080;frame.frame_id=100;
    prime();PrepareFrame(&s,nullptr,&job);assertBlocked(MOCHIZUKI_NR_FAST_INVALID_INPUT);
    prime();s.vk.device=false;PrepareFrame(&s,&frame,&job);assertBlocked(MOCHIZUKI_NR_FAST_SESSION_NOT_READY);s.vk.device=true;
    prime();frame.color_width=0;PrepareFrame(&s,&frame,&job);assertBlocked(MOCHIZUKI_NR_FAST_INVALID_INPUT);frame.color_width=1920;
    prime();colour.desc.Format=0;PrepareFrame(&s,&frame,&job);assertBlocked(MOCHIZUKI_NR_FAST_UNSUPPORTED_INPUT);colour.desc.Format=1;
    prime();s.failed=true;PrepareFrame(&s,&frame,&job);assertBlocked(MOCHIZUKI_NR_FAST_SESSION_FAILED);
    return failures?1:0;
}
'''
        self.run_fixture('prepare-early', code)
        mutation = re.sub(r's \? s->fastTelemetry\.Begin\(GetTickCount64\(\),\s*info && info->struct_size >= 64 \? info->frame_id : 0\) : 0', '0', code)
        self.assertNotEqual(code, mutation, 'HARNESS mutation location missing')
        self.run_fixture('mutation-missing-new-frame-reset', mutation, 1)

    def test_actual_submit_tail_does_not_promote_recording_or_skipped_submits(self):
        source = RUNTIME.read_text()
        body = function(source, '    void RunNetwork(')
        tail = body[body.index('        VkCheck(vkEndCommandBuffer'):body.rindex('    }')]
        code = COMMON + r'''
namespace MochizukiTiming {uint64_t ClockNs(){return 100;}}
int vkEndCommandBuffer(int){return 0;}void VkCheck(int r,const char*){if(r)throw std::runtime_error("driver");}
void Check(int r,const char*){if(r)throw std::runtime_error("queue");}
namespace nr {template<class...T>void logf(const char*,T...) {}}
struct Submission{uint64_t produced=0,finished=0;bool followed=false,signalled=false,submitted=false;};
struct Queue {int signalResult=0,waitResult=0;int Signal(int,uint64_t){return signalResult;}int Wait(int,uint64_t){return waitResult;}};
struct Fixture {
    struct Runtime {unsigned meterSubmits=0;void SubmittedComposition(int){++meterSubmits;}} nativeRuntime;
    Runtime* runtime=&nativeRuntime;
    Telemetry fastTelemetry;uint64_t producedValue=0,finishedValue=0,lastSignalled=0,frames=0,lastInterleavedLog=0;
    struct{uint64_t dropSubmitAt=0;}hooks;struct{int fence=1;}toVk,fromVk;
    bool inFlight[1]{};int done[1]{},submitResult=0;unsigned submits=0;
    uint64_t timingSerial=0,jobGen=1,timingSession=1;MochizukiCompletion::Telemetry<1> completion;bool timingStage[1]{};MochizukiTiming::Pending timingPending[1];
    struct {bool available=true;bool Available()const{return available;}}timingQueries;
    struct{nr::lemmy_fast::FramePlan fastPlan;uint64_t fastAttempt=0,frameId=1,modelGeneration=2,settingsGeneration=3;struct{bool apply_model=true;unsigned passes=1;}controls;}job;
    int Follow(Queue*){return 0;}int Submit(int,uint64_t,uint64_t,int){++submits;return submitResult;}void Submitted(uint64_t,uint64_t){}
    void Run(Queue* producer,uint64_t call,uint32_t observedPasses){int c=1;unsigned slot=0;const uint32_t actualResetReasons=0;const bool actualReset=false;Submission sub;struct{bool submitted=false;int ticket=0;}nrRecording;MochizukiTiming::Identity timingIdentity{1,2,3,1920,1080,observedPasses,1,0,true};
''' + tail + r'''
    }
};
int main(){
    for(unsigned scenario=0;scenario<7;++scenario){
        Fixture s;Queue q;int runtime;s.job.fastPlan=nr::lemmy_fast::plan(request(),3,&runtime,true);
        s.job.fastAttempt=s.fastTelemetry.Begin(999,1);s.fastTelemetry.Request(s.job.fastAttempt,request());
        s.fastTelemetry.Prepared(s.job.fastAttempt,s.job.fastPlan,999);
        if(scenario!=1)s.job.fastPlan.note_recorded(true);
        if(scenario==2)s.hooks.dropSubmitAt=1;
        if(scenario==3)s.submitResult=-1;
        if(scenario==4)q.waitResult=-1;
        if(scenario==5)s.job.controls.apply_model=false;
        if(scenario==6)s.timingQueries.available=false;
        try{s.Run(&q,1,scenario==1||scenario==5?0:1);}catch(const std::exception&){}
        check(s.nativeRuntime.meterSubmits==unsigned(scenario!=2&&scenario!=3),
              "meter readback confirms only a real accepted GPU submission");
        check(s.timingPending[0].Armed()==(scenario!=2&&scenario!=3&&scenario!=6),
              "timing arms only on real submit, including post-submit D3D wait failure");
        MochizukiNrInfo info{};s.fastTelemetry.CopyTo(info);
        check((info.fast_state==MOCHIZUKI_NR_FAST_SUBMITTED)==(scenario==0||scenario==6),
              "actual submit publishes Fast only after recording, real submit and output application");
        s.completion.CopyTo(info,false);
        check(!(info.completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_COMPLETED),"submit alone never publishes GPU completion");
        check(s.completion.Complete(0,true,1001)==(scenario!=2&&scenario!=3),
              "actual submit arms completion independently of queries; skipped/failed submit cannot complete");
        if(scenario==2)check(!s.submits&&info.fast_reason==MOCHIZUKI_NR_FAST_NOT_SUBMITTED,
                            "drop-submit hook does not fabricate active status");
    }
    return failures?1:0;
}
'''
        self.run_fixture('submit-tail', code)
        self.run_fixture('mutation-assumed-submission', code.replace('nrRecording.submitted);', 'true);'), 1)
        self.run_fixture('mutation-completion-needs-queries',
                         code.replace('completion.Submitted(slot,', 'if(timingQueries.Available()) completion.Submitted(slot,'), 1)


if __name__ == '__main__':
    unittest.main()
