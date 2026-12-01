#!/usr/bin/env python3
"""1.1.6 H6: FSR FG on Vulkan asks for a new swapchain with VK_SUBOPTIMAL_KHR from present, never by failing acquire.

Runs the production FSRFG_Vk::AcquireNextImage and FSRFG_Vk::QueuePresent against a fake dispatch table: with a
recreation wanted (_swapchainOutdated) the acquire is forwarded and returns the driver's result, a successful
present returns VK_SUBOPTIMAL_KHR, a failing present keeps its own error; without it everything passes through."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def block(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


PROGRAM = r'''#include <cassert>
#include <cstdint>
#include <cstdio>
#define LOG_WARN(...) ((void)0)
enum VkResult { VK_SUCCESS=0, VK_SUBOPTIMAL_KHR=1000001003, VK_ERROR_OUT_OF_DATE_KHR=-1000001004, VK_ERROR_DEVICE_LOST=-4 };
using VkDevice=void*;using VkSwapchainKHR=void*;using VkSemaphore=void*;using VkFence=void*;using VkQueue=void*;
struct VkPresentInfoKHR{};
int acquires=0;VkResult acquireResult=VK_SUCCESS,presentResult=VK_SUCCESS;
struct Functions{
    VkResult (*pOutAcquireNextImageKHR)(VkDevice,VkSwapchainKHR,uint64_t,VkSemaphore,VkFence,uint32_t*)=
        [](VkDevice,VkSwapchainKHR,uint64_t,VkSemaphore,VkFence,uint32_t* index){++acquires;*index=2;return acquireResult;};
    VkResult (*pOutQueuePresentKHR)(VkQueue,const VkPresentInfoKHR*)=[](VkQueue,const VkPresentInfoKHR*){return presentResult;};
};
struct FSRFG_Vk{
    bool _swapchainOutdated=false;VkQueue _gameQueue=nullptr;Functions _functions;
    VkResult AcquireNextImage(VkDevice,VkSwapchainKHR,uint64_t,VkSemaphore,VkFence,uint32_t*);
    VkResult QueuePresent(VkQueue,const VkPresentInfoKHR*);
};
// @METHODS@
int main(){
    FSRFG_Vk fg;uint32_t index=0;VkPresentInfoKHR info;
    assert(fg.AcquireNextImage(nullptr,nullptr,0,nullptr,nullptr,&index)==VK_SUCCESS&&acquires==1&&index==2);
    assert(fg.QueuePresent(nullptr,&info)==VK_SUCCESS);
    fg._swapchainOutdated=true;index=0;
    assert(fg.AcquireNextImage(nullptr,nullptr,0,nullptr,nullptr,&index)==VK_SUCCESS&&acquires==2&&index==2);
    assert(fg.QueuePresent(nullptr,&info)==VK_SUBOPTIMAL_KHR);
    presentResult=VK_ERROR_DEVICE_LOST;assert(fg.QueuePresent(nullptr,&info)==VK_ERROR_DEVICE_LOST);
    presentResult=VK_ERROR_OUT_OF_DATE_KHR;assert(fg.QueuePresent(nullptr,&info)==VK_ERROR_OUT_OF_DATE_KHR);
    acquireResult=VK_ERROR_OUT_OF_DATE_KHR;assert(fg.AcquireNextImage(nullptr,nullptr,0,nullptr,nullptr,&index)==VK_ERROR_OUT_OF_DATE_KHR);
    std::puts("PASS suboptimal present");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    source = (ROOT / 'OptiScaler/framegen/ffx/FSRFG_Vk.cpp').read_text()
    methods = block(source, 'VkResult FSRFG_Vk::AcquireNextImage(') + '\n' + block(source, 'VkResult FSRFG_Vk::QueuePresent(')
    assert 'return VK_ERROR_OUT_OF_DATE_KHR' not in methods
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'fsrfg_vk.cpp').write_text(PROGRAM.replace('// @METHODS@', methods))
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(out / 'fsrfg_vk.cpp'), '-o',
                        str(out / 'fsrfg_vk')], check=True)
        subprocess.run([str(out / 'fsrfg_vk')], check=True, timeout=60)
    print('PASS test_fsrfg_vk_outdated116')


if __name__ == '__main__':
    sys.exit(main())
