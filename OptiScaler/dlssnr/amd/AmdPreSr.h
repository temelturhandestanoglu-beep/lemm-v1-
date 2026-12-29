#pragma once
#include <d3d12.h>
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
    bool frameReuseEligible = true;
    bool continuityCrop = false;
    bool terminalImage = false; // No downstream temporal consumer uses the current frame guides.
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
    // A DRS-only model reset does not change the game's independent 1x1 exposure signal.
    bool subrectOnly = false;
    // A cleared motion surface may stay bound while optical flow starts up.
    bool fastMotionAvailable = true;
    // Auto detail needs an explicitly reported active grid and scales, not the legacy allocation fallback.
    bool postMotionConfirmed = false;
    // Optional synchronous Record output. Only meaningful with a returned image.
    bool* dualHaloApplied = nullptr;
    // Optional opt-in for #503. The pointer is local to this synchronous Record, never a queued job.
    bool* ghost503Ready = nullptr;
    // A duplicate Evaluate shares the pending job. It is not a second failed measurement.
    bool* duplicateEvaluation = nullptr;
    // A warped texture may be reused across distinct game inputs. Only for this synchronous Record.
    const Frame* evaluationInput = nullptr;
    // Only the #503 filter copy sets this. The DX11 source DSV's storage can change
    // while the converted guide remains R32_FLOAT. Zero means no DX11 conversion.
    UINT depthSourceFormat = 0;
    // Present-only working-grid transition. Nonzero passes identifies the
    // settings frozen before the warp for this one synchronous Record.
    struct GridSettings
    {
        UINT passes = 0, flags = 0;
        bool temporal = false, jitter = false;
        bool pending = true;   // no idle-builder proof yet
        bool retained = false; // this call still uses the previous working grid
    } grid {};
    bool terminalFallback503 = false; // Permit delayed Present only if this very job rejects Silver.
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
    float modelScale = 1;
    UINT passes = 1;
    // Person protection: the first pass's answer as well (Host::FirstPass), mochizuki with two or more
    // passes.
    bool firstPass = false;
    // Graphics preference from the bridge; each Record still requires admission.
    int spinDraw = 0;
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
