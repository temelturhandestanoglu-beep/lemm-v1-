#!/usr/bin/env python3
"""1.1.8 source contract of the OpenNR v0.7.1 frame generation port.

Checks what this release promises and the Lemmylevni fixes carried into OpenNR's code:

- MFGUnlocker.asi is not loaded unless [Plugins] LoadMfgUnlocker is set; the built-in XeFG unlock runs instead.
- No present-time guide-safety gate is left that could switch frame generation off and on (ANR/Daniel/XeFG).
- OpenFG: its own switch drives frame generation on FSR FG's swapchain; multiplier above 2X and the pacer/Vulkan
  options are clamped off (their hooks are not in this build); the menu disables OpenFG without OpenFgRuntime.dll
  and on D3D9 and Vulkan; DllMain routes it like OpenNR (DLSS-FG provider on the game's DLSS-FG, else FSR FG).
- Carried over: FSR FG Vulkan present-time recreation request, the D3D11/D3D12 GPU timing split, owned COM proxy
  replacement, non-blocking UI allocator, GPU copy quarantine, thread-local resize guards.

Behaviour is exercised by test_guide_policy118 (D3D11 bridge), test_final_image_policy118 (DX12 final image) and the
carried-over regressions (test_upstream_stability23, test_ffx_vulkan_query20, test_com_init104, test_gpu_retirement103,
test_gpu_copy_quarantine103, test_native_owner103, test_fsrfg_vk_outdated116).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
O = ROOT / 'OptiScaler'


def read(p):
    return (O / p).read_text(encoding='utf-8')


def between(text, a, b):
    i = text.index(a)
    return text[i:text.index(b, i)]


config_h, config_cpp, dllmain, util = read('Config.h'), read('Config.cpp'), read('dllmain.cpp'), read('Util.cpp')
menu, state = read('menu/menu_common.cpp'), read('State.h')

# MFGUnlocker stays off by default; the plugin is skipped and does not own the XeFG provider.
assert 'CustomOptional<bool> LoadMfgUnlocker { false };' in config_h
assert 'fileName == L"mfgunlocker.asi" && !Config::Instance()->LoadMfgUnlocker.value_or_default()' in dllmain
assert '!Config::Instance()->LoadMfgUnlocker.value_or_default()' in between(util, 'bool Util::MfgUnlockerOwnsProvider', '\n}\n')

# No present-time guide gate: these switched FG Off/On (80-140 ms Present stalls at 4K).
gates = ('PauseForMissingHostGuides', 'SkipPresentAdmission', 'HostGuidePresentSafe', 'DanielPresentSafe',
         'PrepareDanielPresentation', 'ForwardWithGuideSafety', 'FinalImageRetire::Skip')
for path in ('with_dx12/dx11_with_dx12_sc.cpp', 'with_dx12/dx9_with_dx12.cpp', 'menu/menu_overlay_dx.cpp',
             'hooks/FG_Hooks.cpp', 'wrapped/wrapped_swapchain.cpp', 'framegen/dlssg/DLSSG_Dx12.cpp',
             'framegen/xefg/XeFG_Dx12.cpp'):
    text = read(path)
    for gate in gates:
        assert gate not in text, (path, gate)

# The D3D9 route withholds no FG frame either: own textures with a reset.
dx9 = read('with_dx12/dx9_with_dx12.cpp')
assert 'guides.resetOnlyMotion && guides.resetOnlyDepth' in dx9 and 'Counter::GuideGapReset' in dx9

# OpenFG settings and routing.
assert '    OpenFG = 7,' in state and 'bool openFgActive = false;' in state
clamp = between(config_cpp, 'if (OpenFGMultiplier.value_or_default() > 2)', 'OpenFGVulkanNative.set_volatile_value(false);')
for key in ('OpenFGMultiplier.set_volatile_value(2)', 'OpenFGOwnPacing.set_volatile_value(false)',
            'OpenFGVulkanFinalImage.set_volatile_value(false)'):
    assert key in clamp, key
assert ('if (State::Instance().openFgActive && State::Instance().activeFgOutput == FGOutput::FSRFG)\n'
        '        return OpenFGEnabled.value_or_default();') in config_cpp
route = between(dllmain, 'const bool openFgOutput = State::Instance().activeFgOutput == FGOutput::OpenFG;',
                'State::Instance().openFgActive =')
assert 'OpenFG::OnGameDlssg(State::Instance().activeFgInput)' in route
assert 'State::Instance().activeFgOutput = FGOutput::FSRFG;' in route

# Menu: OpenFG needs its runtime, D3D12 or the D3D11 bridge; the final-image route has its own switch.
assert 'L"OpenFgRuntime.dll"' in menu
assert 'outputOptions[openfgOutputIndex].set_disabled(!openFgRuntime,' in menu
assert 'outputOptions[openfgOutputIndex].set_disabled((state.swapchainApi != API::DX12 && !openFgDx11) || d3d9Route,' in menu
assert 'ConfigCheckbox("OpenFG son görüntüde (deneysel)", config->OpenFGFinalImage,' in menu
assert 'nvngxOptions.back().set_disabled(!openFgRuntime, "OpenFgRuntime.dll yok");' in menu

# Carried-over Lemmylevni fixes inside OpenNR's code.
vk = read('framegen/ffx/FSRFG_Vk.cpp')
assert 'return VK_SUBOPTIMAL_KHR;' in between(vk, 'VkResult FSRFG_Vk::QueuePresent', '\n}\n')
assert 'return VK_ERROR_OUT_OF_DATE_KHR;' not in between(vk, 'VkResult FSRFG_Vk::AcquireNextImage', '\n}\n')
hooks = read('hooks/FG_Hooks.cpp')
assert 'dynamic_cast<IFeature_Dx11*>(currentFeature)' in hooks
assert 'currentFeature->Api() == API::DX12 && !currentFeature->IsWithDx12()' in hooks
assert 'inline static thread_local bool _skipResize = false;' in read('hooks/FG_Hooks.h')
ifg = read('framegen/IFGFeature.h')
assert 'template <typename T> void ReplaceWithRealObject(' in ifg
for path in ('framegen/IFGFeature_Dx12.cpp', 'framegen/xefg/XeFG_Dx12.cpp', 'framegen/ffx/FSRFG_Dx12.cpp'):
    text = read(path)
    assert 'ReplaceWithRealObject(__FUNCTION__,' in text, path
    assert '[i] = allocator;' not in text and '[i] = cmdList;' not in text, path
ifg12 = read('framegen/IFGFeature_Dx12.cpp')
assert 'WaitForSingleObject(_uiFenceEvent' not in between(ifg12, 'bool IFGFeature_Dx12::WaitForUIAllocator', '\n}\n')
assert ifg12.count('GpuCopyRetirement103::Replacement ownership(*target,device,inDesc);') == 2

print('GREEN: 1.1.8 FG port contract (MFGUnlocker off, no present gates, OpenFG gating, carried-over fixes)')
