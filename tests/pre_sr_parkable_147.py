"""Actual GameSubmissions::Parkable with the actual Lease: a ring slot is set aside
only with nothing left for the GPU or the runtime (1.4.7, Black Flag Resynced)."""
from pathlib import Path
import os, subprocess, tempfile
root=Path(__file__).resolve().parents[1]
src=(root/'OptiScaler/dlssnr/amd/PreSrGameSubmission.h').read_text()
def method(start):
 p=src.index(start);b=src.index('{',p);depth=1
 for i in range(b+1,len(src)):
  depth+=(src[i]=='{')-(src[i]=='}')
  if not depth:return src[p:i+1]
 raise ValueError(start)
code=r'''
#include <cassert>
#include <cstdint>
#include <iostream>
#include "OptiScaler/dlssnr/amd/FoveationLifetime.h"
struct Fence{std::uint64_t done=0;std::uint64_t GetCompletedValue()const{return done;}};
struct Slot{struct{AmdPreSr::Foveation::Lease lifetime;bool attempted=false;}state;Fence* fence=nullptr;
 bool inFlight=false,submitted=false,runtimeRecorded=false;};
struct Pool{
PARKABLE
};
int main(){
 Fence f;unsigned n=0;
 auto fresh=[&]{Slot s;s.fence=&f;s.state.lifetime.Record(1);s.state.lifetime.Seal(1);return s;};
 // Executed, network job begun, fence passed, Reset still pending: set aside.
 {auto s=fresh();s.submitted=true;s.runtimeRecorded=true;s.state.attempted=true;s.state.lifetime.Signal(5,true);
  f.done=4;assert(!Pool::Parkable(s));++n; f.done=5;assert(Pool::Parkable(s));++n;
  f.done=UINT64_MAX;assert(!Pool::Parkable(s));++n;f.done=5;
  s.inFlight=true;assert(!Pool::Parkable(s));++n;s.inFlight=false;
  s.state.lifetime.Poison();assert(!Pool::Parkable(s));++n;}
 // Executed with a network recording whose submit never began: kept (runtime could still see it).
 {auto s=fresh();s.submitted=true;s.runtimeRecorded=true;s.state.lifetime.Signal(1,true);f.done=1;assert(!Pool::Parkable(s));++n;}
 // Never executed, no network recording: set aside. With a recording, or seen in a submission: kept.
 {auto s=fresh();assert(Pool::Parkable(s));++n;s.runtimeRecorded=true;assert(!Pool::Parkable(s));++n;
  s.runtimeRecorded=false;s.submitted=true;assert(!Pool::Parkable(s));++n;}
 // Unsealed or without a fence: kept.
 {Slot s;s.fence=&f;s.state.lifetime.Record(1);assert(!Pool::Parkable(s));++n;auto t=fresh();t.fence=nullptr;assert(!Pool::Parkable(t));++n;}
 std::cout<<"PASS actual Parkable: "<<n<<" cases\n";
}
'''.replace('PARKABLE',method('    static bool Parkable('))
with tempfile.TemporaryDirectory(prefix='lmv-parkable147-') as d:
 p=Path(d);(p/'t.cpp').write_text(code)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined','-I',str(root),str(p/'t.cpp'),'-o',str(p/'t')],check=True)
 subprocess.run([str(p/'t')],check=True,timeout=20)
