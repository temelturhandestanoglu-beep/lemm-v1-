"""Execute the real NewRecording body at a controlled successful lifecycle boundary."""
from pathlib import Path
import argparse
import subprocess
import sys

p=argparse.ArgumentParser()
p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[2])
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
sys.path.insert(0,str(a.repo/'tests/native_pending_gpu21'))
from prepare import extract
raw=(a.repo/'OptiScaler/dlssnr/amd/DepthSubmission.h').read_bytes()
start,end=extract(raw,b'inline void NewRecording(')
body=raw[start:end].decode()
unit=r'''
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
struct ID3D12GraphicsCommandList {};
inline unsigned internalDepth=0,resetCalls=0,orderingResets=0,score=12;
inline std::atomic<uint64_t> recordingEpoch{1};
inline std::atomic<unsigned> taggedCount{};
struct Targets { bool Matches(ID3D12GraphicsCommandList*) const {return true;} } targets;
inline std::atomic<const Targets*> listTargets{&targets};
inline void ResetScore(ID3D12GraphicsCommandList*) {score=0;}
inline std::atomic<void(*)(ID3D12GraphicsCommandList*)> recordingObserver{ResetScore};
inline void ResetOrdering(ID3D12GraphicsCommandList*) {++orderingResets;}
inline std::atomic<void(*)(ID3D12GraphicsCommandList*)> recordingResetObserver{ResetOrdering};
struct NativeRecord { static void Reset(ID3D12GraphicsCommandList*,bool) {++resetCalls;} };
'''+body+r'''
int main(){
 ID3D12GraphicsCommandList reusedAddress;
 NewRecording(&reusedAddress);
 if(resetCalls!=1 || score!=0){std::printf("creation_score=%u resets=%u\n",score,resetCalls);return 1;}
 score=8;internalDepth=1;NewRecording(&reusedAddress);
 assert(resetCalls==1 && score==8 && orderingResets==2);
 internalDepth=0;recordingEpoch=0;taggedCount=0;NewRecording(&reusedAddress);
 assert(resetCalls==1 && score==8 && orderingResets==3);
 NewRecording(nullptr);assert(orderingResets==3);
 std::puts("PASS observed recording resets recycled-address score; ordering reset also observes internal/disabled-depth lists");
}
'''
a.out.mkdir(parents=True,exist_ok=False)
cpp=a.out/'boundary.cpp';cpp.write_text(unit)
exe=a.out/'boundary'
subprocess.run(['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-fsanitize=undefined',str(cpp),'-o',str(exe)],check=True)
raise SystemExit(subprocess.run([str(exe)]).returncode)
