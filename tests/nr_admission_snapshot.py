"""Post-submit reporting reuses the snapshot read before deferred consumer recording."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
s=(root/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
a=s.index('        observation.submitUs=NC::ElapsedUs(submitStart);');a=s.index('\n',a)+1
b=s.index('        if (!guideSubmissionProven)',a);block=s[a:b]
source=r'''
#include <cstdint>
#include <cstddef>
#include <cassert>
#include <string>
#include <cstdio>
#include "OptiScaler/dlssnr/amd/PresentContinuity.h"
using AmdPresentExperimental::AdmittedModel;
namespace NC {enum class Outcome {SubmittedUnknown,SubmissionFailed,SubmittedReal,SubmittedBypass};
struct Observation {Outcome outcome=Outcome::SubmittedUnknown;bool resultKnown=false;std::uint64_t at=100,resultInputAt=0,resultFrame=0;};}
namespace Telemetry {struct ModelIdentity {static unsigned FromInfo(const MochizukiNrInfo& i){return unsigned(i.fast_frame_id);}};}
struct Runtime {unsigned reads=0;bool success=true;MochizukiNrInfo value;
 bool ReadMochizukiInfo(MochizukiNrInfo& out){++reads;out=value;return success;}
 std::string Status(){return "failure";}};
void probe(bool measure,bool neural,bool producer,bool modified,bool neuralEnqueued,bool readable,unsigned passes){
 Runtime runtime;runtime.success=readable;auto* mochizuki=&runtime;
 MochizukiNrInfo submissionInfo{};submissionInfo.struct_size=sizeof submissionInfo;
 submissionInfo.fast_real_passes=passes;submissionInfo.fast_frame_id=5;submissionInfo.fast_observed_tick=100;
 submissionInfo.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;submissionInfo.model_generation=2;submissionInfo.model_settings_generation=3;
 AmdPreSr::NrSourceDetail::FrameIdentity preparedIdentity{1,1,2,3,5};
 bool submissionInfoValid=readable&&neuralEnqueued;
 bool modelAdmitted=submissionInfoValid&&AdmittedModel(preparedIdentity,&submissionInfo,100);
 void* result=modified?&runtime:nullptr;NC::Observation observation;std::string observationDetail;
 unsigned frameModel=0;std::uint64_t previousRuntimeFrame=4;
 BLOCK
 const unsigned expected=0; // Consumer already received the one immutable snapshot.
 if(runtime.reads!=expected){std::fprintf(stderr,"FAIL runtime info reads: %u, expected %u\n",runtime.reads,expected);std::abort();}
 if(neural&&producer&&modified&&neuralEnqueued&&readable){assert(observation.resultKnown==(passes>0));assert(observation.resultFrame==(passes?5:0));}
 if(measure&&result&&neuralEnqueued&&readable){assert(neuralTimingAccepted==(passes>0));assert(frameModel==(passes?5:0));}
 if(!readable)assert(!observation.resultKnown&&!neuralTimingAccepted);
}
int main(){
 for(bool measure:{false,true})for(bool readable:{false,true})for(unsigned passes:{0u,1u,3u})probe(measure,true,true,true,true,readable,passes);
 probe(true,true,true,true,false,true,1);probe(true,true,true,false,true,true,1);
 probe(true,false,false,false,false,true,1);puts("PASS actual post-submit admission/timing reuse the deferred consumer snapshot without a second runtime read");
}
'''.replace('BLOCK',block)
with tempfile.TemporaryDirectory() as td:
 p=Path(td);(p/'test.cpp').write_text(source);subprocess.run(['g++','-std=c++20','-O2','-I'+str(root),str(p/'test.cpp'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True)
