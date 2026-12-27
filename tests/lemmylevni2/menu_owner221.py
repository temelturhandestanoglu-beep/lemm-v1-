"""Compile the real menu snapshot and exercise feature replacement without a graphics runtime."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler'
menu = (root / 'menu/menu_common.cpp').read_text(encoding='utf-8-sig')
assert 'ctx.currentFeature = ctx.state.currentFeature;' not in menu, 'menu still borrows a raw feature for the whole frame'
assert 'MenuFeature::Capture(' in menu
assert '.currentFeature->' not in menu.replace('ctx.currentFeature->', '')
for api in ('Dx11', 'Dx12', 'Vk'):
    for path in (f'inputs/NVNGX_DLSS_{api}.cpp', f'upscalers/FeatureProvider_{api}.cpp'):
        assert 'currentFeature.Withdraw(' in (root / path).read_text(encoding='utf-8-sig'), path
for path in ('framegen/xefg/XeFG_Dx12.cpp', 'framegen/ffx/FSRFG_Dx12.cpp', 'wrapped/wrapped_swapchain.cpp',
             'hooks/FG_Hooks.cpp', 'hooks/Vulkan_Hooks.cpp', 'dlssnr/DlssNr_Menu.cpp'):
    assert 'currentFeature.TryRead()' in (root / path).read_text(encoding='utf-8-sig'), path

cpp = r"""
#include <cassert>
#include <atomic>
#include <cstdint>
#include <memory>
#include <string>
#include <thread>
#include <upscalers/FeatureSnapshot.h>
#include <fsr4/PresetStatus.h>
struct feature_version { unsigned major, minor, patch; };
enum class Upscaler { FFX };
enum class API { DX12 };
struct NVSDK_NGX_Handle { unsigned Id; };
std::string UpscalerDisplayName(Upscaler) { return "FFX"; }
std::string UpscalerShortName(Upscaler) { return "FSR"; }
struct IFeature : FsrProvider::PresetSource {
    NVSDK_NGX_Handle handle;
    explicit IFeature(unsigned id) : handle{id} {}
    std::optional<uint32_t> ConfirmedPreset() const override { return 2; }
    NVSDK_NGX_Handle* Handle() { return &handle; }
    Upscaler GetUpscalerType() { return Upscaler::FFX; }
    API Api() { return API::DX12; }
    feature_version Version() { return {4,0,1}; }
    long FrameCount() { return handle.Id; }
    size_t JitterCount() { return 3; }
    float Sharpness() { return 0.6f; }
    unsigned RenderWidth() { return handle.Id; }
    unsigned TargetWidth() { return handle.Id*2; }
    unsigned DisplayWidth() { return handle.Id*2; }
    unsigned RenderHeight() { return 720; }
    unsigned TargetHeight() { return 1440; }
    unsigned DisplayHeight() { return 1440; }
    bool IsInited() { return true; }
    bool IsFrozen() { return false; }
    bool IsWithDx12() { return false; }
    bool IsHdr() { return true; }
    bool AutoExposure() { return true; }
    bool DepthInverted() { return true; }
    bool DepthLinear() { return false; }
    bool LowResMV() { return true; }
    bool JitteredMV() { return false; }
    bool DynamicResolution() { return false; }
    bool AccessToReactiveMask() { return true; }
};
#include <menu/MenuFeature.h>
int main() {
    PublishedFeature<IFeature> slot;
    assert(!slot && !slot.TryRead() && !MenuFeature::Capture(slot));
    auto old = std::make_unique<IFeature>(720);
    auto next = std::make_unique<IFeature>(1080);
    slot = old.get();
    assert(old.get() == slot && slot != nullptr && slot->RenderWidth() == 720);
    assert(std::to_address(slot) == old.get());
    {
        auto read = slot.TryRead();
        assert(read && read.get() == old.get());
        assert(!slot.TryRead() && !MenuFeature::Capture(slot));
        read.Reset();
        assert(!read && slot.TryRead());
    }
    auto copy = MenuFeature::Capture(slot);
    slot = next.get();
    assert(!slot.Withdraw(old.get()) && slot == next.get());
    old.reset();
    assert(copy && copy->RenderWidth() == 720 && copy->TargetWidth() == 1440);
    assert(copy->Handle()->Id == 720 && copy->Name() == "FFX" && copy->ShortName() == "FSR");
    assert(copy->IsHdr() && copy->FrameCount() == 720 && copy->Version().major == 4);
    assert(FsrProvider::PresetSource::Read(&*copy) == 2);
    assert(slot.Clear() == next.get() && !slot);
    next.reset();
    std::atomic<bool> stop {false};
    std::atomic<unsigned> samples {0};
    auto present = [&] {
        while (!stop.load()) {
            if (auto view = MenuFeature::Capture(slot)) {
                assert(view->RenderWidth()*2 == view->DisplayWidth());
                assert(view->Handle()->Id == view->RenderWidth());
                ++samples;
            }
        }
    };
    auto first = std::make_unique<IFeature>(1);
    slot = first.get();
    std::thread xefg(present), fsr(present);
    while (!samples.load()) std::this_thread::yield();
    for (unsigned i=2; i<20002; ++i) {
        auto second = std::make_unique<IFeature>(i);
        if (i%2) {
            slot = second.get();
            assert(!slot.Withdraw(first.get()));
        } else {
            assert(slot.Withdraw(first.get()));
            slot = second.get();
        }
        first = std::move(second);
    }
    assert(slot.Withdraw(first.get()));
    first.reset();
    stop = true;
    xefg.join();
    fsr.join();
    assert(!slot);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'menu-owner'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O1', '-pthread', '-fno-omit-frame-pointer',
                    '-fsanitize=address,undefined', '-no-pie', '-I', str(root), '-x', 'c++', '-', '-o', exe],
                   input=cpp, text=True, check=True)
    env = os.environ.copy()
    # LeakSanitizer cannot attach inside a traced executor. Address and UB checks stay enabled.
    env.setdefault('ASAN_OPTIONS', 'detect_leaks=0')
    subprocess.run([exe], check=True, timeout=30, env=env)
print('Menu owner: detached values, replacement, two present readers, 20000 releases passed under ASan/UBSan')
