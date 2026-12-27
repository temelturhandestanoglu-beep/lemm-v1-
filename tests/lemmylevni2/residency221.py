"""Run the production SetResidencyPriority decision with a synthetic driver and call stack."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler'
source = (root / 'hooks/D3D12_Hooks.cpp').read_text()
start = source.index('VALIDATE_HOOK(hkSetResidencyPriority')
end = source.index('\n}', source.index('static HRESULT hkSetResidencyPriority',start)) + 2
if 'static bool FromReShadeXe(' in source:
    start = source.index('static bool FromReShadeXe(')
body = source[start:end].replace('VALIDATE_HOOK(hkSetResidencyPriority, PFN_SetResidencyPriority)','')
mock = r"""
#include <cassert>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstddef>
#include <iterator>
#include "misc/FrameAudit221.h"
using HRESULT=int; using UINT=unsigned; using DWORD=unsigned; using USHORT=unsigned short;
using HMODULE=void*;
constexpr HRESULT S_OK=0, E_INVALIDARG=-4, E_OUTOFMEMORY=-3, E_FAIL=-1;
#define FAILED(hr) ((hr)<0)
#define LOG_WARN(...) ((void)0)
struct ID3D12Pageable {};
using D3D12_RESIDENCY_PRIORITY=int;
enum { D3D12_RESIDENCY_PRIORITY_MINIMUM=1, D3D12_RESIDENCY_PRIORITY_LOW, D3D12_RESIDENCY_PRIORITY_NORMAL,
       D3D12_RESIDENCY_PRIORITY_HIGH, D3D12_RESIDENCY_PRIORITY_MAXIMUM };
int game, intel, xess, rs, child, other;
void *caller=&rs, *frames[12]={&rs,&child,&intel};
unsigned count=3, scans=0, queries=0, calls=0;
bool exports=true, amd=true;
HRESULT answer=E_INVALIDARG;
void* _ReturnAddress(){return caller;}
namespace Util{HMODULE GetCallerModule(void* p){++queries;return p==&child?&rs:p;}}
namespace IdentifyGpu{bool isAmdAdapter(int){++queries;return amd;}}
namespace XeFGProxy{HMODULE Module(){return &intel;}}
namespace XeSSProxy{HMODULE Module(){return &xess;}}
bool GetProcAddress(HMODULE m,const char*){return m==&rs && exports;}
USHORT CaptureStackBackTrace(DWORD,DWORD n,void** out,void*){
    ++scans;assert(count<=n);for(unsigned i=0;i<count;++i)out[i]=frames[i];return (USHORT)count;
}
constexpr int ResidencyProxyKey=1;
struct ID3D12Device1{
    HMODULE proxy=&rs; int lost=0;
    int GetAdapterLuid(){return 1;}
    int GetDeviceRemovedReason(){return lost;}
    int GetPrivateData(int, UINT* size,void* out){
        assert(*size==sizeof(HMODULE));*static_cast<HMODULE*>(out)=proxy;return proxy?0:-1;
    }
} dev;
HRESULT o_SetResidencyPriority(ID3D12Device1*,UINT,ID3D12Pageable* const*,const int*){++calls;return answer;}
"""
checks = r"""
int main(){
    ID3D12Pageable object,*p=&object;int priority=1;
    auto run=[](auto& dev,auto& p,auto& priority){
        auto n=calls;auto result=hkSetResidencyPriority(&dev,1,&p,&priority);assert(calls==n+1);return result;
    };
    auto test=[&]{return run(dev,p,priority);};
    assert(test()==S_OK && "verified ReShade forwarding an Intel priority on AMD");
    assert(scans==1);
    frames[2]=&xess;assert(test()==S_OK);
    frames[2]=&other;frames[3]=&intel;count=4;assert(test()==E_INVALIDARG);
    frames[2]=nullptr;assert(test()==E_INVALIDARG);
    frames[2]=&intel;count=0;assert(test()==E_INVALIDARG);count=3;
    frames[0]=&game;assert(test()==E_INVALIDARG);frames[0]=&rs;
    const auto before=scans;
    exports=false;assert(test()==E_INVALIDARG);exports=true;
    dev.proxy=nullptr;assert(test()==E_INVALIDARG);
    dev.proxy=&other;assert(test()==E_INVALIDARG);dev.proxy=&rs;
    caller=&game;assert(test()==E_INVALIDARG);
    caller=&intel;assert(test()==S_OK);
    amd=false;assert(test()==E_INVALIDARG);
    caller=&rs;assert(test()==E_INVALIDARG);amd=true;
    dev.lost=E_FAIL;assert(test()==E_INVALIDARG);dev.lost=0;
    priority=0;assert(test()==E_INVALIDARG);priority=4;
    assert(hkSetResidencyPriority(&dev,0,&p,&priority)==E_INVALIDARG);
    assert(hkSetResidencyPriority(&dev,1,nullptr,&priority)==E_INVALIDARG);
    assert(hkSetResidencyPriority(&dev,1,&p,nullptr)==E_INVALIDARG);
    ID3D12Pageable* empty=nullptr;assert(hkSetResidencyPriority(&dev,1,&empty,&priority)==E_INVALIDARG);
    assert(scans==before);
    for(auto hr:{S_OK,1,E_FAIL,E_OUTOFMEMORY,-999}){
        answer=hr;
        auto work=queries;
        for(auto c:{&intel,&rs,&game}){caller=c;for(int n=0;n<1000;++n)assert(test()==hr);}
        assert(scans==before && queries==work);
    }
    puts("PASS AMD residency: direct Intel, verified ReShade, rejected chains, errors, 15000 untouched results");
}
"""
with tempfile.TemporaryDirectory() as d:
    exe = Path(d)/'residency'
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-O1','-no-pie','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-I',str(root),'-x','c++','-','-o',str(exe)],
                   input=mock+body+checks,text=True,check=True)
    subprocess.run([exe],check=True)
assert source.count('DetourDetach(&(PVOID&) o_SetResidencyPriority, hkSetResidencyPriority)')==2
assert 'QueryInterface(reshadeOriginal' in source and 'SetPrivateData(ResidencyProxyKey' in source
