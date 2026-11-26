#pragma once
#include <d3d12.h>
#include <framegen/lifecycle/FrameBundle.h>
#include <filesystem>
#include <functional>
#include <string>

namespace AmdPreSr
{
struct Frame
{
    ID3D12Resource *colour = nullptr, *motion = nullptr, *depth = nullptr, *exposure = nullptr;
    UINT width = 0, height = 0;
    float motionScaleX = 1, motionScaleY = 1;
    // Active display extent, excluding allocation padding; zero means render-resolution vectors.
    UINT motionWidth = 0, motionHeight = 0;
    float preExposure = 1, exposureScale = 1;
    bool reset = false, depthInverted = false;
    // NGX Jitter_Offset in render pixels, zero when the motion vectors already carry the jitter.
    float jitterX = 0, jitterY = 0;
    // Post-upscale placement: colour is the frame the upscaler (or Ray Reconstruction) finished,
    // so the game's guides belong to the smaller render grid rather than to it. The guide
    // conversion ratio-samples them up to the model's working size instead of requiring that they
    // cover the colour extent, which is the one rule the pre-SR placement can take for granted.
    bool afterUpscale = false;
    // Active extent of motion and depth, when it is not the colour's. Zero keeps the pre-SR
    // meaning: the guides share the colour's active extent.
    UINT guideWidth = 0, guideHeight = 0;
    // The model's extent under a game's dynamic resolution: the largest frame seen, which a smaller one is resampled
    // up to. Zero sizes the model from the frame.
    UINT fixedWidth = 0, fixedHeight = 0;
    D3D12_RESOURCE_STATES colourState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    D3D12_RESOURCE_STATES motionState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    D3D12_RESOURCE_STATES depthState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    D3D12_RESOURCE_STATES exposureState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    // Bound to this colour source before any FP16 copy or foveation warp.
    bool danielEncodedSdr = false;
    FrameLifecycle::FrameIdentity identity{};
    std::uint64_t nrEpoch = 0;
};
struct LookSettings
{
    bool enabled = false;
    UINT appearance = 2, inspect = 0;
    bool detectSkin = true;
    float mix = 1, materialDetail = 1.15f, shapeDefinition = 1.2f, localLighting = 1.15f;
    float skinDetail = 1.1f, skinSoftness = .486f, specularControl = .58f, highlightRollOff = .9f;
    float colourSeparation = 0, shadowDepth = .2f, antiHalo = .901f, flatAreaProtection = 0;
    float tone = 0, exposureEV = 1, contrast = 1, saturation = 1, highlightCompression = 0;
};
struct RtgiSettings
{
    bool enabled = false;
    UINT quality = 2, denoiser = 1, inspect = 0;
    float mix = 1, lighting = 5, occlusion = 1, ambient = 1;
    float thickness = .1f, smoothness = .5f, fade = .3f, fov = 60, farPlane = 600;
    float contact = 0, saturation = 1, radius = 1;
    bool operator==(const RtgiSettings&) const = default;
};
struct Settings
{
    UINT encoding = 1; // 1 Linear, 2 sRGB, 3 Gamma 2.2
    bool everyFrame = false;
    bool fixedSeed = false;
    // How many frames may be running at the NR stage at once. Too few and a frame that
    // finds every buffer busy carries no NR at all. In one YYSLS AB session the
    // counter rose by about 1200-1440 per two-slot segment and stayed flat with
    // three; the log and PresentMon windows were not aligned, so this is not a
    // skip rate. Onimusha had no skips at either two or three.
    // See AmdPreSr.cpp for what the bound costs in memory.
    UINT slots = 3;
    bool toneChannels = false;
    float modelScale = 1;
    UINT passes = 1;
    // Person protection: the first pass's answer as well (Host::FirstPass), lmxxf and mochizuki with two or more
    // passes.
    bool firstPass = false;
    // The candidate's first admitted frame uses the same raw guide descriptors
    // as strict preparation; optional guide conversion follows that admission.
    bool rawGuidesForActivation = false;
    // Graphics preference from the bridge; each Record still requires admission.
    int spinDraw = 0;
    float tone = 0, structure = 1, skin = 1;
    // Share of the network's effect, 1 = the runtime's default Scale of 4/128.
    float strength = 1;
    // The runtime's Quality: true = fast, false = reference (0.4.2 and later).
    bool fast = true;
    // The runtime's ToneCurve: 0 Reinhard, 1 ACES (0.4.0 and later).
    UINT toneCurve = 0;
    // The runtime's ToneLift (0-0.25) and UseGameExposure (false = its own auto-exposure), 0.4.0 and later.
    float toneLift = 0;
    bool gameExposure = true;
    // Legacy common style value: 0 Standard, 1 Natural, 2 Cinematic (0.3.3 and later).
    UINT style = 0;
    LookSettings look;
    RtgiSettings rtgi;
};
inline DXGI_FORMAT DepthReadFormat(DXGI_FORMAT f)
{
    switch (f)
    {
    case DXGI_FORMAT_R32_TYPELESS:
    case DXGI_FORMAT_R32_FLOAT:
        return DXGI_FORMAT_R32_FLOAT;
    case DXGI_FORMAT_R16_TYPELESS:
    case DXGI_FORMAT_R16_UNORM:
        return DXGI_FORMAT_R16_UNORM;
    case DXGI_FORMAT_R16_FLOAT:
        return DXGI_FORMAT_R16_FLOAT;
    case DXGI_FORMAT_R24G8_TYPELESS:
    case DXGI_FORMAT_R24_UNORM_X8_TYPELESS:
        return DXGI_FORMAT_R24_UNORM_X8_TYPELESS;
    case DXGI_FORMAT_R32G8X24_TYPELESS:
    case DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS:
        return DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS;
    default:
        return DXGI_FORMAT_UNKNOWN;
    }
}
inline DXGI_FORMAT ReadFormat(DXGI_FORMAT f)
{
    switch (f)
    {
    case DXGI_FORMAT_R16G16B16A16_TYPELESS:
        return DXGI_FORMAT_R16G16B16A16_FLOAT;
    case DXGI_FORMAT_R32G32B32A32_TYPELESS:
        return DXGI_FORMAT_R32G32B32A32_FLOAT;
    case DXGI_FORMAT_R8G8B8A8_TYPELESS:
        return DXGI_FORMAT_R8G8B8A8_UNORM;
    case DXGI_FORMAT_R10G10B10A2_TYPELESS:
        return DXGI_FORMAT_R10G10B10A2_UNORM;
    // Motion vectors: Watch Dogs: Legion hands R16G16_TYPELESS.
    case DXGI_FORMAT_R16G16_TYPELESS:
        return DXGI_FORMAT_R16G16_FLOAT;
    case DXGI_FORMAT_R32G32_TYPELESS:
        return DXGI_FORMAT_R32G32_FLOAT;
    default:
        return f;
    }
}
} // namespace AmdPreSr
