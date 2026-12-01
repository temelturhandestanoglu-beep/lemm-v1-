#!/usr/bin/env python3
"""1.1.6 H6: a failed Vulkan DLSSG create in NVNGX_DLSS_Vk.cpp is not followed by a read of the missing handle.

Both production NVSDK_NGX_VULKAN_CreateFeature / CreateFeature1 FG branches are run against a fake Nvngx_FG whose
create fails and leaves *OutHandle null (as Nvngx_FG.cpp does since MFG Unlocker ngxprov.1): the result is returned
unchanged, no handle is read (ASan/UBSan), and a successful create still logs its handle id."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'OptiScaler/inputs/NVNGX_DLSS_Vk.cpp'


def branches():
    text = SOURCE.read_text()
    found, start = [], 0
    marker = '    if (Nvngx_FG::isVulkanAvailable() && InFeatureID == NVSDK_NGX_Feature_FrameGeneration)\n    {'
    while (start := text.find(marker, start)) != -1:
        end = text.index('\n    }\n', start) + len('\n    }\n')
        found.append(text[start:end])
        start = end
    assert len(found) == 2, len(found)
    return found


PROGRAM = r'''#include <cassert>
#include <cstdio>
#include <format>
#include <string>
#include <vector>
using UINT=unsigned;
enum NVSDK_NGX_Result : unsigned { NVSDK_NGX_Result_Success=1, NVSDK_NGX_Result_Fail=0xBAD00000 };
enum NVSDK_NGX_Feature { NVSDK_NGX_Feature_FrameGeneration=11 };
struct NVSDK_NGX_Handle { unsigned Id; };
struct NVSDK_NGX_Parameter {};
using VkDevice=void*; using VkCommandBuffer=void*;
std::vector<std::string> logs;
#define LOG_INFO(...) logs.push_back("I " + std::format(__VA_ARGS__))
#define LOG_WARN(...) logs.push_back("W " + std::format(__VA_ARGS__))
NVSDK_NGX_Result next=NVSDK_NGX_Result_Fail; NVSDK_NGX_Handle created{42};
struct Nvngx_FG {
    static bool isVulkanAvailable(){ return true; }
    static NVSDK_NGX_Result Create(NVSDK_NGX_Handle** out){ *out = next==NVSDK_NGX_Result_Success ? &created : nullptr; return next; }
    static NVSDK_NGX_Result VULKAN_CreateFeature(VkCommandBuffer, NVSDK_NGX_Feature, NVSDK_NGX_Parameter*, NVSDK_NGX_Handle** out){ return Create(out); }
    static NVSDK_NGX_Result VULKAN_CreateFeature1(VkDevice, VkCommandBuffer, NVSDK_NGX_Feature, NVSDK_NGX_Parameter*, NVSDK_NGX_Handle** out){ return Create(out); }
};
NVSDK_NGX_Result First(VkDevice InDevice, VkCommandBuffer InCmdList, NVSDK_NGX_Feature InFeatureID, NVSDK_NGX_Parameter* InParameters, NVSDK_NGX_Handle** OutHandle)
{
// @FIRST@
    return NVSDK_NGX_Result_Fail;
}
NVSDK_NGX_Result Second(VkCommandBuffer InCmdBuffer, NVSDK_NGX_Feature InFeatureID, NVSDK_NGX_Parameter* InParameters, NVSDK_NGX_Handle** OutHandle)
{
// @SECOND@
    return NVSDK_NGX_Result_Fail;
}
int main(){
    NVSDK_NGX_Parameter p; NVSDK_NGX_Handle* h=reinterpret_cast<NVSDK_NGX_Handle*>(1);
    next=NVSDK_NGX_Result_Fail;
    assert(First(nullptr,nullptr,NVSDK_NGX_Feature_FrameGeneration,&p,&h)==NVSDK_NGX_Result_Fail && h==nullptr);
    assert(Second(nullptr,NVSDK_NGX_Feature_FrameGeneration,&p,&h)==NVSDK_NGX_Result_Fail && h==nullptr);
    assert(logs.size()==2 && logs[0].starts_with("W ") && logs[1].starts_with("W "));
    next=NVSDK_NGX_Result_Success;
    assert(First(nullptr,nullptr,NVSDK_NGX_Feature_FrameGeneration,&p,&h)==NVSDK_NGX_Result_Success && h==&created);
    assert(Second(nullptr,NVSDK_NGX_Feature_FrameGeneration,&p,&h)==NVSDK_NGX_Result_Success);
    assert(logs.size()==4 && logs[2]=="I Creating new modded DLSSG feature with HandleId: 42" && logs[3]==logs[2]);
    std::puts("PASS failed create");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    first, second = branches()
    assert 'VULKAN_CreateFeature1(' in first and 'VULKAN_CreateFeature(' in second
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'ngx_vk.cpp').write_text(PROGRAM.replace('// @FIRST@', first).replace('// @SECOND@', second))
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(out / 'ngx_vk.cpp'), '-o',
                        str(out / 'ngx_vk')], check=True)
        subprocess.run([str(out / 'ngx_vk')], check=True, timeout=60)
    print('PASS test_ngx_vk_fg_failed_create116')


if __name__ == '__main__':
    sys.exit(main())
