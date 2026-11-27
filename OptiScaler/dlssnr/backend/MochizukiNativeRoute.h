#pragma once
#include <stdint.h>

namespace mochi::native {
enum class Source { CaptureAdapter, NativeGame };
enum class GraphicsApi { Unknown, D3D11, D3D12, Vulkan };
enum class Placement { BeforeUpscale, AfterUpscale, Present };
enum class Route { Compatibility, Native, Unsupported };
enum class Feature : uint64_t {
    None = 0, Layers = 1ull, Wilsjo2 = 2ull, FrameReuse = 4ull, Interleaved = 8ull,
    HudFix = 16ull, FrameGenerationGuides = 32ull, D3D12Passthrough = 64ull,
    OfficialComposition = 128ull, NativeControls = 256ull,
};
constexpr Feature operator|(Feature a, Feature b) { return Feature(uint64_t(a) | uint64_t(b)); }
constexpr Feature& operator|=(Feature& a, Feature b) { return a = a | b; }
constexpr bool has(Feature a, Feature b) { return (uint64_t(a) & uint64_t(b)) != 0; }
enum class RouteReason {
    Ready, NativeModuleUnavailable, NativeSourceRequired, GraphicsApiUnknown,
    FrameReuseNeedsPresent, MotionVectorsRequired, FrameReuseInterleavedConflict,
    D3D12Required
};
struct RouteRequest {
    Source source = Source::CaptureAdapter;
    GraphicsApi api = GraphicsApi::Unknown;
    Placement placement = Placement::AfterUpscale;
    Feature requested = Feature::None;
    bool native_available = false;
    bool real_motion_vectors = false;
};
struct Election { Route route; RouteReason reason; const char* detail; };
inline Election elect(const RouteRequest& r) {
    if (r.source == Source::CaptureAdapter) {
        if (r.requested != Feature::None)
            return {Route::Unsupported, RouteReason::NativeSourceRequired,
                    "Bu ayar oyun kaynakli Mochi yolunu gerektirir; F5/capture kaynagina uygulanamaz."};
        return {Route::Compatibility, RouteReason::Ready, "Mochi 0.1.0 kaynak bagdastiricisi"};
    }
    if (!r.native_available)
        return {Route::Unsupported, RouteReason::NativeModuleUnavailable, "MochizukiNative.dll hazir degil."};
    if (r.api == GraphicsApi::Unknown)
        return {Route::Unsupported, RouteReason::GraphicsApiUnknown, "Oyunun grafik API'si henuz belirlenmedi."};
    if (has(r.requested, Feature::FrameReuse) && has(r.requested, Feature::Interleaved))
        return {Route::Unsupported, RouteReason::FrameReuseInterleavedConflict,
                "Frame Reuse ve Interleaved ayni katman zincirinde birlestirilemez."};
    if (has(r.requested, Feature::FrameReuse) && r.placement != Placement::Present)
        return {Route::Unsupported, RouteReason::FrameReuseNeedsPresent, "Frame Reuse yalniz Present konumunda calisir."};
    if (has(r.requested, Feature::FrameReuse) && !r.real_motion_vectors)
        return {Route::Unsupported, RouteReason::MotionVectorsRequired, "Frame Reuse oyunun gercek hareket vektorlerini bekliyor."};
    if (has(r.requested, Feature::D3D12Passthrough) && r.api != GraphicsApi::D3D12)
        return {Route::Unsupported, RouteReason::D3D12Required, "D3D12 passthrough bu grafik API'sinde kullanilamaz."};
    return {Route::Native, RouteReason::Ready, "Mochi 0.1.0 oyun kaynakli katmanlar"};
}
} // namespace mochi::native
