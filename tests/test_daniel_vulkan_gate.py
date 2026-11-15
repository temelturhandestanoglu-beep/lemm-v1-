#!/usr/bin/env python3
"""Execute both real Vulkan FG creation entry routes through the non-upscaler return.

The real native-upscaler implementation is outside this fixture. Native DLL and
provider calls are counted boundaries; no Vulkan device or vendor DLL executes.
"""
import argparse, hashlib, json, os, subprocess
from pathlib import Path

def function(source, name):
    start=source.index("NVSDK_NGX_API NVSDK_NGX_Result "+name+"(")
    end=source.index("{", start)+1; depth=1
    while depth:
        depth+=(source[end]=="{")-(source[end]=="}"); end+=1
    return source[start:end]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    src=(root/"OptiScaler/inputs/NVNGX_DLSS_Vk.cpp").read_text()
    direct=function(src,"NVSDK_NGX_VULKAN_CreateFeature1").split("    // Create feature")[0]+"return 77;\n}\n"
    older=function(src,"NVSDK_NGX_VULKAN_CreateFeature")
    scratch=function(src,"NVSDK_NGX_VULKAN_GetScratchBufferSize")
    fixture=r'''
#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <string>
#define NVSDK_NGX_API
#define LOG_FUNC(...)
#define LOG_INFO(...)
#define LOG_ERROR(...)
#define LOG_WARN(...)
using NVSDK_NGX_Result=int;using NVSDK_NGX_Feature=int;using VkDevice=void*;using VkCommandBuffer=void*;
constexpr int NVSDK_NGX_Result_Success=1,NVSDK_NGX_Result_Fail=-1,NVSDK_NGX_Result_FAIL_FeatureNotSupported=-2;
constexpr int NVSDK_NGX_Feature_FrameGeneration=11,NVSDK_NGX_Feature_SuperSampling=1,NVSDK_NGX_Feature_RayReconstruction=13;
struct NVSDK_NGX_Parameter{};struct NVSDK_NGX_Handle{int Id=0;};
enum class FGNvngxReplacement{Custom,Daniel};
struct State{FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Daniel;static State& Instance(){static State s;return s;}};
struct Config{struct Flag{bool value_or_default(){return true;}}DLSSEnabled;static Config* Instance(){static Config c;return &c;}};
int nativeCalls=0,providerCalls=0;
void *vkInstance=nullptr,*vkPD=nullptr,*vkDevice=nullptr,*vkGIPA=nullptr,*vkGDPA=nullptr;
namespace Nvngx_FG {
bool isVulkanAvailable(){return false;}
int VULKAN_GetScratchBufferSize(int,const NVSDK_NGX_Parameter*,size_t*){++providerCalls;return 1;}
int VULKAN_CreateFeature1(void*,void*,int,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle**){++providerCalls;return 1;}
int VULKAN_CreateFeature(void*,int,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle**){++providerCalls;return 1;}
}
namespace NVNGXProxy {
bool InitVulkan(void*,void*,void*,void*,void*){return true;}
int Native1(void*,void*,int,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle**){++nativeCalls;return 1;}
int Native(void*,int,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle**){++nativeCalls;return 1;}
auto VULKAN_CreateFeature1(){return &Native1;}auto VULKAN_CreateFeature(){return &Native;}
}
// @PRODUCTION@
int main(int argc,char**argv){
 if(argc!=2)return 2;std::string mode=argv[1];NVSDK_NGX_Handle h;auto* handle=&h;NVSDK_NGX_Parameter p;size_t bytes=123;
 if(mode=="control")State::Instance().activeFgNvngx=FGNvngxReplacement::Custom;
 const auto result=mode=="scratch"?NVSDK_NGX_VULKAN_GetScratchBufferSize(11,&p,&bytes):
  mode=="direct"||mode=="control"?NVSDK_NGX_VULKAN_CreateFeature1(nullptr,nullptr,11,&p,&handle):
  NVSDK_NGX_VULKAN_CreateFeature(nullptr,11,&p,&handle);
 const bool ok=mode=="control"?result==1&&nativeCalls==1:
  result==NVSDK_NGX_Result_FAIL_FeatureNotSupported&&nativeCalls==0&&providerCalls==0&&(mode=="scratch"?bytes==0:handle==nullptr);
 if(!ok){std::cerr<<"Daniel Vulkan route advertised support or entered another engine\n";return 1;}
 std::cout<<"PASS "<<mode<<"\n";
}
'''
    code=fixture.replace("// @PRODUCTION@",direct+older+scratch);unit=out/"gate.cpp";unit.write_text(code)
    cmd=["c++","-std=c++20","-O1","-fsanitize=address,undefined","-fno-pie","-no-pie",str(unit),"-o",str(out/"gate")]
    c=subprocess.run(cmd,capture_output=True,text=True);(out/"compile.log").write_text(c.stdout+c.stderr);records=[]
    if c.returncode:print(c.stderr)
    else:
        for case in ["direct","older","scratch","control"]:
            r=subprocess.run([str(out/"gate"),case],capture_output=True,text=True,timeout=10,
                env={**os.environ,"ASAN_OPTIONS":"detect_leaks=0"})
            records.append(dict(case=case,exit_code=r.returncode,output=r.stdout+r.stderr));print(records[-1])
    (out/"results.json").write_text(json.dumps(dict(compile_exit_code=c.returncode,cases=records,
        production_sha256=hashlib.sha256((direct+older+scratch).encode()).hexdigest(),gpu_executed=False),indent=2))
    return int(c.returncode!=0 or any(x["exit_code"] for x in records))
if __name__=="__main__":raise SystemExit(main())
