"""Fault-inject the OpenFG fence, allocation and submission paths without a GPU."""
from pathlib import Path
import tempfile, subprocess

root = Path(__file__).resolve().parents[2]
src = (root / 'OptiScaler/framegen/openfg/OpenFG_Pacer.cpp').read_text()
code = src[src.index('bool WaitFence('):src.index('void Copy(ID3D12GraphicsCommandList')]
mock = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
using DWORD=unsigned;
using HANDLE=void*;
#define IID_PPV_ARGS(x) x
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
constexpr int Lists=3, FALSE=0, D3D12_FENCE_FLAG_NONE=0, WAIT_OBJECT_0=0;
int handles=0, armed=0, waits=0, released=0, resets=0, executed=0, fail=0;
uint64_t clockMs=100;
HANDLE CreateEventW(void*,int,int,void*) {return handles?&handles:nullptr;}
uint64_t GetTickCount64(){return clockMs;}
int WaitForSingleObject(HANDLE h,DWORD ms){assert(h); ++waits;clockMs+=ms;return 258;}
struct Obj{void Release(){++released;}};
struct ID3D12Fence:Obj{
 uint64_t completed=0;
 uint64_t GetCompletedValue(){return completed;}
 int SetEventOnCompletion(uint64_t,HANDLE h){++armed;assert(h);return fail==6?-1:0;}
};
struct ID3D12CommandAllocator:Obj {int Reset(){++resets;return fail==7?-1:0;}};
struct ID3D12CommandList:Obj{};
struct ID3D12GraphicsCommandList:ID3D12CommandList{
 int Close(){return fail==4?-1:0;}
 int Reset(ID3D12CommandAllocator*,void*){return fail==8?-1:0;}
};
struct ID3D12CommandQueue:Obj{
 void AddRef(){}
 struct Desc{int Type;};
 Desc GetDesc(){return {0};}
 int Signal(ID3D12Fence*,uint64_t){return fail==5?-1:0;}
 void ExecuteCommandLists(int,ID3D12CommandList**){++executed;}
};
struct ID3D12Device{
 ID3D12Fence f; ID3D12CommandAllocator a; ID3D12GraphicsCommandList l;
 int CreateFence(int,int,ID3D12Fence** p){if(fail==1)return -1;*p=&f;return 0;}
 int CreateCommandAllocator(int,ID3D12CommandAllocator** p){if(fail==2)return -1;*p=&a;return 0;}
 int CreateCommandList(int,int,ID3D12CommandAllocator*,void*,ID3D12GraphicsCommandList** p){if(fail==3)return -1;*p=&l;return 0;}
};
''' + code + r'''
int main(){
 ID3D12Device d; ID3D12CommandQueue q;
 d.f.completed=UINT64_MAX; assert(!WaitFence(&d.f,1,100));
 d.f.completed=0;assert(!WaitFence(&d.f,1,100));assert(!armed && !waits);
 handles=1;fail=6;assert(!WaitFence(&d.f,1,100));assert(armed==1 && !waits);
 fail=0;assert(!WaitFence(&d.f,1,100));assert(waits==1);
 d.f.completed=1;assert(WaitFence(&d.f,1,100));assert(waits==1);
 for(int i=1;i<=4;++i){
  Ring r;released=0;fail=i;assert(!r.Init(&d,&q));r.Release();
  assert(released==(i==1?1:i==2?2:i==3?Lists+2:Lists+3));
 }
 fail=0;
 for(unsigned i=0;i<1000;++i){
  Ring r;assert(r.Init(&d,&q));d.f.completed=0;resets=executed=0;
  for(int j=0;j<Lists;++j){assert(r.Begin());assert(r.Submit()==unsigned(j+1));}
  assert(!r.Begin() && resets==Lists);
  assert(!r.WaitIdle());d.f.completed=Lists;assert(r.WaitIdle());
  fail=7;assert(!r.Begin());fail=8;assert(!r.Begin());
  fail=4;assert(r.Begin());assert(!r.Submit());assert(executed==Lists);
  fail=5;assert(r.Begin());assert(!r.Submit());assert(executed==Lists+1);
  assert(!r.WaitIdle());fail=0;auto next=r.Signal();assert(next>Lists+1);
  d.f.completed=next;assert(r.WaitIdle());r.Release();
 }
 puts("PASS OpenFG event allocation, failed registration, device removal, partial initialization, 1000 timeout/reset/close/signal cycles");
}
'''
with tempfile.TemporaryDirectory() as d:
 exe = Path(d)/'life'
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-no-pie','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all','-x','c++','-','-o',exe], input=mock,text=True,check=True)
 subprocess.run([exe],check=True)
