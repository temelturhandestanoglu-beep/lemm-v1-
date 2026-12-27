#pragma once

#include <fsr4/PresetStatus.h>
#include <upscalers/FeatureSnapshot.h>

// Only values cross into ImGui. In particular neither the NGX handle nor a provider is borrowed.
class MenuFeature final : public FsrProvider::PresetSource
{
    NVSDK_NGX_Handle handle {};
    Upscaler type;
    API api;
    feature_version version;
    std::optional<uint32_t> preset;
    unsigned renderW, renderH, targetW, targetH, displayW, displayH;
    long frames;
    size_t jitter;
    float sharpness;
    bool ready, frozen, interop, hdr, exposure, inverted, linear, lowRes, jittered, dynamic, reactive;

    explicit MenuFeature(IFeature& f)
        : type(f.GetUpscalerType()), api(f.Api()), version(f.Version()), preset(FsrProvider::PresetSource::Read(&f)),
          renderW(f.RenderWidth()), renderH(f.RenderHeight()), targetW(f.TargetWidth()), targetH(f.TargetHeight()),
          displayW(f.DisplayWidth()), displayH(f.DisplayHeight()), frames(f.FrameCount()), jitter(f.JitterCount()),
          sharpness(f.Sharpness()), ready(f.IsInited()), frozen(f.IsFrozen()), interop(f.IsWithDx12()), hdr(f.IsHdr()),
          exposure(f.AutoExposure()), inverted(f.DepthInverted()), linear(f.DepthLinear()), lowRes(f.LowResMV()),
          jittered(f.JitteredMV()), dynamic(f.DynamicResolution()), reactive(f.AccessToReactiveMask())
    {
        if (const auto* id = f.Handle())
            handle.Id = id->Id;
    }

  public:
    static std::optional<MenuFeature> Capture(const PublishedFeature<IFeature>& slot)
    {
        if (auto feature = slot.TryRead())
            return MenuFeature(*feature.get());
        return std::nullopt;
    }

    const NVSDK_NGX_Handle* Handle() const { return &handle; }
    Upscaler GetUpscalerType() const { return type; }
    API Api() const { return api; }
    feature_version Version() const { return version; }
    std::string Name() const { return UpscalerDisplayName(type); }
    std::string ShortName() const { return UpscalerShortName(type); }
    std::optional<uint32_t> ConfirmedPreset() const override { return preset; }
    unsigned RenderWidth() const { return renderW; }
    unsigned RenderHeight() const { return renderH; }
    unsigned TargetWidth() const { return targetW; }
    unsigned TargetHeight() const { return targetH; }
    unsigned DisplayWidth() const { return displayW; }
    unsigned DisplayHeight() const { return displayH; }
    long FrameCount() const { return frames; }
    size_t JitterCount() const { return jitter; }
    float Sharpness() const { return sharpness; }
    bool IsInited() const { return ready; }
    bool IsFrozen() const { return frozen; }
    bool IsWithDx12() const { return interop; }
    bool IsHdr() const { return hdr; }
    bool AutoExposure() const { return exposure; }
    bool DepthInverted() const { return inverted; }
    bool DepthLinear() const { return linear; }
    bool LowResMV() const { return lowRes; }
    bool JitteredMV() const { return jittered; }
    bool DynamicResolution() const { return dynamic; }
    bool AccessToReactiveMask() const { return reactive; }
};
