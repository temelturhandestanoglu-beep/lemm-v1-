#!/usr/bin/env python3
"""Exercise the real Vulkan FG Evaluate method at controlled graphics/provider boundaries.

The production method is copied verbatim. The shader double counts dispatches,
returns injected success/failure, and models its documented present-image write.
No Vulkan command, vendor DLL, Windows, physical GPU or rendered pixel executes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

CASES = ('disabled-cutoff', 'disabled-quirk', 'enabled-success',
         'enabled-failure', 'disabled-failure', 'second-generated-frame')


def method(text, signature):
    start = text.index(signature)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

PREFIX = r'''
#include <cstdint>
#include <memory>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <cstring>
#include <iostream>
using NVSDK_NGX_Result=int;
constexpr int NVSDK_NGX_Result_Success=1,NVSDK_NGX_Result_Fail=-1,
 NVSDK_NGX_Result_FAIL_InvalidParameter=-2,NVSDK_NGX_Result_FAIL_FeatureNotFound=-3;
using VkCommandBuffer=void*;using PFN_NVSDK_NGX_ProgressCallback=void(*)();
struct NVSDK_NGX_Handle {unsigned Id=1;};
struct VkImageInfo {int* marker=nullptr;};
struct NVSDK_NGX_Resource_VK {struct {VkImageInfo ImageViewInfo;} Resource;};
using VkImageLayout=int;
constexpr int VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL=1,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL=2;
#define LOG_WARN(...) ((void)0)
template<class T>struct Setting{T value{};T value_or_default()const{return value;}};
struct Config{Setting<bool>NvngxFGDisableHudless;Setting<float>FGHudCutoff;
 static Config* Instance(){static Config x;return &x;}};
enum class GameQuirk{FSRFGHudlessMismatchFixup};
struct Quirks{bool active=false;bool operator&(GameQuirk)const{return active;}};
struct State{Quirks gameQuirks;static State& Instance(){static State x;return x;}};
struct NVSDK_NGX_Parameter{
 unsigned index=1;NVSDK_NGX_Resource_VK* present=nullptr;NVSDK_NGX_Resource_VK* hud=nullptr;
 void Get(const char*,uint32_t* out)const{*out=index;}
 void Get(const char* key,void** out)const{*out=std::strcmp(key,"DLSSG.Backbuffer")==0?present:hud;}
 void Set(const char* key,void* value){if(std::strcmp(key,"DLSSG.HUDLess")==0)hud=static_cast<NVSDK_NGX_Resource_VK*>(value);}
};
unsigned hudCalls=0,providerCalls=0;bool hudSuccess=true,providerSawNull=false;
struct HudCopy_Vk{
 bool IsInit()const{return true;}
 bool Dispatch(VkCommandBuffer,const VkImageInfo&,VkImageLayout,const VkImageInfo& present,VkImageLayout,float){
  ++hudCalls;if(!hudSuccess)return false;*present.marker=99;return true;
 }
};
struct Provider{
 int VULKAN_EvaluateFeature(VkCommandBuffer,const NVSDK_NGX_Handle*,NVSDK_NGX_Parameter* p,PFN_NVSDK_NGX_ProgressCallback){
  ++providerCalls;providerSawNull=p->hud==nullptr;return NVSDK_NGX_Result_Success;
 }
};
struct Nvngx_FG{
 struct Handle{std::shared_mutex handleMutex;NVSDK_NGX_Handle* nativeHandle;};
 static inline NVSDK_NGX_Handle native;
 static inline Handle handle;
 static inline std::unique_ptr<HudCopy_Vk> _hudCopyVk=std::make_unique<HudCopy_Vk>();
 static Provider* getProvider(){static Provider p;return &p;}
 static Handle* findHandle(const NVSDK_NGX_Handle* p){return p==&native?&handle:nullptr;}
 static int VULKAN_EvaluateFeature(VkCommandBuffer,const NVSDK_NGX_Handle*,NVSDK_NGX_Parameter*,PFN_NVSDK_NGX_ProgressCallback);
};
'''

MAIN = r'''
int main(int argc,char**argv){
 if(argc!=2)return 2;const std::string mode=argv[1];
 const bool disabled=mode.starts_with("disabled");
 const bool quirk=mode=="disabled-quirk";
 const bool failing=mode.ends_with("failure");
 const bool second=mode=="second-generated-frame";
 Config::Instance()->NvngxFGDisableHudless.value=disabled;
 Config::Instance()->FGHudCutoff.value=quirk?0.f:1.f;
 State::Instance().gameQuirks.active=quirk;
 hudSuccess=!failing;
 Nvngx_FG::handle.nativeHandle=&Nvngx_FG::native;
 int presentedMarker=17,hudMarker=23;
 NVSDK_NGX_Resource_VK present{{{&presentedMarker}}},hud{{{&hudMarker}}};
 NVSDK_NGX_Parameter p;p.present=&present;p.hud=&hud;p.index=second?2:1;
 const int result=Nvngx_FG::VULKAN_EvaluateFeature(reinterpret_cast<void*>(1),&Nvngx_FG::native,&p,nullptr);
 const bool shouldRun=!disabled&&!second;
 const bool expectedFailure=shouldRun&&failing;
 const bool good=hudCalls==unsigned(shouldRun)&&providerCalls==unsigned(!expectedFailure)&&
  result==(expectedFailure?NVSDK_NGX_Result_Fail:NVSDK_NGX_Result_Success)&&
  (expectedFailure||providerSawNull==disabled)&&presentedMarker==(shouldRun&&!failing?99:17);
 std::cout<<"case="<<mode<<" hud_dispatches="<<hudCalls<<" provider_calls="<<providerCalls
  <<" result="<<result<<" provider_hud_null="<<providerSawNull<<" modeled_backbuffer_marker="<<presentedMarker
  <<" passed="<<good<<" graphics_boundary=stub windows=false gpu=false\n";
 return good?0:1;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    if out == root or out.is_relative_to(root):
        parser.error('--out must be outside the source tree')
    out.mkdir(parents=True, exist_ok=True)
    path = root / 'OptiScaler/framegen/nvngx/Nvngx_FG.cpp'
    original = path.read_text()
    body = method(original, 'NVSDK_NGX_Result Nvngx_FG::VULKAN_EvaluateFeature(')
    unit, binary = out / 'vulkan-hud.cpp', out / 'vulkan-hud'
    unit.write_text(PREFIX + body + MAIN)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-pie', '-no-pie', '-pthread', str(unit), '-o', str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    records = []
    if not compiled.returncode:
        for case in CASES:
            # The executor uses ptrace, under which LSan cannot run. ASan and
            # UBSan remain enabled; this fixture does not claim leak coverage.
            result = subprocess.run([str(binary), case], capture_output=True, text=True,
                                    timeout=10, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            log = result.stdout + result.stderr
            (out / (case + '.log')).write_text(log)
            records.append({'case': case, 'exit_code': result.returncode, 'output': log})
            print(case, result.returncode, log.rstrip())
    else:
        print(compiled.stdout + compiled.stderr)
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True)
    passed = (not compiled.returncode and len(records) == len(CASES)
              and all(row['exit_code'] == 0 for row in records))
    paths = [path, root / 'OptiScaler/shaders/hud_copy/HudCopy_Vk.h',
             root / 'OptiScaler/shaders/hud_copy/HudCopy_Vk.cpp']
    report = {'passed': passed, 'source_commit': head.stdout.strip() if not head.returncode else None,
              'source_sha256': {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
              'method_sha256': hashlib.sha256(body.encode()).hexdigest(),
              'generated_fixture_sha256': hashlib.sha256(unit.read_bytes()).hexdigest(),
              'compile_command': command, 'compile_exit': compiled.returncode, 'cases': records,
              'windows_executed': False, 'gpu_executed': False, 'sdk_executed': False,
              'leak_sanitizer_executed': False,
              'boundaries': 'Verbatim production Vulkan Evaluate method; fake shader/graphics/provider/parameter boundaries; no rendered-pixel claim'}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
