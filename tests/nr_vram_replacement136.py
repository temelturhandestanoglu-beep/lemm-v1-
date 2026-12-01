"""Compile the actual admission/replacement statements with deterministic VRAM measurements."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1];s=(root/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
a=s.index('    bool VramAdmits(');b=s.index('\n    // Passthrough',a);admit=s[a:b]
a=s.index('    bool AdmitNetwork(');b=s.index("    // True once a network",a);flow=s[a:b]
a=s.index('    UINT64 NetworkNeed(');b=s.index('    // Called only for a matching hold',a);network_need=s[a:b]
code=r'''
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/VramPressure.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiMemoryStatus.h"
#include <atomic>
#include <memory>
#include <vector>
#include <string>
#include <cstdio>
#include <cassert>
using UINT=unsigned;using UINT64=std::uint64_t;constexpr UINT64 MB=1ull<<20;
UINT64 GetTickCount64(){return 1;}namespace nr{template<class...T>void logf(T...){}}
struct K {UINT width=1920,height=1080;UINT64 bytes=0;UINT renoInterleavedPasses=0,renoInterleavedPreset=0;};
struct G {UINT width=1920;bool operator==(const G&)const=default;};
struct Stats {template<class...T>void Memory(T...){}template<class...T>void Retry(T...){}void Clear(){}};
struct Hold {UINT64 until=0;void Refused(K,const char*){}};
struct Measure {UINT64 usage=950*MB,budget=1000*MB;bool Read(UINT64& u,UINT64& b){u=usage;b=budget;return true;}};
struct Runtime {Measure* v;UINT64 bytes;~Runtime(){v->usage-=bytes;}};
struct Session {
 Measure vram;struct{UINT64 vramBudgetMb=0;}hooks;Stats modelTelemetry;Hold buildHold;
 Lemmylevni::VramPressure::Gate pressureGate;static constexpr double kVramBudgetShare=1;static constexpr UINT64 kVramMarginBytes=0,kDrainWaitMs=0;
 G geometry;std::vector<int> buried;std::mutex submitMutex;std::unique_ptr<Runtime> runtime;K net{1920,1080,150*MB};UINT64 buildBaseUsage=0;std::string why;
 Session(){runtime=std::make_unique<Runtime>();runtime->v=&vram;runtime->bytes=150*MB;}
 bool Releasing(){return false;}void Drain(){}void ReleasesDone(UINT64){}void LogNetworkTime(const char*){}void ReleaseGeometry(){}void NoteError(const char*){}
 using NetworkKey=K;using Geometry=G;UINT64 NetworkBytes(K k)const{return k.bytes;}UINT64 FrameBytes(G)const{return 0;}
 NETWORK_NEED
 ADMIT
 FLOW
 bool Replace(){K key{1920,1080,200*MB};G g;return AdmitNetwork(key,g,why);}
};
int main(){Session s;assert(!s.Replace());assert(s.runtime&&"working model must survive insufficient recovery headroom");assert(s.vram.usage==950*MB);
 Session enough;enough.vram.usage=940*MB;assert(enough.Replace());assert(!enough.runtime);
 Session over;over.vram.usage=1100*MB;assert(!over.Replace());assert(over.runtime);
}
'''.replace('NETWORK_NEED',network_need).replace('ADMIT',admit).replace('FLOW',flow)
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'test.cpp').write_text(code);subprocess.run(['g++','-std=c++20','-O2','-pthread','-I'+str(root),str(p/'test.cpp'),'-o',str(p/'test')],check=True);subprocess.run([str(p/'test')],check=True)
print('PASS: actual EnsureNetwork keeps running model until same full recovery threshold can pass')
