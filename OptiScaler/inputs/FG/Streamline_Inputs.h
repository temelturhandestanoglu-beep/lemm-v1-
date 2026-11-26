#pragma once
#include "SysUtils.h"
#include <sl.h>
#include <array>
#include <atomic>
#include <optional>
#include <framegen/lifecycle/FrameBundle.h>

class IFGFeature;
class XeFG_Dx12;

// DLSSG inputs for both the DX12 and Vulkan FG outputs
class Sl_Inputs
{
  private:
    struct ModernState;
    struct GlobalTagLease;
    bool reportLegacyResource(const sl::ResourceTag& tag, void* list);
    std::shared_ptr<ModernState> _modern;
    std::atomic<sl::RenderAPI> _modernApi{sl::RenderAPI::eCount};
    sl::EngineType engineType = sl::EngineType::eCount;

    std::mutex _frameBoundaryMutex;
    struct FrameWrite;
    struct FrameOwner
    {
        uint64_t generation = 0;
        const void* chain = nullptr;
        bool operator==(const FrameOwner&) const = default;
    };
    FrameOwner _frameOwner;
    static FrameOwner OwnerOf(IFGFeature* fg);
    void SelectOwner(FrameOwner owner);
    std::optional<uint32_t> _firstFrameId;
    std::optional<uint32_t> _retiredFirst, _retiredLast;
    bool _replacement = false;
    bool _wrappedIds = false;
    bool _inferredFrame = false;
    uint64_t _lastObservedCount = 0;
    unsigned _repeatedCount = 0;
    bool _repeatPause = false;
    bool _writingFrame = false;
    struct Marker { FrameOwner owner; uint64_t frameId; };
    std::optional<Marker> _pendingPresent;
    void ApplyPresent(uint64_t frameId);
    bool _isFrameFinished = true;

    uint32_t _currentFrameId = 0;
    int _currentIndex = -1;
    std::optional<uint32_t> _lastPresentFrameId;
    std::array<std::optional<uint32_t>, BUFFER_COUNT> _frameIdIndex {};

    uint64_t mvsWidth = 0;
    uint32_t mvsHeight = 0;

    void CheckForFrame(IFGFeature* fg, std::optional<uint32_t> frameId);
    int IndexForFrameId(uint32_t frameId) const;

  public:
    using GlobalTagBatch = std::shared_ptr<GlobalTagLease>;
    GlobalTagBatch beginGlobalTags(uint32_t viewport, bool scoped = true, bool captureCandidate = true);
    Sl_Inputs();
    void reportRenderApi(sl::RenderAPI api) { _modernApi.store(api,std::memory_order_release); }
    bool modernRoute() const;
    enum class InputStatus { Legacy, Waiting, Received, Prepared };
    // Diagnostic only: never changes FG routing, admission or displayed-frame counters.
    InputStatus modernInputStatus() const;
    void selectModernViewport(uint32_t viewport, bool enabled);
    bool modernConstants(const sl::Constants& constants, uint32_t token, uint32_t viewport);
    bool modernResource(const sl::ResourceTag& tag, void* list, std::optional<uint32_t> token, uint32_t viewport, const GlobalTagBatch& batch = {});
    void modernClear(std::optional<uint32_t> token, uint32_t viewport, const GlobalTagBatch& batch = {});
    void modernMarkPresent(uint32_t token);
    bool modernPresent(XeFG_Dx12* fg); // caller owns the existing FG Present transaction
    // Optional visualization only, inside the actual owned native Present.
    bool modernDebugPresent(XeFG_Dx12* fg, IDXGISwapChain* chain, bool preparationAttempted);
    void modernEndPresent(XeFG_Dx12* fg, bool nativeSucceeded);
    bool modernBeforeResize(IUnknown* chain); // exact chain, after owned queue idle, before native Resize
    void modernRetireContext(XeFG_Dx12* fg, uint64_t sdkGeneration); // acknowledged vendor Destroy only
    std::optional<FrameLifecycle::FrameBundle> modernFrameBundle() const;
    // Metadata only; caller proved an owning real native Present without prepared input.
    void modernSkipPresent(XeFG_Dx12* fg);
    bool setConstants(const sl::Constants& constants, uint32_t frameId, uint32_t viewport);
    bool evaluateState();
    // cmdBuffer is ID3D12GraphicsCommandList* or VkCommandBuffer
    bool reportResource(const sl::ResourceTag& tag, void* cmdBuffer, std::optional<uint32_t> frameId);
    void reportEngineType(sl::EngineType type) { engineType = type; };
    bool dispatchFG();
    void markPresent(uint64_t frameId);

    // TODO: some shutdown and cleanup methods
};
