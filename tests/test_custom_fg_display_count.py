#!/usr/bin/env python3
"""Execute real NGX entry-point display-count and custom-provider dispatch code.

DX12 EvaluateFeature is compiled whole. Vulkan is compiled verbatim through the
custom FG return, before the unrelated internal upscaler implementation. SDK,
GPU, native-provider and NR boundary calls are controlled CPU fixtures.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


FIXTURE = r'''
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <map>
#include <optional>
#include <mutex>
#include <unordered_map>
#include <string>
#define NVSDK_NGX_API
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
#define LOG_INFO(...)
using NVSDK_NGX_Result=int;
using NVSDK_NGX_Feature=int;
constexpr int NVSDK_NGX_Result_Success=1,NVSDK_NGX_Result_Fail=-1,
              NVSDK_NGX_Result_FAIL_FeatureNotFound=-2,NVSDK_NGX_Result_FAIL_InvalidParameter=-3,NVSDK_NGX_Result_FAIL_Denied=-4;
constexpr uint32_t DLSS_MOD_ID_OFFSET=1000000,NVNGX_PROVIDER_ID_OFFSET=2000000;
constexpr int NVSDK_NGX_Feature_FrameGeneration=1,NVSDK_NGX_Feature_SuperSampling=2,
              NVSDK_NGX_Feature_RayReconstruction=3;
using UINT=unsigned;
struct ID3D12GraphicsCommandList {};
using VkCommandBuffer=void*;
using PFN_NVSDK_NGX_ProgressCallback=void(*)();
struct NVSDK_NGX_Handle { uint32_t Id; };
struct NVSDK_NGX_Parameter {
    std::map<std::string,int> integers;
    std::map<std::string,float> floats;
    int Get(const char* key,int* value) const {
        auto it=integers.find(key);if(it==integers.end())return NVSDK_NGX_Result_Fail;
        *value=it->second;return NVSDK_NGX_Result_Success;
    }
    int Get(const char* key,float* value) const {
        auto it=floats.find(key);if(it==floats.end())return NVSDK_NGX_Result_Fail;
        *value=it->second;return NVSDK_NGX_Result_Success;
    }
    void Set(const char* key,float value) { floats[key]=value; }
};
enum class FGNvngxReplacement { None,Custom };
enum class ApiUpscalerInput { DLSS_VK };
struct State {
    int dlssgDetectedInterpolationCount=5;
    FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Custom;
    std::optional<ApiUpscalerInput> setInputApiName;
    ApiUpscalerInput currentInputApiName=ApiUpscalerInput::DLSS_VK;
    static State& Instance() { static State instance;return instance; }
};
struct Config {
    struct Flag { bool value_or_default() const { return true; } } DLSSEnabled;
    static Config* Instance() { static Config instance;return &instance; }
};
// @DX12_HANDLE_REGISTRY@
struct Context { void* feature=nullptr; };
std::map<uint32_t,Context> VkContexts;
int reflexCount=5,providerResult=NVSDK_NGX_Result_Success,providerCalls=0;
int nrBefore=0,nrAfter=0,nrVk=0,restored=0;
namespace ReflexHooks { void setDlssgFrameCount(uint8_t value) { reflexCount=value; } }
namespace Nvngx_FG {
    int D3D12_EvaluateFeature(ID3D12GraphicsCommandList*,const NVSDK_NGX_Handle*,NVSDK_NGX_Parameter*,PFN_NVSDK_NGX_ProgressCallback) {++providerCalls;return providerResult;}
    int VULKAN_EvaluateFeature(VkCommandBuffer,const NVSDK_NGX_Handle*,NVSDK_NGX_Parameter*,PFN_NVSDK_NGX_ProgressCallback) {++providerCalls;return providerResult;}
}
namespace NVNGXProxy {
    int DxEval(ID3D12GraphicsCommandList*,const NVSDK_NGX_Handle*,NVSDK_NGX_Parameter*,PFN_NVSDK_NGX_ProgressCallback) {return providerResult;}
    int VkEval(VkCommandBuffer,const NVSDK_NGX_Handle*,NVSDK_NGX_Parameter*,PFN_NVSDK_NGX_ProgressCallback) {return providerResult;}
    auto D3D12_EvaluateFeature() {return &DxEval;}
    auto VULKAN_EvaluateFeature() {return &VkEval;}
}
namespace DlssNr {
    void EvaluateBeforeUpscale(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*) {++nrBefore;}
    void EvaluateAfterUpscale(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*,void*,bool) {++nrAfter;}
    void EvaluateAfterUpscaleVk(VkCommandBuffer,NVSDK_NGX_Parameter*,void*,void*,void*) {++nrVk;}
    namespace AmdBridge { void Restore(NVSDK_NGX_Parameter*) {++restored;} }
}
void *vkInstance=nullptr,*vkPD=nullptr,*vkDevice=nullptr;
int TryEvaluateOptiFeature(ID3D12GraphicsCommandList*,uint32_t,NVSDK_NGX_Parameter*,PFN_NVSDK_NGX_ProgressCallback) {return NVSDK_NGX_Result_Success;}
// @PRODUCTION@
void check(bool condition,const char* message) {
    if(!condition){std::cerr<<"FAIL "<<message<<'\n';std::exit(1);}
}
int main(int argc,char**argv) {
    if(argc!=3)return 2;
    const bool dx=std::string(argv[1])=="dx12";
    const std::string mode=argv[2];
    NVSDK_NGX_Parameter params;
    NVSDK_NGX_Handle fg{NVNGX_PROVIDER_ID_OFFSET+7},native{37};
    auto* handle=&fg;
    ID3D12GraphicsCommandList command;
    RegisterDx12Handle(&fg,NVSDK_NGX_Feature_FrameGeneration,Dx12HandleOwner::FrameGeneration);
    auto call=[&](bool validCommand=true,bool validParams=true,bool validHandle=true) {
        if(dx)return NVSDK_NGX_D3D12_EvaluateFeature(validCommand?&command:nullptr,validHandle?handle:nullptr,validParams?&params:nullptr,nullptr);
        return NVSDK_NGX_VULKAN_EvaluateFeature(validCommand?static_cast<void*>(&command):nullptr,validHandle?handle:nullptr,validParams?&params:nullptr,nullptr);
    };
    auto count=[&](int expected) {
        check(State::Instance().dlssgDetectedInterpolationCount==expected,"display generation count mismatch");
        if(dx)check(reflexCount==expected,"Reflex generation count mismatch");
    };
    if(mode=="zero")params.integers["DLSSG.MultiFrameCount"]=0;
    if(mode=="five"||mode=="failed"||mode=="success-then-failure")params.integers["DLSSG.MultiFrameCount"]=5;
    if(mode=="negative")params.integers["DLSSG.MultiFrameCount"]=-4;
    if(mode=="failed")providerResult=-7;
    if(mode=="null-params"||mode=="null-command") {
        check(call(mode!="null-command",mode!="null-params")!=NVSDK_NGX_Result_Success,"invalid request accepted");
        check(providerCalls==0,"invalid request forwarded");count(0);
    } else if(mode=="null-handle") {
        check(call(true,true,false)==NVSDK_NGX_Result_FAIL_FeatureNotFound,"null handle error lost");
        check(providerCalls==0,"null handle forwarded");
    } else if(mode=="success-then-failure") {
        check(call()==NVSDK_NGX_Result_Success,"initial evaluation failed");count(5);
        providerResult=-8;check(call()==-8,"provider failure changed");count(0);
    } else if(mode=="idle-after-six") {
        check(call()==NVSDK_NGX_Result_Success,"initial evaluation failed");count(1);
        handle=&native;RegisterDx12Handle(handle,NVSDK_NGX_Feature_SuperSampling,Dx12HandleOwner::Native);
        for(int i=0;i<5;++i){check(call()==NVSDK_NGX_Result_Success,"native evaluation failed");count(1);}
        check(call()==NVSDK_NGX_Result_Success,"sixth native evaluation failed");count(0);
    } else if(mode=="native-nr-preserved") {
        handle=&native;RegisterDx12Handle(handle,NVSDK_NGX_Feature_SuperSampling,Dx12HandleOwner::Native);
        check(call()==NVSDK_NGX_Result_Success,"native evaluation failed");
        if(dx)check(nrBefore==1&&nrAfter==1&&restored==1,"native NR dispatch changed");
        else check(nrVk==1,"native Vulkan NR dispatch changed");
        check(providerCalls==0,"native feature routed to custom provider");
    } else {
        check(call()==providerResult,"provider result changed");
        count(mode=="zero"||mode=="negative"||mode=="failed"?0:mode=="five"?5:1);
        check(providerCalls==1,"custom evaluation not forwarded once");
        check(nrBefore==0&&nrAfter==0&&nrVk==0&&restored==0,"custom FG invoked NR upscaler route");
    }
    std::cout<<"PASS "<<argv[1]<<' '<<mode<<'\n';
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (args.repo / "OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp").read_text()
    registry = source[source.index('enum class Dx12HandleOwner'):source.index('static ID3D12Device* D3D12Device')]
    dx = function(source,
                  "NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_EvaluateFeature(")
    vk = function((args.repo / "OptiScaler/inputs/NVNGX_DLSS_Vk.cpp").read_text(),
                  "NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_VULKAN_EvaluateFeature(")
    vk = vk[:vk.index("    evalCounter++;")] + "    return NVSDK_NGX_Result_Success;\n}"
    production = dx + "\n" + vk
    unit, binary = out / "display-count.cpp", out / "display-count"
    unit.write_text(FIXTURE.replace("// @DX12_HANDLE_REGISTRY@", registry).replace("// @PRODUCTION@", production))
    command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=undefined", "-fno-sanitize-recover=all", str(unit), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        print(result.stderr)
        return result.returncode
    records = []
    for api in ["dx12", "vulkan"]:
        for mode in ["missing", "zero", "five", "negative", "failed", "success-then-failure", "null-params",
                     "null-command", "null-handle", "idle-after-six", "native-nr-preserved"]:
            result = subprocess.run([str(binary), api, mode], capture_output=True, text=True)
            (out / (api + "-" + mode + ".log")).write_text(result.stdout + result.stderr)
            print(api, mode, result.returncode, result.stderr.strip(), flush=True)
            records.append({"api": api, "case": mode, "exit_code": result.returncode,
                            "stdout": result.stdout, "stderr": result.stderr})
    (out / "results.json").write_text(json.dumps({"cases": records, "compile_command": command,
        "production_sha256": hashlib.sha256(production.encode()).hexdigest(),
        "windows_executed": False, "gpu_executed": False}, indent=2) + "\n")
    return int(any(record["exit_code"] for record in records))


if __name__ == "__main__":
    raise SystemExit(main())
