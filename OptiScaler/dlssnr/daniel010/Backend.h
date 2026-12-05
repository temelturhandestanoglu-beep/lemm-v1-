#pragma once
// Lemmylevni 2.0 (GPL-3.0): NR without upscaling on NeuralHub v0.10.0-pre.1 (NrBackend=daniel010).
//
// One per PresentExperimental::Context, recorded on its DIRECT list. The Context waits for its previous frame before
// it records the next one, so one set of images is enough and every image of the previous frame is free at Record.
// Per frame: the frame is converted to RGBA16F without changing its values, bound to the carrier, and dispatched
// through the carrier's public ffxDispatch. The started host substitutes its NR result for the colour and the
// carrier copies that into the output. The carrier's observation must show that substitution, made from inside the
// verified host, and the copy; anything else leaves the frame without NR.
// Simplified from Lemmylevni 1.1.x (dlssnr/backend/DanielNrBackend.cpp): no slot pool, no Daniel FG queue sharing,
// no Fast filter.
#include "../amd/AmdPreSr.h"
#include <d3d12.h>
#include <wrl/client.h>
#include <memory>
#include <string>

namespace Daniel010
{
class Backend
{
    struct Impl;
    std::unique_ptr<Impl> impl;

  public:
    Backend(ID3D12Device* device, ID3D12CommandQueue* queue);
    ~Backend();
    Backend(const Backend&) = delete;
    Backend& operator=(const Backend&) = delete;

    // The NR result of f.colour: RGBA16F, f.width x f.height, NON_PIXEL_SHADER_RESOURCE. null: this frame has no NR
    // (host still starting, failed, or the substitution was not seen). f.colour, f.motion and f.depth must be in
    // NON_PIXEL_SHADER_RESOURCE and stay there.
    ID3D12Resource* Record(ID3D12GraphicsCommandList* list, const AmdPreSr::Frame& f);
    void InvalidateHistory();
    bool Failed() const;
    std::string Status() const;
};
} // namespace Daniel010
