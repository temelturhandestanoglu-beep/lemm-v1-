#!/usr/bin/env python3
"""Exercise the production DXGI descriptor hooks with exact host caller identity.

The four real hook bodies and Daniel's real published-image range check execute
on the CPU. The OS return address, module publication, native DXGI descriptor,
configuration, and detour installation boundaries are controlled fixtures.
This is not a native Windows/DXGI, NeuralHub, or GPU execution test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from test_custom_fg_runtime import block


ROOT = Path(__file__).resolve().parents[1]
SPOOF_SOURCE = "OptiScaler/spoofing/Dxgi_Spoofing.cpp"
RUNTIME_SOURCE = "OptiScaler/framegen/nvngx/DanielRuntime.cpp"
CASES = (
    "verified-host-real-hardware",
    "verified-host-address-not-basename",
    "unverified-host-name",
    "host-range-boundaries",
    "game-and-streamline-after-host",
    "existing-runtime-exemptions",
    "existing-amd-driver-policy",
    "ffx-modules-real-amd",
    "existing-spoof-options",
    "native-failure",
)


HARNESS = r'''
#include <algorithm>
#include <atomic>
#include <cctype>
#include <cstdint>
#include <cstring>
#include <cwchar>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

using UINT = unsigned int;
using HRESULT = std::int32_t;
using HMODULE = void*;
constexpr HRESULT S_OK = 0, E_FAIL = static_cast<HRESULT>(0x80004005u);
namespace VendorId { constexpr UINT AMD=0x1002, Nvidia=0x10de, Intel=0x8086, Microsoft=0x1414; }

struct LUID { std::uint32_t LowPart=0; std::int32_t HighPart=0; };
struct DXGI_ADAPTER_DESC {
    wchar_t Description[128]{};
    UINT VendorId=0, DeviceId=0, SubSysId=0, Revision=0;
    std::size_t DedicatedVideoMemory=0, DedicatedSystemMemory=0, SharedSystemMemory=0;
    LUID AdapterLuid{};
};
struct DXGI_ADAPTER_DESC1 : DXGI_ADAPTER_DESC { UINT Flags=0; };
struct DXGI_ADAPTER_DESC2 : DXGI_ADAPTER_DESC1 { UINT GraphicsPreemptionGranularity=0, ComputePreemptionGranularity=0; };
struct DXGI_ADAPTER_DESC3 : DXGI_ADAPTER_DESC2 {};
struct IUnknown {};
struct IDXGIAdapter : IUnknown {};
struct IDXGIAdapter1 : IDXGIAdapter {};
struct IDXGIAdapter2 : IDXGIAdapter1 {};
struct IDXGIAdapter4 : IDXGIAdapter2 {};

template<class T> struct Setting {
    T configured{};
    T value_or_default() const { return configured; }
};
struct Config {
    std::optional<unsigned> DxgiVRAM, TargetVendorId, TargetDeviceId;
    Setting<bool> DxgiSpoofing{true};
    Setting<unsigned> SpoofedVendorId{0x10de}, SpoofedDeviceId{0x2b85};
    Setting<std::wstring> SpoofedGPUName{L"NVIDIA GeForce RTX 5090"};
    static Config* Instance(){ static Config value; return &value; }
};
enum class FSR4Support { None, INT8 };
namespace IdentifyGpu {
struct Gpu { bool fsr4ForcedSupport=false; FSR4Support fsr4Support=FSR4Support::None; };
inline Gpu primary;
Gpu getPrimaryGpu(){ return primary; }
}
inline bool scopedSkip=false;
bool SkipSpoofing(){ return scopedSkip; }
inline unsigned char verifiedImage[256];
inline const void* callerAddress=nullptr;
inline std::string callerName;
#define _ReturnAddress() (callerAddress)
namespace Util { std::string WhoIsTheCaller(const void*){ return callerName; } }
#define LOG_INFO(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_TRACE(...) ((void)0)

namespace DanielRuntime {
struct PublishedRuntime {
    std::atomic<HMODULE> module{nullptr};
    std::atomic<std::size_t> imageBytes{0};
};
PublishedRuntime& Get(){ static PublishedRuntime runtime; return runtime; }
// @PRODUCTION_HOST_IDENTITY@
}

class DxgiSpoofing {
public:
    static void AttachToAdapter(IUnknown*){}
    static HRESULT hkGetDesc(IDXGIAdapter*, DXGI_ADAPTER_DESC*);
    static HRESULT hkGetDesc1(IDXGIAdapter1*, DXGI_ADAPTER_DESC1*);
    static HRESULT hkGetDesc2(IDXGIAdapter2*, DXGI_ADAPTER_DESC2*);
    static HRESULT hkGetDesc3(IDXGIAdapter4*, DXGI_ADAPTER_DESC3*);
};
// @PRODUCTION_DESCRIPTOR_HOOKS@

struct Physical {
    unsigned vendor=0x1002, device=0x7550;
    const wchar_t* name=L"AMD Radeon RX 9070 XT";
    std::size_t videoBytes=16ull<<30;
};
inline Physical physical;
inline HRESULT nativeResult=S_OK;
inline unsigned nativeCalls=0;

template<class D> D NativeDescriptor(){
    D out{};
    std::wcscpy(out.Description, physical.name);
    out.VendorId=physical.vendor; out.DeviceId=physical.device;
    out.SubSysId=0x12345678; out.Revision=0xc1;
    out.DedicatedVideoMemory=physical.videoBytes;
    out.DedicatedSystemMemory=123456; out.SharedSystemMemory=987654;
    out.AdapterLuid={0x11223344, 0x556677};
    if constexpr(requires{out.Flags;}) out.Flags=0x12;
    if constexpr(requires{out.GraphicsPreemptionGranularity;}) {
        out.GraphicsPreemptionGranularity=2; out.ComputePreemptionGranularity=4;
    }
    return out;
}
template<class A, class D> HRESULT Original(A*, D* out){
    ++nativeCalls;
    if(nativeResult==S_OK) *out=NativeDescriptor<D>();
    return nativeResult;
}
void Check(bool condition, const std::string& message){
    if(!condition) throw std::runtime_error(message);
}
void Setup(){
    *Config::Instance()=Config{};
    Config::Instance()->DxgiVRAM=31;
    physical=Physical{}; nativeResult=S_OK; nativeCalls=0;
    scopedSkip=false; IdentifyGpu::primary={};
    DanielRuntime::Get().module.store(verifiedImage);
    DanielRuntime::Get().imageBytes.store(sizeof(verifiedImage));
    o_GetDesc=&Original<IDXGIAdapter,DXGI_ADAPTER_DESC>;
    o_GetDesc1=&Original<IDXGIAdapter1,DXGI_ADAPTER_DESC1>;
    o_GetDesc2=&Original<IDXGIAdapter2,DXGI_ADAPTER_DESC2>;
    o_GetDesc3=&Original<IDXGIAdapter4,DXGI_ADAPTER_DESC3>;
}
void Caller(const char* name, const void* address){ callerName=name; callerAddress=address; }
constexpr std::size_t overriddenBytes=31ull<<30;

template<class A, class D>
void Observe(unsigned version, HRESULT(*hook)(A*,D*), bool expectReal, bool keepOriginalMemory=false){
    A adapter;
    D desc=NativeDescriptor<D>();
    const D original=desc;
    const auto before=nativeCalls;
    const auto result=hook(&adapter,&desc);
    const auto context=std::string("GetDesc")+(version?std::to_string(version):"")+" caller="+callerName+": ";
    Check(result==nativeResult,context+"native HRESULT changed");
    Check(nativeCalls==before+1,context+"native descriptor query was skipped or repeated");
    if(nativeResult!=S_OK) expectReal=keepOriginalMemory=true;
    const unsigned wantVendor=expectReal?physical.vendor:0x10de;
    const unsigned wantDevice=expectReal?physical.device:0x2b85;
    const wchar_t* wantName=expectReal?physical.name:L"NVIDIA GeForce RTX 5090";
    const std::size_t wantMemory=keepOriginalMemory?physical.videoBytes:overriddenBytes;
    Check(desc.VendorId==wantVendor,context+"physical vendor changed (expected "+std::to_string(wantVendor)+", got "+std::to_string(desc.VendorId)+")");
    Check(desc.DeviceId==wantDevice,context+"adapter device ID changed");
    Check(std::wstring(desc.Description)==wantName,context+"adapter name changed");
    Check(desc.DedicatedVideoMemory==wantMemory,context+"adapter VRAM policy changed");
    Check(desc.SubSysId==original.SubSysId && desc.Revision==original.Revision &&
          desc.DedicatedSystemMemory==original.DedicatedSystemMemory &&
          desc.SharedSystemMemory==original.SharedSystemMemory &&
          desc.AdapterLuid.LowPart==original.AdapterLuid.LowPart && desc.AdapterLuid.HighPart==original.AdapterLuid.HighPart,
          context+"unrelated native descriptor data changed");
    if constexpr(requires{desc.Flags;}) Check(desc.Flags==original.Flags,context+"adapter flags changed");
    if constexpr(requires{desc.GraphicsPreemptionGranularity;})
        Check(desc.GraphicsPreemptionGranularity==original.GraphicsPreemptionGranularity &&
              desc.ComputePreemptionGranularity==original.ComputePreemptionGranularity,context+"preemption data changed");
}
void AllDescriptors(bool real, bool originalMemory=false){
    Observe(0,&DxgiSpoofing::hkGetDesc,real,originalMemory);
    Observe(1,&DxgiSpoofing::hkGetDesc1,real,originalMemory);
    Observe(2,&DxgiSpoofing::hkGetDesc2,real,originalMemory);
    Observe(3,&DxgiSpoofing::hkGetDesc3,real,originalMemory);
}
void Run(std::string_view name){
    Setup();
    if(name=="verified-host-real-hardware"){
        Caller("neuralhub_host.dll",verifiedImage+64);
        const Physical adapters[]={
            {0x1002,0x7550,L"AMD Radeon RX 9070 XT",16ull<<30},
            {0x10de,0x2882,L"NVIDIA GeForce RTX 4060",8ull<<30},
            {0x8086,0xe20b,L"Intel Arc B580",12ull<<30},
            {0x1414,0x008c,L"Microsoft Basic Render Driver",0},
        };
        for(const auto& hardware:adapters){physical=hardware;AllDescriptors(true,true);}
    }else if(name=="verified-host-address-not-basename"){
        Caller("opaque-module-name",verifiedImage+96);
        AllDescriptors(true,true);
    }else if(name=="unverified-host-name"){
        Caller("neuralhub_host.dll",verifiedImage+64);
        DanielRuntime::Get().module.store(nullptr);
        AllDescriptors(false);
        DanielRuntime::Get().module.store(verifiedImage);
        Caller("neuralhub_host.dll",verifiedImage+sizeof(verifiedImage));
        AllDescriptors(false);
    }else if(name=="host-range-boundaries"){
        Caller("neuralhub_host.dll",verifiedImage);AllDescriptors(true,true);
        Caller("neuralhub_host.dll",verifiedImage+sizeof(verifiedImage)-1);AllDescriptors(true,true);
        Caller("neuralhub_host.dll",verifiedImage+sizeof(verifiedImage));AllDescriptors(false);
        Caller("neuralhub_host.dll",nullptr);AllDescriptors(false);
    }else if(name=="game-and-streamline-after-host"){
        Caller("neuralhub_host.dll",verifiedImage+64);AllDescriptors(true,true);
        Check(Config::Instance()->DxgiSpoofing.value_or_default() && !scopedSkip,
              "host query globally disabled game spoofing");
        Caller("game.exe",verifiedImage+sizeof(verifiedImage));AllDescriptors(false);
        Caller("sl.dlss_g.dll",verifiedImage+sizeof(verifiedImage));AllDescriptors(false);
        Caller("sl.common.dll",verifiedImage+sizeof(verifiedImage));AllDescriptors(false);
    }else if(name=="existing-runtime-exemptions"){
        for(const char* module:{"dxgi.dll","D3D12Core.dll","d3d12.dll","vulkan-1.dll","amdvlk64.dll","MochizukiNrRuntime.dll"}){
            Caller(module,verifiedImage+sizeof(verifiedImage));AllDescriptors(true,true);
        }
    }else if(name=="existing-amd-driver-policy"){
        Caller("amdxcffx64.dll",verifiedImage+sizeof(verifiedImage));
        Observe(1,&DxgiSpoofing::hkGetDesc1,true,false);
    }else if(name=="ffx-modules-real-amd"){
        // 1.1.6 H5: the AMD driver's FFX module and the FidelityFX upscaler / FG modules see the real AMD adapter.
        for(const char* module:{"amdxcffx64.dll","amd_fidelityfx_upscaler_dx12.dll","amd_fidelityfx_framegeneration_dx12.dll"}){
            Caller(module,verifiedImage+sizeof(verifiedImage));Observe(1,&DxgiSpoofing::hkGetDesc1,true,false);
        }
        Caller("game.exe",verifiedImage+sizeof(verifiedImage));Observe(1,&DxgiSpoofing::hkGetDesc1,false);
        physical={0x8086,0xe20b,L"Intel Arc B580",12ull<<30};
        for(const char* module:{"amd_fidelityfx_upscaler_dx12.dll","amd_fidelityfx_framegeneration_dx12.dll"}){
            Caller(module,verifiedImage+sizeof(verifiedImage));Observe(1,&DxgiSpoofing::hkGetDesc1,false);
        }
    }else if(name=="existing-spoof-options"){
        Caller("game.exe",verifiedImage+sizeof(verifiedImage));
        scopedSkip=true;AllDescriptors(true,false);scopedSkip=false;
        Config::Instance()->DxgiSpoofing.configured=false;AllDescriptors(true,false);
        Config::Instance()->DxgiSpoofing.configured=true;
        Config::Instance()->TargetVendorId=0x8086;AllDescriptors(true,false);
        Config::Instance()->TargetVendorId=0x1002;
        Config::Instance()->TargetDeviceId=0xdead;AllDescriptors(true,false);
        Config::Instance()->TargetDeviceId=0x7550;AllDescriptors(false);
    }else if(name=="native-failure"){
        nativeResult=E_FAIL;
        Caller("neuralhub_host.dll",verifiedImage+64);AllDescriptors(true,true);
        Caller("game.exe",verifiedImage+sizeof(verifiedImage));AllDescriptors(true,true);
    }else throw std::runtime_error("unknown case");
}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    try{Run(argv[1]);std::cout<<"PASS "<<argv[1]<<'\n';return 0;}
    catch(const std::exception& error){std::cerr<<"FAIL "<<argv[1]<<": "<<error.what()<<'\n';return 1;}
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "c++"))
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    spoof = (repo / SPOOF_SOURCE).read_text()
    runtime = (repo / RUNTIME_SOURCE).read_text()
    hooks = spoof[spoof.index("typedef HRESULT (*PFN_GetDesc)"):spoof.index("#pragma region DXGI Attach methods")]
    hooks = re.sub(r"^\s*#pragma.*$", "", hooks, flags=re.MULTILINE)
    identity = block(runtime, "bool IsHostCaller(")
    source = out / "daniel_adapter_identity.cpp"
    # 1.1.6 H5: the descriptor hooks name the FFX caller helper.
    helper = '#include "' + str(repo / "OptiScaler/spoofing/FfxRealAmdCaller.h") + '"\n'
    source.write_text(helper + HARNESS.replace("// @PRODUCTION_HOST_IDENTITY@", identity)
                      .replace("// @PRODUCTION_DESCRIPTOR_HOOKS@", hooks))
    binary = out / "daniel_adapter_identity"
    command = [args.compiler, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
               "-Wno-unused-function", "-Wno-unused-parameter", "-fsanitize=address,undefined",
               "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-fno-pie", "-no-pie",
               str(source), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr)
    records = []
    if compiled.returncode:
        print(compiled.stdout + compiled.stderr, end="")
    else:
        for case in args.case or CASES:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=30,
                                    env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
            records.append(dict(case=case, exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr))
            (out / (case + ".log")).write_text(result.stdout + result.stderr)
            print(result.stdout + result.stderr, end="", flush=True)
    report = dict(command=command, compile_exit_code=compiled.returncode, cases=records,
                  production_sha256={name: hashlib.sha256((repo / name).read_bytes()).hexdigest()
                                     for name in (SPOOF_SOURCE, RUNTIME_SOURCE)},
                  fixture_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  extracted_hooks_sha256=hashlib.sha256(hooks.encode()).hexdigest(),
                  extracted_identity_sha256=hashlib.sha256(identity.encode()).hexdigest(),
                  harness_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  passed=compiled.returncode == 0 and bool(records) and
                         all(row["exit_code"] == 0 for row in records),
                  windows_executed=False, real_host_executed=False, gpu_executed=False,
                  boundaries="Actual production descriptor hooks and host caller range check; controlled OS return address, module publication, native DXGI descriptors, settings and detour boundary.")
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(bool(compiled.returncode) or any(row["exit_code"] for row in records))


if __name__ == "__main__":
    raise SystemExit(main())
