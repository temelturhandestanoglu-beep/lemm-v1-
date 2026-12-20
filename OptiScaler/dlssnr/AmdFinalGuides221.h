#pragma once
#include <Config.h>
#include <State.h>
#include <Util.h>
#include <dlssnr/amd/AmdBridge.h>
#include <dlssnr/amd/PresentExperimental.h>
#include <dlssnr/backend/Selector.h>
#include <framegen/IFGFeature_Dx12.h>
#include <algorithm>
#include <cmath>

// Game-side Present only. The provider owns the one prepare/dispatch in FGHooks::FGPresent.
namespace LemmyAmd221
{
inline bool Bound()
{
    auto& s = State::Instance();
    return s.activeFgOutput == FGOutput::FSRFG && s.amdFinal221 && s.amdMfgBound22.load() &&
           s.activeFgInput == FGInput::Upscaler;
}

inline void Miss(IFGFeature_Dx12* fg)
{
    auto& state = State::Instance();
    state.amdGuides221.store(false);
    // Clear a pending automatic resume as well. The next valid pair is what permits activation.
    if (state.amdFinal221 && state.activeFgOutput == FGOutput::FSRFG && fg && fg == state.currentFG && fg->IsActive())
        fg->Disable();
}

inline bool Matches(ID3D12Resource* resource, DXGI_FORMAT format, UINT width, UINT height)
{
    if (!resource)
        return false;
    const auto d = resource->GetDesc();
    return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.Width == width && d.Height == height &&
           d.Format == format && d.SampleDesc.Count == 1 && d.DepthOrArraySize == 1 && d.MipLevels == 1 &&
           !(d.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE);
}

inline void Feed(IFGFeature_Dx12* fg, ID3D12Device* device, UINT width, UINT height, bool enabled, bool ready,
                 const AmdPresentExperimental::Guides& guides, double baseMs)
{
    auto& state = State::Instance();
    if (!Bound() || fg != state.currentFG)
        return;
    const bool previous = state.amdGuides221.exchange(false);
    if (!device || !fg || !width || !height || width > 16384 || height > 16384)
        return Miss(fg);

    FG_Constants constants {};
    constants.flags |= FG_Flags::DisplayResolutionMVs;
    constants.displayWidth = width;
    constants.displayHeight = height;
    if (!enabled)
    {
        fg->EvaluateState(device, constants);
        return Miss(fg);
    }
    if (!ready || guides.width != width || guides.height != height ||
        !Matches(guides.motion.Get(), DXGI_FORMAT_R16G16_FLOAT, width, height) ||
        !Matches(guides.depth.Get(), DXGI_FORMAT_R32_FLOAT, width, height))
        return Miss(fg);

    UINT64 lastWidth = 0;
    UINT lastHeight = 0;
    fg->GetInterpolationRect(lastWidth, lastHeight);
    const bool timed = std::isfinite(baseMs) && baseMs > 0;
    const bool reset = !previous || !fg->IsActive() || fg->IsPaused() || guides.reset || state.fgChanged ||
                       state.scChanged || lastWidth != width || lastHeight != height || !timed || baseMs >= 250;

    // StartNewFrame advances the provider's warm-up counter even while paused. Never publish half a pair.
    fg->StartNewFrame();
    fg->SetFrameTimeDelta(timed ? std::clamp(baseMs, 1.0, 100.0) : 1000.0 / 60.0);
    fg->EvaluateState(device, constants);
    if (!fg->IsActive())
        return;
    if (fg->IsPaused() || !fg->FrameGenerationContext())
        return Miss(fg);

    // Optical-flow vectors are in display pixels. The synthetic depth plane is 0.5, with no game camera.
    fg->SetCameraValues(0.1f, 1000.0f, 1.5707963f, float(width) / float(height), 1.f);
    fg->SetMVScale(1.f, 1.f);
    fg->SetJitter(0.f, 0.f);
    fg->SetReset(reset);
    fg->SetInterpolationPos(0, 0);
    fg->SetInterpolationRect(width, height);
    Dx12Resource resource {};
    resource.width = width;
    resource.height = height;
    resource.state = D3D12_RESOURCE_STATE_COMMON;
    resource.validity = FG_ResourceValidity::UntilPresent;
    resource.type = FG_ResourceType::Velocity;
    resource.resource = guides.motion.Get();
    if (!fg->SetResource(&resource))
        return Miss(fg);
    resource.type = FG_ResourceType::Depth;
    resource.resource = guides.depth.Get();
    if (!fg->SetResource(&resource))
        return Miss(fg);
    state.amdGuides221.store(true);
}

// The DX11 bridge has already ordered its copy on this game's presentation queue. The native route
// enters here once in FGPresent. Neither route calls XeFG's pacing logic or a separate limiter.
inline void RenderFinal(IDXGISwapChain* sc, bool bridge, double lastReturnMs)
{
    auto& state = State::Instance();
    auto* fg = state.currentFG;
    if (!Bound() || !sc || sc != state.currentFGSwapchain || state.currentFeature)
        return;
    if (!fg || !AmdPresentExperimental::IsTarget())
        return Miss(fg);
    auto* queue = fg->GetCommandQueue();
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    DXGI_SWAP_CHAIN_DESC desc {};
    if (!queue || FAILED(queue->GetDevice(IID_PPV_ARGS(&device))) || FAILED(sc->GetDesc(&desc)) ||
        !desc.BufferDesc.Width || !desc.BufferDesc.Height || (desc.OutputWindow && IsIconic(desc.OutputWindow)))
        return Miss(fg);

    const auto& config = *Config::Instance();
    // An explicit NrBackend=off still permits the presenter's independent optical flow for AMD.
    const bool neural = config.DlssNrEnabled.value_or_default() && DlssNr::Backend::PresentRuntimeSupported();
    const bool enabled = config.IsFGEnabled();
    AmdPresentExperimental::Guides guides;
    bool ready = false;
    if (neural || enabled)
    {
        auto settings = DlssNr::AmdBridge::SettingsFromConfig(config, config.AmdNrScale.value_or_default());
        settings.spinDraw = 0;
        ready =
            AmdPresentExperimental::Render(sc, queue, Util::DllPath().parent_path(), settings,
                                           enabled ? &guides : nullptr, neural, bridge, !enabled && !fg->IsActive());
    }
    const double baseMs = bridge && lastReturnMs > 0 ? Util::MillisecondsNow() - lastReturnMs : state.lastFGFrameTime;
    Feed(fg, device.Get(), desc.BufferDesc.Width, desc.BufferDesc.Height, enabled, ready, guides, baseMs);
}
} // namespace LemmyAmd221
