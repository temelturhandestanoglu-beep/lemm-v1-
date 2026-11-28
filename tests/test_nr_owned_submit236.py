#!/usr/bin/env python3
"""Fast CPU preflight for the exact ExecuteOwned body; native WARP is a separate gate.

The queue/COM boundaries below are deliberately small doubles. They only detect
forwarding of a logical list, including a later member of a mixed batch. This is
not evidence about Windows, real proxies, real detours, or GPU execution. Run
nr_owned_submit236/run.ps1 for those boundaries.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("native_extract", Path(__file__).parent / "depth_submission25/prepare_native_hooks.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = (repo / "OptiScaler/framegen/nvngx/DanielRuntimeGpu.cpp").read_bytes()
    start, end = module.braced(source, b"bool ExecuteOwned(")
    body = source[start:end]
    present = (repo / "OptiScaler/dlssnr/amd/PresentExperimental.h").read_bytes()
    ctor_start, ctor_end = module.braced(present, b"    Context(ID3D12Device* d, ID3D12CommandQueue* q)")
    allocation = present[present.index(b"{", ctor_start)+1:present.index(b"        Check(d->CreateFence(", ctor_start, ctor_end)]
    post_start, post_end = module.braced(present, b"        if(!postFence){")
    second_start, second_end = module.braced(present, b"                if (!cmd2)\n")
    tls = (repo / "OptiScaler/dlssnr/submission/SubmissionTls.h").read_bytes()
    guard_start, guard_end = module.braced(tls, b"struct SuppressProxyWrap\n")
    suppression = b"inline thread_local int g_suppressProxyWrap=0;\n"+tls[guard_start:guard_end]+b";"
    template = r'''
#include <atomic>
#include <cstdio>
#include <cstdint>
#include <initializer_list>
#include <stdexcept>
using UINT = unsigned; using HRESULT = long;
constexpr HRESULT S_OK=0, E_NOINTERFACE=-1;
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
#define __uuidof(T) 1
#define IID_PPV_ARGS(p) 1,reinterpret_cast<void**>(p)
namespace DlssNr::Submission {
struct ILogicalCommandList { virtual void Release() {} virtual ~ILogicalCommandList()=default; };
@SUPPRESSION@
}
namespace Microsoft::WRL {
template<class T> class ComPtr {
    T* value=nullptr;
public:
    explicit ComPtr(T* initial=nullptr):value(initial){}
    ~ComPtr(){if(value)value->Release();}
    T** operator&(){return &value;}
    T* Get()const{return value;}
    T* operator->()const{return value;}
    explicit operator bool()const{return value!=nullptr;}
};
}
using Microsoft::WRL::ComPtr;
struct ID3D12CommandList: DlssNr::Submission::ILogicalCommandList {
    bool logical=false;
    explicit ID3D12CommandList(bool proxy):logical(proxy){}
    HRESULT QueryInterface(int,void** out){*out=logical?static_cast<DlssNr::Submission::ILogicalCommandList*>(this):nullptr;return logical?S_OK:E_NOINTERFACE;}
    HRESULT Close(){return S_OK;}
};
unsigned rawCalls=0,virtualCalls=0; bool bound=false;
struct ID3D12CommandQueue {void ExecuteCommandLists(UINT,ID3D12CommandList* const*){++virtualCalls;}};
namespace Dx12SceneDepth {
using RawExecute=void(*)(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*);
inline thread_local unsigned forwardingNative=0;
void Raw(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*){++rawCalls;}
RawExecute QueueRaw(ID3D12CommandQueue*){return bound?Raw:nullptr;}
struct SubmissionBook {
    static SubmissionBook& Instance(){static SubmissionBook book;return book;}
    void Execute(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists,RawExecute raw){raw(q,n,lists);}
};
}
namespace DanielRuntime::Gpu {
struct State{std::atomic<bool> armed{false};};
State& Get(){static State state;return state;}
bool OrderBatch(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*,bool,void(*submit)(void*),void* data){submit(data);return true;}
@EXECUTE_OWNED@
}
using ID3D12GraphicsCommandList=ID3D12CommandList;
struct ID3D12CommandAllocator{void Release(){}};
struct ID3D12Fence{void Release(){}};
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_FENCE_FLAG_NONE=0;
struct ID3D12Device {
    void Release(){}
    HRESULT CreateCommandAllocator(int,int,void** out){*out=new ID3D12CommandAllocator;return S_OK;}
    HRESULT CreateCommandList(UINT,int,ID3D12CommandAllocator*,void*,int,void** out){
        *out=new ID3D12GraphicsCommandList(!DlssNr::Submission::g_suppressProxyWrap);return S_OK;
    }
    HRESULT CreateFence(UINT,int,int,void** out){*out=new ID3D12Fence;return S_OK;}
};
void Check(HRESULT hr){if(FAILED(hr))throw std::runtime_error("fixture HRESULT");}
struct Owner {
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandAllocator> allocator,postAllocator,allocator2;
    ComPtr<ID3D12GraphicsCommandList> cmd,postCmd,cmd2;
    ComPtr<ID3D12Fence> postFence;
    explicit Owner(ID3D12Device* d):device(d){}
    void Cmd(){auto* d=device.Get();@ALLOCATION@}
    void Post(){@POST@}
    void Second(){@SECOND@}
};
int main(){
    ID3D12CommandQueue queue;ID3D12CommandList native(false),proxy(true);
    unsigned failures=0;
    for(bool hasRaw:{false,true})for(bool mixed:{false,true}){
        bound=hasRaw;rawCalls=virtualCalls=0;
        ID3D12CommandList* single[]={&proxy};ID3D12CommandList* batch[]={&native,&proxy};
        bool accepted=DanielRuntime::Gpu::ExecuteOwned(&queue,mixed?2:1,mixed?batch:single);
        bool passed=!accepted && !rawCalls && !virtualCalls;
        std::printf("%s reject-%s-%s accepted=%d raw=%u virtual=%u\n",passed?"PASS":"FAIL",hasRaw?"bound":"unbound",mixed?"mixed":"single",accepted,rawCalls,virtualCalls);
        failures+=!passed;
    }
    ID3D12Device device;Owner owner(&device);owner.Cmd();owner.Post();owner.Second();
    for(auto pair:{std::pair{"cmd",owner.cmd.Get()},std::pair{"postCmd",owner.postCmd.Get()},std::pair{"cmd2",owner.cmd2.Get()}}){
        bool passed=pair.second && !pair.second->logical && !DlssNr::Submission::g_suppressProxyWrap;
        std::printf("%s allocation-%s logical=%d suppression=%d\n",passed?"PASS":"FAIL",pair.first,pair.second->logical,DlssNr::Submission::g_suppressProxyWrap);
        failures+=!passed;
    }
    return failures?42:0;
}
'''.encode()
    generated = template.replace(b"@EXECUTE_OWNED@", body).replace(b"@SUPPRESSION@",suppression).replace(b"@ALLOCATION@",allocation).replace(b"@POST@",present[post_start:post_end]).replace(b"@SECOND@",present[second_start:second_end])
    (out / "owned_submit_cpu.cpp").write_bytes(generated)
    compiler = shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        raise RuntimeError("A C++20 compiler is required")
    build = subprocess.run([compiler, "-include", str(repo/'tests/present_progress_fixture.h'), "-std=c++20", "-O0", str(out / "owned_submit_cpu.cpp"), "-o", str(out / "owned_submit_cpu")], capture_output=True, text=True)
    (out / "build.log").write_text(build.stdout + build.stderr)
    if build.returncode:
        print(build.stdout + build.stderr)
        return 2
    result = subprocess.run([str(out / "owned_submit_cpu")], capture_output=True, text=True)
    (out / "run.log").write_text(result.stdout + result.stderr)
    evidence = dict(schema="nr-owned-submit-cpu-preflight-1", production_sha256=hashlib.sha256(source).hexdigest(),
                    allocation_source_sha256=hashlib.sha256(present).hexdigest(),
                    extracted_sha256=hashlib.sha256(body).hexdigest(), generated_sha256=hashlib.sha256(generated).hexdigest(),
                    first_line=source[:start].count(b"\n")+1, exit_code=result.returncode,
                    windows_executed=False, real_proxy_executed=False, gpu_executed=False,
                    controlled_boundaries=["COM logical-interface query", "native/virtual queue forwarding", "ordering callback"],
                    cases=result.stdout.splitlines())
    (out / "receipt.json").write_text(json.dumps(evidence, indent=2)+"\n")
    print(result.stdout, end="")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
