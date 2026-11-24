#pragma once
// Lemmylevni 1.4.7: FSR 4.1.2 at the game's own resolution (render size = output size, "Native AA") on the final image
// of a legacy (D3D9 / DXGI / OpenGL through the 32-bit bridge, or 64-bit D3D11) game. The game's resolution is never
// lowered here. Inputs are what this path really has: the captured final image (HUD inside it), the captured real scene
// depth, F5's image-estimated motion (full resolution, pixels, current -> previous) and no jitter. It is named for
// exactly that; it is not engine-integrated FSR 4 quality. Off by default; with it off nothing here records or loads.
// The FSR SDK 2.4 headers stay inside LegacyFsrStage.cpp: this header is included next to the older SDK's.
#include <d3d12.h>
#include <atomic>
#include <cstdint>
#include <memory>
#include <string>

namespace AmdPresentExperimental::LegacyFsr
{

enum class Phase : unsigned
{
    Off,           // option off
    NotLegacy,     // not a D3D11-with-D3D12 interop frame (native D3D12 / Vulkan games keep their own path)
    Layers,        // HUD layers feed NR a separate texture; FSR is not applied there
    NoRealDepth,   // only captured scene depth is accepted, never the estimated one
    NoMotion,      // F5 motion is warming up or failed
    Format,        // backbuffer format outside RGBA8 / BGRA8 / 10-bit SDR
    RuntimeMissing,// no FSR 4.1.2 provider in the loaded amd_fidelityfx_upscaler_dx12.dll
    ContextFailed, // the provider was found but context creation failed
    Rejected,      // this frame's metadata or resources were refused (reason in Detail)
    Active,        // recorded and submitted this frame
    Failed         // SDK dispatch failed; latched off until the option is switched off and on
};

inline std::atomic<unsigned> PublishedPhase { 0 };
inline std::atomic<std::uint64_t> PublishedAt { 0 };
inline std::atomic<float> PublishedGpuMs { 0.f };
inline std::atomic<unsigned> PublishedRenderWidth { 0 }, PublishedRenderHeight { 0 }; // of the last Active frame
inline std::atomic<unsigned> PublishedDisplayWidth { 0 }, PublishedDisplayHeight { 0 };
// Upscaling layout, set by the swapchain owner around its Render call on the presenting thread: `canvas` has the
// output's size and format and holds the game's lower-resolution image in its top-left renderWidth x renderHeight
// (COPY_SOURCE state); the backbuffer itself already holds that image stretched plainly ("uzamsal ölçekleme").
struct UpscaleSource
{
    ID3D12Resource* canvas = nullptr;
    UINT renderWidth = 0, renderHeight = 0;
    // NR before the upscale: `canvas` is then a texture of the render size holding the game's frame (PRESENT/COMMON
    // state, render-target capable). NR works on it as on a backbuffer and FSR upscales the result afterwards.
    bool nrFirst = false;
};
inline thread_local UpscaleSource PendingSource {};
inline std::atomic<bool> PublishedLayout { false }; // the last frame came in the upscaling layout
inline bool PendingShown() { return PublishedLayout.load(); }
// Kalite / Dengeli / Performans by the ratio, as FSR names them; nullptr for the same size.
inline const char* ModeText(unsigned render, unsigned display)
{
    if (!render || render >= display) return "Yerel";
    const double ratio = double(display) / render;
    return ratio < 1.25 ? "Yerel'e yakın" : ratio < 1.6 ? "Kalite" : ratio < 1.85 ? "Dengeli" : ratio < 2.5 ? "Performans" : "Ultra Performans";
}
inline std::atomic<unsigned> PublishedRecord { 0 }; // RecordStatus141 of the last refused frame

inline const char* PhaseText(Phase p)
{
    switch (p)
    {
    case Phase::Off: return "FSR 4.1.2 yerel çözünürlük kapalı.";
    case Phase::NotLegacy: return "Bu oyun yolu için kapalı: yalnızca 32-bit köprü ve D3D11 oyunlarında çalışır.";
    case Phase::Layers: return "HUD katmanları açıkken uygulanmıyor.";
    case Phase::NoRealDepth: return "Gerçek sahne derinliği yok; tahmini derinlikle çalıştırılmıyor.";
    case Phase::NoMotion: return "Görüntüden hareket tahmini hazır değil (F5 ısınıyor veya kapalı).";
    case Phase::Format: return "Arka tampon biçimi desteklenmiyor (RGBA8, BGRA8 veya 10-bit SDR gerekir).";
    case Phase::RuntimeMissing: return "amd_fidelityfx_upscaler_dx12.dll içinde FSR 4.1.2 yok (OptiScaler klasöründeki DLL eski olabilir).";
    case Phase::ContextFailed: return "FSR 4.1.2 bağlamı oluşturulamadı; görüntü değiştirilmedi.";
    case Phase::Rejected: return "Bu karede FSR girdileri reddedildi; görüntü değiştirilmedi.";
    case Phase::Active: return "Çalışıyor: FSR 4.1.2 modeli, yerel çözünürlük, tahmini hareket, jitter yok.";
    case Phase::Failed: return "FSR komut kaydı başarısız oldu; seçeneği kapatıp açana kadar devre dışı.";
    }
    return "Bilinmeyen durum.";
}

struct Inputs
{
    ID3D12GraphicsCommandList* cmd = nullptr;
    ID3D12Device* device = nullptr;
    ID3D12CommandQueue* queue = nullptr;
    ID3D12Fence* fence = nullptr; // the owner's frame fence; its id marks the in-list producer evidence below
    ID3D12Resource* colour = nullptr;
    D3D12_RESOURCE_STATES colourState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE; // restored on return
    ID3D12Resource* depth = nullptr;  // R32_FLOAT, NON_PIXEL_SHADER_RESOURCE
    ID3D12Resource* motion = nullptr; // R16G16_FLOAT, NON_PIXEL_SHADER_RESOURCE
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    UINT width = 0, height = 0;
    // 0 or the output size: FSR at the game's own resolution. Smaller: colour, depth and motion hold the frame in
    // their top-left renderWidth x renderHeight and FSR upscales it; motion and depth are then resampled to the
    // full size (motion scaled) so later stages see full-size guides.
    UINT renderWidth = 0, renderHeight = 0;
    // Separate layout (NR before the upscale): colour, depth and motion are textures of the render size (colour
    // readable as NON_PIXEL and PIXEL shader resource), FSR's image is drawn into `target` (output size, in
    // targetState) and the full-size guides stay in the stage (FullMotion / FullDepth, COMMON).
    ID3D12Resource* target = nullptr;
    // Only separate-target NR-first XeFG may retain its existing native guide pair.
    bool keepNativeGuides = false;
    D3D12_RESOURCE_STATES targetState = D3D12_RESOURCE_STATE_COMMON;
    bool legacyOrigin = false, layers = false, realDepth = false, flowValid = false, depthReversed = false;
    bool cut = false;
    bool requested = false; // the option, read by the owner
    double nowMs = 0;       // the owner's clock
    std::uint64_t stream = 0, generation = 0;
};

class Stage
{
  public:
    Stage();
    ~Stage();
    Stage(const Stage&) = delete;
    Stage& operator=(const Stage&) = delete;
    // True when `colour` now holds FSR's output (same format and state as before). Records nothing and loads nothing
    // while the option is off. After Failed() the owner must discard the command list instead of submitting it.
    bool Record(const Inputs& in);
    // Bypassed frames can observe an off option without taking ownership of an in-flight list.
    // The next admitted Record retires the previous SDK context. Called under the presenter mutex.
    void ObserveDisabled();
    // After the owner's ExecuteCommandLists (submitted) or after it dropped the list (not submitted). "presented"
    // is taken as the submission to the queue the swapchain presents from; the Present result is not observed here.
    void Finish(bool submitted);
    bool Pending() const;
    // Upscaling layout, frame not taken by FSR: motion and depth (NON_PIXEL_SHADER_RESOURCE, unchanged on return)
    // are resampled from the top-left render region to the full size. False: they were left as they are.
    bool RescaleGuides(const Inputs& in);
    bool Stretch(const Inputs& in);
    ID3D12Resource* FullMotion() const;
    ID3D12Resource* FullDepth() const;
    bool DiscardList() const; // the current unfinished recording may contain partial SDK commands
    // One line when the phase changed or something worth a log happened; empty otherwise. The owner logs it.
    std::string TakeLog();

  private:
    struct Impl;
    std::unique_ptr<Impl> impl;
};
} // namespace AmdPresentExperimental::LegacyFsr
