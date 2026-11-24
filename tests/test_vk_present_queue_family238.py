#!/usr/bin/env python3
"""Compile production Vulkan queue capture, dispatch selection and binary-wait consumption."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from test_present_guide_safety import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    hook = (root / 'OptiScaler/hooks/Vulkan_Hooks.cpp').read_text()
    vk = (root / 'OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp').read_text()
    init = block(vk, '    bool InitVulkan()')
    process = block(vk, 'bool Process(VkQueue queue, VkPresentInfoKHR& present)')
    shared = block(vk, '    bool ProcessShared(')
    device_begin = hook.index('    if (result == VK_SUCCESS && !State::Instance().vulkanSkipHooks &&',
                              hook.index('        Hudfix_Vk::HookDevice(*pDevice);'))
    device_capture = hook[device_begin:
                          hook.index('    if (Config::Instance()->DlssNrEnabled.value_or_default())',
                                     hook.index('        RecordNrPresentQueues(physicalDevice, *pDevice, nullptr);'))]
    swap_capture = block(hook, '        if (Config::Instance()->DlssNrPresent.value_or_default())',
                         hook.index('auto hwnd = VulkanHooks::SurfaceWindow(pCreateInfo->surface);'))
    sections = {
        'CREATE_PREFLIGHT': hook[hook.index('    if (!pCreateInfo)\n        return o_CreateSwapchainKHR'):
                                 hook.index('    // The Reflex output needs the swapchain')],
        'PRESENT_PROTECTED': hook[hook.index('    if (protectedPresentTargets.Contains(pPresentInfo))'):
                                  hook.index('    auto fg = State::Instance().currentVkFG;',
                                             hook.index('    if (protectedPresentTargets.Contains(pPresentInfo))'))],
        'HIDE_PROTECTED': block(vk, 'void ProtectedPresent('),
        'TARGET_GATE': block(process, '    if (upscaler || bridge.swapchain != present.pSwapchains[0] || bridge.stopped)'),
        'LIVE_PHYSICAL': block(vk, 'VkPhysicalDevice LivePhysicalDevice('),
        'SAME_ADAPTER': block(vk, '    bool SameAdapter('),
        'DEVICE_CAPTURE': device_capture, 'SWAP_CAPTURE': swap_capture,
        'QUEUE_METADATA': hook[hook.index('struct NrPresentQueues'):hook.index('static std::mutex _vkApiVersionMutex;')],
        'INIT': init[:init.index('        VkCommandBufferAllocateInfo')],
        'SUBMIT': block(vk, '    bool Submit(Step& step,'),
        'SPENT': block(vk, '    static void Spent('),
        'INPUT_SUBMIT': shared[shared.index('        std::vector<VkSemaphore> waits('):shared.index('        sharedInitialized = true;')],
        'CREATED': block(vk, 'void Created(VkInstance instance,'),
        'PROCESS': process[process.index('    AmdPresentExperimental::BridgeSourceAttempt attempt'):process.index('    nrTiming.Add')],
    }
    unit = Path(__file__).with_name('vk_present_queue_family238.cpp.in').read_text()
    for key, code in sections.items():
        unit = unit.replace('// @' + key + '@', code)
    cpp, exe = out / 'queue-family.cpp', out / 'queue-family'
    cpp.write_text(unit)
    command = ['c++', '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)]
    subprocess.run(command, check=True)
    result = subprocess.run([str(exe)], capture_output=True, text=True)
    output = result.stdout + result.stderr
    print(output, end='')
    (out / 'results.json').write_text(json.dumps({
        'exit': result.returncode, 'command': command, 'output': output,
        'sections_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sections.items()},
        'native_driver': False, 'physical_gpu': False,
    }, indent=2) + '\n')
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
