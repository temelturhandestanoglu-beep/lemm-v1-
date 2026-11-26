#include "pch.h"
#include "StreamlineProjection.h"
#include "StreamlineXeFGFrame.h"
#include "Streamline_Inputs.h"
#include <framegen/dlssg/DLSSG_Common.h>
#include <dlssnr/backend/LegacyFrameSource.h>
#include <Config.h>
#include <resource_tracking/ResTrack_dx12.h>
#include <magic_enum.hpp>
#include <chrono>
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <diagnostics/FrameLifecycle103.h>
#include <legacy_motion/native/diagnostics/NativeDebugRenderer103.h>

bool native::motion_debug::BeforeNativeResize103(IUnknown* chain)
{
    const auto target=FrameLifecycle::Dx12::OwnerOf(chain);
    const auto current=FrameLifecycle::Dx12::OwnerOf(State::Instance().currentFGSwapchain);
    if(target && current && target->native==current->native)
        if(auto* fg=State::Instance().currentFG;fg && !fg->PrepareForResize103())return false;
    return Renderer103().BeforeResize(chain) && State::Instance().slFGInputs.modernBeforeResize(chain);
}

Sl_Inputs::FrameOwner Sl_Inputs::OwnerOf(IFGFeature* fg)
{
    return { fg ? fg->streamlineInputGeneration.Get() : 0, State::Instance().currentFGSwapchain };
}

void Sl_Inputs::SelectOwner(FrameOwner owner)
{
    if (_frameOwner == owner)
        return;
    if (_frameOwner.generation && _firstFrameId)
    {
        if (_currentFrameId < *_firstFrameId || _wrappedIds)
        {
            _retiredFirst = 0;
            _retiredLast = UINT32_MAX;
        }
        else
        {
            _retiredFirst = std::min(_retiredFirst.value_or(*_firstFrameId), *_firstFrameId);
            _retiredLast = std::max(_retiredLast.value_or(_currentFrameId), _currentFrameId);
        }
    }
    _replacement |= _frameOwner.generation != 0;
    _frameOwner = owner;
    _frameIdIndex.fill(std::nullopt);
    _firstFrameId.reset();
    _wrappedIds = false;
    _inferredFrame = false;
    _lastPresentFrameId.reset();
    _currentFrameId = 0;
    _currentIndex = -1;
    _isFrameFinished = true;
    mvsWidth = mvsHeight = 0;
    _lastObservedCount = _repeatedCount = 0;
    _repeatPause = false;
}

// Own the collector's frame binding through the provider call. Streamline can
// reenter from an SDK or logging callback, including on a different thread.
// Contending inputs decline the optional FG submission; the game call proceeds.
struct Sl_Inputs::FrameWrite
{
    Sl_Inputs& inputs;
    bool acquired;

    explicit FrameWrite(Sl_Inputs& owner) : inputs(owner)
    {
        std::lock_guard lock(inputs._frameBoundaryMutex);
        acquired = !inputs._writingFrame;
        if (acquired)
        {
            inputs._writingFrame = true;
            inputs.SelectOwner(OwnerOf(State::Instance().CurrentFG()));
        }
    }

    ~FrameWrite()
    {
        if (!acquired)
            return;
        std::lock_guard lock(inputs._frameBoundaryMutex);
        if (inputs._pendingPresent)
        {
            const auto current = OwnerOf(State::Instance().CurrentFG());
            inputs.SelectOwner(current);
            if (inputs._pendingPresent->owner == current)
                inputs.ApplyPresent(inputs._pendingPresent->frameId);
            inputs._pendingPresent.reset();
        }
        inputs._writingFrame = false;
    }

    FrameWrite(const FrameWrite&) = delete;
    FrameWrite& operator=(const FrameWrite&) = delete;
};

void Sl_Inputs::CheckForFrame(IFGFeature* fg, std::optional<uint32_t> frameId)
{
    if (frameId)
    {
        // Unsigned serial arithmetic admits UINT32_MAX -> 0, while late
        // declarations still resolve via the occupied slots below.
        const auto distance = *frameId - _currentFrameId;
        if (_currentIndex >= 0 && (distance == 0 || distance >= 0x80000000u))
        {
            if (distance == 0 && _inferredFrame)
            {
                _frameIdIndex[_currentIndex] = frameId;
                _inferredFrame = false;
            }
            return;
        }
    }
    else
    {
        const bool presentMarked = _isFrameFinished && _lastPresentFrameId == _currentFrameId;
        const bool dispatched = fg->IsActive() && !fg->IsPaused() && fg->IsDispatched() &&
                                fg->FrameCount() == _currentFrameId;
        if (_currentIndex < 0 || !(presentMarked || dispatched))
            return;
    }

    _isFrameFinished = false;
    fg->StartNewFrame();
    _currentIndex = fg->GetIndex();
    const uint32_t nextId = frameId.value_or(_currentFrameId + 1);
    _wrappedIds |= _firstFrameId && nextId < _currentFrameId;
    _currentFrameId = nextId;
    if (!_firstFrameId)
        _firstFrameId = _currentFrameId;
    _inferredFrame = !frameId;
    _frameIdIndex[_currentIndex] = frameId;
}

int Sl_Inputs::IndexForFrameId(uint32_t frameId) const
{
    for (int i = 0; i < BUFFER_COUNT; i++)
    {
        if (_frameIdIndex[i] == frameId)
            return i;
    }

    return -1;
}

bool Sl_Inputs::setConstants(const sl::Constants& values, uint32_t frameId, uint32_t viewport)
{
    auto& state = State::Instance();
    auto fgOutput = state.CurrentFG();

    if (fgOutput == nullptr)
        return false;

    FrameWrite write(*this);
    if (!write.acquired || fgOutput != state.CurrentFG())
        return false;
    CheckForFrame(fgOutput, frameId);
    if (frameId != _currentFrameId || IndexForFrameId(frameId) != fgOutput->GetIndex())
        return false;

    auto data = sl::Constants {};
    bool dataFound = false;

    if (values.structVersion == data.structVersion)
    {
        data = values;

        dataFound = true;
    }
    else if ((data.structVersion == sl::kStructVersion2 && values.structVersion == sl::kStructVersion1) ||
             values.structVersion == 0)
    // Spider-Man Remastered does this funny thing of sending an invalid struct version
    {
        auto* pNext = data.next;
        memcpy(&data, &values, sizeof(values) - sizeof(sl::Constants::minRelativeLinearDepthObjectSeparation));
        data.structVersion = sl::kStructVersion2;
        data.next = pNext;

        dataFound = true;
    }

    if (dataFound)
    {
        auto config = Config::Instance();

        // FG Evaluate part
        FG_Constants fgConstants {};

        // TODO
        fgConstants.displayWidth = 0;
        fgConstants.displayHeight = 0;

        fgConstants.flags.reset();

        // if ()
        //     fgConstants.flags |= FG_Flags::Hdr;

        if (data.depthInverted)
            fgConstants.flags |= FG_Flags::InvertedDepth;

        if (data.motionVectorsJittered)
            fgConstants.flags |= FG_Flags::JitteredMVs;

        if (data.motionVectorsDilated)
            fgConstants.flags |= FG_Flags::DisplayResolutionMVs;

        if (config->FGAsync.value_or_default())
            fgConstants.flags |= FG_Flags::Async;

        if (engineType != sl::EngineType::eUnreal && data.orthographicProjection == sl::eFalse)
            StreamlineProjection::Recover(data, data.depthInverted == sl::eTrue);
        const bool infiniteDepth = StreamlineProjection::InfiniteFar(data.cameraNear, data.cameraFar);
        if (infiniteDepth)
            fgConstants.flags |= FG_Flags::InfiniteDepth;

        if (config->FGXeFGDepthInverted.value_or_default() != (data.depthInverted == sl::Boolean::eTrue) ||
            config->FGXeFGJitteredMV.value_or_default() != (data.motionVectorsJittered == sl::Boolean::eTrue) ||
            config->FGXeFGHighResMV.value_or_default() != (data.motionVectorsDilated == sl::Boolean::eTrue))
        {
            {
                config->FGXeFGDepthInverted = (data.depthInverted == sl::Boolean::eTrue);
                config->FGXeFGJitteredMV = (data.motionVectorsJittered == sl::Boolean::eTrue);
                config->FGXeFGHighResMV = (data.motionVectorsDilated == sl::Boolean::eTrue);
            }
            LOG_DEBUG("XeFG DepthInverted: {}", config->FGXeFGDepthInverted.value_or_default());
            LOG_DEBUG("XeFG JitteredMV: {}", config->FGXeFGJitteredMV.value_or_default());
            LOG_DEBUG("XeFG HighResMV: {}", config->FGXeFGHighResMV.value_or_default());
            config->SaveXeFG();
        }

        if (_repeatPause)
        {
            OwnedTryLockGuard pause(fgOutput->Mutex, 555);
            if (!pause)
                return false;
            fgOutput->Deactivate();
            fgOutput->UpdateTarget();
            _repeatPause = false;
        }
        if (state.currentFG != nullptr)
            state.currentFG->EvaluateState(state.currentD3D12Device, fgConstants);
        else
            state.currentVkFG->EvaluateState(fgConstants);

        if (!config->IsFGEnabled())
        {
            LOG_TRACE("FG not enabled");
            return true;
        }
        else
        {
            if (!fgOutput->IsActive() && !fgOutput->IsPaused())
            {
                fgOutput->Activate();
            }
            else if (!fgOutput->IsActive() || fgOutput->IsPaused())
            {
                LOG_TRACE("FG not active or paused (A:{}, P:{})", fgOutput->IsActive(), fgOutput->IsPaused());
                return true;
            }
        }

        if (infiniteDepth)
            data.cameraFar = data.cameraNear + 1.f;

        fgOutput->SetCameraValues(data.cameraNear, data.cameraFar, data.cameraFOV, data.cameraAspectRatio, 0.0f);

        fgOutput->SetJitter(data.jitterOffset.x, data.jitterOffset.y);

        // Streamline is not 100% clear on if we should multiply by resolution or not.
        // But UE games and Dead Rising expect that multiplication to be done, even if the scale is 1.0.
        // bool multiplyByResolution = dataCopy.mvecScale.x != 1.f || dataCopy.mvecScale.y != 1.f;
        bool multiplyByResolution = true;
        if (multiplyByResolution)
            fgOutput->SetMVScale(data.mvecScale.x * mvsWidth, data.mvecScale.y * mvsHeight);
        else
            fgOutput->SetMVScale(data.mvecScale.x, data.mvecScale.y);

        fgOutput->SetCameraData(reinterpret_cast<float*>(&data.cameraPos), reinterpret_cast<float*>(&data.cameraUp),
                                reinterpret_cast<float*>(&data.cameraRight), reinterpret_cast<float*>(&data.cameraFwd));

        // The legacy collector maps the game's token to its internal monotonically increasing frame.
        if (viewport == 0)
        {
            if (auto* dlssg = dynamic_cast<DLSSG_Common*>(fgOutput))
                dlssg->SetTemporalCamera(fgOutput->FrameCount(), data);
        }

        fgOutput->SetReset(data.reset == sl::Boolean::eTrue);

        fgOutput->SetFrameTimeDelta(static_cast<float>(State::Instance().lastFGFrameTime));
    }
    else
    {
        LOG_ERROR("Wrong constant struct version");
    }

    return dataFound;
}

bool Sl_Inputs::evaluateState()
{
    auto fgOutput = State::Instance().CurrentFG();

    if (fgOutput == nullptr)
        return false;

    LOG_FUNC();

    FrameWrite write(*this);
    if (!write.acquired || fgOutput != State::Instance().CurrentFG())
        return false;
    if (_lastObservedCount == fgOutput->FrameCount())
    {
        _repeatedCount++;
    }
    else
    {
        _lastObservedCount = fgOutput->FrameCount();
        _repeatedCount = 0;
    }

    if (_repeatedCount > 10 && fgOutput->IsActive())
    {
        LOG_WARN("Many frame count repeats in a row, stopping FG");
        _repeatPause = true;
        _repeatedCount = 0;
        return false;
    }

    return true;
}

static std::optional<FG_ResourceType> GetResourceType(sl::BufferType type)
{
    if (type == sl::kBufferTypeDepth || type == sl::kBufferTypeHiResDepth || type == sl::kBufferTypeLinearDepth)
        return FG_ResourceType::Depth;

    if (type == sl::kBufferTypeMotionVectors)
        return FG_ResourceType::Velocity;

    if (type == sl::kBufferTypeHUDLessColor)
        return FG_ResourceType::HudlessColor;

    if (type == sl::kBufferTypeUIColorAndAlpha)
        return FG_ResourceType::UIColor;

    return std::nullopt;
}

bool Sl_Inputs::reportResource(const sl::ResourceTag& tag, void* cmdBuffer, std::optional<uint32_t> frameId)
{
    auto& state = State::Instance();

    auto fgOutput = state.CurrentFG();
    auto* dx12Owner = state.currentFG;
    auto* vkOwner = state.currentVkFG;
    auto config = Config::Instance();

    // It's possible for only some resources to be marked ready if FGEnabled is enabled during resource tagging
    if (fgOutput == nullptr || !config->IsFGEnabled())
        return false;

    static const bool ignoreValidUntilEvaluateForFG =
        State::Instance().gameQuirks[GameQuirk::IgnoreValidUntilEvaluateForFG];

    // eValidUntilEvaluate is usually used for upscaling, not FG
    // we could track multiple versions of the same resource for the same frame id
    // to be able to compare validity but that seems pointless
    if (tag.lifecycle == sl::eValidUntilEvaluate && ignoreValidUntilEvaluateForFG)
        return false;

    LOG_DEBUG("Reporting SL resource type: {} lifecycle: {} frameId: {}", tag.type,
              magic_enum::enum_name(tag.lifecycle), frameId.value_or(0));

    if (tag.resource == nullptr || tag.resource->native == nullptr)
    {
        LOG_TRACE("tag.resource->native is null");
        return false;
    }

    auto type = GetResourceType(tag.type);

    if (!type.has_value())
        return false;

    auto validity =
        (tag.lifecycle == sl::eValidUntilPresent) ? FG_ResourceValidity::UntilPresent : FG_ResourceValidity::ValidNow;

    if ((type == FG_ResourceType::Depth && config->FGDepthValidNow.value_or_default()) ||
        (type == FG_ResourceType::Velocity && config->FGVelocityValidNow.value_or_default()) ||
        (type == FG_ResourceType::HudlessColor && config->FGHudlessValidNow.value_or_default()))
    {
        validity = FG_ResourceValidity::ValidNow;
    }

    // Without a recording command list neither backend can make a present-time copy.
    if (cmdBuffer == nullptr && validity != FG_ResourceValidity::UntilPresent)
    {
        LOG_WARN("Temporary Streamline resource has no command list");
        return false;
    }

    uint64_t observedSerial;
    FrameOwner observedOwner;
    {
        FrameWrite write(*this);
        if (!write.acquired || fgOutput != state.CurrentFG())
            return false;
        observedOwner = _frameOwner;
        if (_replacement && frameId && IndexForFrameId(*frameId) < 0)
        {
            // Old wire IDs carry no owner. Current constants can authorize their reuse.
            const bool retired = _retiredFirst && uint32_t(*frameId - *_retiredFirst) <=
                                                  uint32_t(*_retiredLast - *_retiredFirst);
            if (retired || (!_firstFrameId && *frameId != 0))
                return false;
        }
        CheckForFrame(fgOutput, frameId);
        if (frameId && IndexForFrameId(*frameId) < 0)
            return false;
        observedSerial = fgOutput->FrameCount();
    }

    // Vulkan resources come with their size
    const bool isVulkan = dx12Owner == nullptr;
    auto d3dRes = (ID3D12Resource*) tag.resource->native;
    D3D12_RESOURCE_DESC desc {};

    if (!isVulkan)
        desc = d3dRes->GetDesc();

    uint64_t width = tag.extent ? tag.extent.width : (isVulkan ? tag.resource->width : desc.Width);
    uint32_t height = tag.extent ? tag.extent.height : (isVulkan ? tag.resource->height : desc.Height);
    const uint32_t left = tag.extent ? tag.extent.left : 0;
    const uint32_t top = tag.extent ? tag.extent.top : 0;
    if (tag.extent && !slxefg::ValidRect({ left, top, tag.extent.width, tag.extent.height },
                                         isVulkan ? tag.resource->width : desc.Width,
                                         isVulkan ? tag.resource->height : desc.Height))
        return false;

    // GetDesc is external and may reenter the game. A late explicit tag may
    // still be valid after other frames advance. An unscoped tag has only the
    // original current serial as evidence. Keep this final binding through
    // SetResource, without holding the boundary mutex across any SDK call.
    FrameWrite write(*this);
    if (!write.acquired || _frameOwner != observedOwner || state.CurrentFG() != fgOutput ||
        (isVulkan ? vkOwner != state.currentVkFG : dx12Owner != state.currentFG) ||
        (!frameId && fgOutput->FrameCount() != observedSerial))
        return false;
    state.dlssgLastFrame = state.fgLastFrame;

    int frameIndex = -1;
    bool nativeFrameMatched = false;

    if (frameId)
    {
        frameIndex = IndexForFrameId(*frameId);
        nativeFrameMatched = frameIndex >= 0 && frameIndex == fgOutput->GetIndex();

        if (frameIndex < 0)
        {
            LOG_TRACE("Ignoring expired Streamline frame {}", *frameId);
            return false;
        }
    }
    else
    {
        frameIndex = fgOutput->GetIndexWillBeDispatched();

        if (fgOutput->HasResource(type.value(), frameIndex))
            frameIndex = fgOutput->GetIndex();
    }

    if (type == FG_ResourceType::Velocity)
    {
        // Track locally for dispatch logic
        if (!frameId || nativeFrameMatched)
        {
            mvsWidth = width;
            mvsHeight = height;
        }
    }
    else if (type == FG_ResourceType::HudlessColor)
    {
        fgOutput->SetInterpolationRect(width, height, frameIndex);
    }
    else if (type == FG_ResourceType::UIColor)
    {
        // Fallback size logic
        UINT64 rectWidth = 0;
        UINT rectHeight = 0;
        fgOutput->GetInterpolationRect(rectWidth, rectHeight, frameIndex);

        if (rectWidth == 0)
            fgOutput->SetInterpolationRect(width, height, frameIndex);
    }

    if (isVulkan)
    {
        VkFGResource res {};
        res.type = type.value();
        if (res.type == FG_ResourceType::Depth)
            res.streamlineDepthType = tag.type;
        res.image = (VkImage) tag.resource->native;
        res.view = (VkImageView) tag.resource->view;
        res.format = (VkFormat) tag.resource->nativeFormat;
        res.layout = (VkImageLayout) tag.resource->state;
        res.imageWidth = tag.resource->width;
        res.imageHeight = tag.resource->height;
        res.width = (uint32_t) width;
        res.height = height;
        res.left = left;
        res.top = top;
        res.cmdBuffer = (VkCommandBuffer) cmdBuffer;
        res.validity = validity;
        res.frameIndex = frameIndex;

        return vkOwner->SetResource(&res);
    }
    else
    {
        Dx12Resource res {};
        res.nativeGameHudless=type==FG_ResourceType::HudlessColor && nativeFrameMatched &&
            tag.lifecycle==sl::eValidUntilPresent && validity==FG_ResourceValidity::UntilPresent;
        if(res.nativeGameHudless){
            const auto source=DlssNr::LegacyFrame::SwapchainSource(state.currentFGSwapchain);
            // GetPrivateData may have reentered and changed the provider after slot selection.
            if (state.CurrentFG() != fgOutput || OwnerOf(fgOutput) != observedOwner)
                return false;
            res.nativeHudlessFrame=*frameId;res.nativeHudlessSource=source.identity;res.nativeHudlessGeneration=source.generation;
            res.nativeGameHudless=source.identity && source.generation;
        }
        res.type = type.value();
        if (res.type == FG_ResourceType::Depth)
            res.streamlineDepthType = tag.type;
        res.resource = d3dRes;
        res.cmdList = (ID3D12GraphicsCommandList*) cmdBuffer; // Critical for eOnlyValidNow
        res.width = width;
        res.height = height;
        res.left = left;
        res.top = top;
        res.state = (D3D12_RESOURCE_STATES) tag.resource->state;
        res.validity = validity;
        res.frameIndex = frameIndex;

        return dx12Owner->SetResource(&res);
    }
}

bool Sl_Inputs::dispatchFG()
{
    LOG_FUNC();
    return true;
}

void Sl_Inputs::markPresent(uint64_t frameId)
{
    std::scoped_lock lock(_frameBoundaryMutex);
    const auto owner = OwnerOf(State::Instance().CurrentFG());
    if (_writingFrame)
    {
        _pendingPresent = Marker {owner, frameId};
        return;
    }
    SelectOwner(owner);
    ApplyPresent(frameId);
}

void Sl_Inputs::ApplyPresent(uint64_t frameId)
{
    if (_replacement && IndexForFrameId(static_cast<uint32_t>(frameId)) < 0)
        return;
    _isFrameFinished = true;
    _lastPresentFrameId = static_cast<uint32_t>(frameId);

    if (auto fg = State::Instance().CurrentFG(); fg != nullptr)
    {
        // The marker may replace the provider's local serial. Slots recorded
        // on the old timeline cannot be converted into SDK tokens on this one.
        if (fg->FrameCount() != frameId)
        {
            _frameIdIndex.fill(std::nullopt);
            _inferredFrame = false;
        }
        fg->SetFrameCount(frameId);
    }
}

// Exact SL2/native-D3D12 input. Legacy paths above retain their separate behavior.
#include <framegen/xefg/XeFG_Dx12.h>

struct Sl_Inputs::ModernState
{
    std::mutex mutex;
    slxefg::SlFrameTable<BUFFER_COUNT> table;
    struct Payload {
        std::optional<xefg::FrameKey> bound;
        std::optional<sl::Constants> constants;
        std::array<Microsoft::WRL::ComPtr<ID3D12Resource>,slxefg::ResourceCount> owners;
        std::array<std::shared_ptr<native::motion_debug::Capture103>,2> debugCopies;
        uintptr_t colorChain=0;
    };
    std::array<Payload,BUFFER_COUNT> payload;
    // Resize can reach the native maintenance boundary before taking the FG
    // render mutex. Only Color owners and whole-payload replacement use this
    // lock; COM references always leave it in local retirement variables.
    std::mutex colorMutex;
    struct ColorRetirement
    {
        struct Owner { Microsoft::WRL::ComPtr<ID3D12Resource> resource; };
        struct Use {
            std::shared_ptr<Owner> owner;
            uintptr_t chain=0,provider=0;
            uint64_t sdkGeneration=0,serial=0;
            FrameLifecycle::Dx12::FencePoint producer,consumer;
        };
        static constexpr size_t Capacity=64;
        std::array<Use,Capacity> uses;
        std::mutex mutex;
        uint64_t serial=0;

        // Snapshot shared ownership first. Fence queries and final COM Release
        // run outside the metadata lock. A changed or newly admitted slot is
        // never mistaken for the completed snapshot occupying its old index.
        bool Collect(uintptr_t chain=0,bool requireAll=false)
        {
            std::array<Use,Capacity> snapshot,retired;
            {
                std::lock_guard lock(mutex);
                snapshot=uses;
            }
            std::array<bool,Capacity> ready{};
            for(size_t i=0;i<Capacity;++i)
                // A removed device permits dead-object cleanup during normal
                // admission, but is never a successful native Resize proof.
                ready[i]=snapshot[i].owner && (requireAll?
                    snapshot[i].producer.Complete() && snapshot[i].consumer.Complete():
                    snapshot[i].producer.CanRelease() && snapshot[i].consumer.CanRelease());
            std::lock_guard lock(mutex);
            if(requireAll)
                for(size_t i=0;i<Capacity;++i)
                    if(uses[i].owner && uses[i].chain==chain &&
                       (!ready[i] || uses[i].serial!=snapshot[i].serial))return false;
            for(size_t i=0;i<Capacity;++i)
                if(ready[i] && uses[i].serial==snapshot[i].serial && (!chain || uses[i].chain==chain))
                    retired[i]=std::move(uses[i]);
            return true;
        }
        bool Keep(uintptr_t chain,uintptr_t provider,uint64_t sdkGeneration,
                  Microsoft::WRL::ComPtr<ID3D12Resource> resource,
                  const FrameLifecycle::Dx12::FencePoint& producer)
        {
            if(!chain || !provider || !sdkGeneration || !resource || !producer)return false;
            Collect();
            auto retained=std::make_shared<Owner>();retained->resource=std::move(resource);
            std::lock_guard lock(mutex);
            if(serial==UINT64_MAX)return false;
            for(auto& use:uses)if(!use.owner){
                use={std::move(retained),chain,provider,sdkGeneration,++serial,producer,{}};
                return true;
            }
            return false;
        }
        void Seal(uintptr_t provider,uint64_t sdkGeneration,const FrameLifecycle::Dx12::FencePoint& consumer)
        {
            if(!consumer)return;
            std::lock_guard lock(mutex);
            for(auto& use:uses)
                if(use.owner && !use.consumer && use.provider==provider && use.sdkGeneration==sdkGeneration &&
                   use.producer.Queue()==consumer.Queue())use.consumer=consumer;
        }
    };
    static ColorRetirement& Colors(){static auto* uses=new ColorRetirement;return *uses;}
    struct PendingUse {
        std::unique_ptr<FrameLifecycle::Dx12::ResourceLease> lease;
        ID3D12CommandQueue* queue=nullptr; // retained by the lease's producer point
        uint64_t session=0, generation=0;
        uintptr_t provider=0;
        uint64_t sdkGeneration=0;
    };
    std::vector<PendingUse> pendingUses;
    // The collector survives provider replacement. Different providers' FG
    // mutexes cannot serialize their shared retirement inventory.
    std::mutex pendingMutex;
    std::optional<FrameLifecycle::FrameBundle> lastBundle;
    std::optional<slxefg::SlFrameRecord> debugRecord;
    std::vector<std::pair<uint32_t,bool>> options;
    uintptr_t owner=0;
    uint64_t epoch=0, nativeIdentity=0, nativeGeneration=0, sourceEpoch=0, sdkGeneration=0;
    uint64_t bundleSession=0,bundleGeneration=0;
    slxefg::InputRoute route;
    // Protected by mutex; observations do not own GPU resources or alter frame admission.
    uintptr_t statusProvider=0;
    uint64_t statusGeneration=0;
    std::optional<slxefg::SlFrameKey> inputKey, preparedInput;
    std::chrono::steady_clock::time_point inputTime{};
    void ClearInputStatus(){inputKey.reset();preparedInput.reset();inputTime={};}
    bool legacyObserved=false;
    unsigned legacyInFlight=0;
    void ObserveExact(){std::lock_guard lock(mutex);route.ObserveExact();}
    bool BeginLegacy(bool requireObserved){
        std::lock_guard lock(mutex);
        if(!route.LegacyPresent() || (requireObserved && !legacyObserved))return false;
        ++legacyInFlight;return true;
    }
    template<class Work> bool RunLegacy(Work&& work){
        struct Finish{ModernState& state;~Finish(){std::lock_guard lock(state.mutex);--state.legacyInFlight;}} finish{*this};
        const bool result=work();
        if(result){std::lock_guard lock(mutex);legacyObserved=true;}
        return result;
    }
    std::atomic<const char*> diagnostic{nullptr};
    void Diagnose(const char* reason){if(diagnostic.exchange(reason)!=reason)LOG_INFO("SL2 XeFG input: {}",reason);}
    std::array<uint64_t,static_cast<size_t>(slxefg::Rejection::Count)> rejections{};
    std::chrono::steady_clock::time_point rejectionTime{};
    void DiagnoseRejected(const slxefg::FrameInspection& sample)
    {
        decltype(rejections) counts{};
        {
            std::lock_guard lock(mutex);
            const auto index=static_cast<size_t>(sample.reason);
            if(index>=rejections.size())return;
            ++rejections[index];
            const auto now=std::chrono::steady_clock::now();
            if(rejectionTime.time_since_epoch().count() && now-rejectionTime<std::chrono::seconds(2))return;
            rejectionTime=now;counts=rejections;
        }
        LOG_INFO("SL2 XeFG gerçek kare: neden={} epoch={} token={} PCL={} viewport={} serial={} constantsMask={} "
                 "retler[noRecord,viewport,unmarked,zero,missing,consumed,order,conflict,constants,output,depth,motion,extent,scale]="
                 "{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
                 slxefg::RejectionName(sample.reason),sample.key.sourceEpoch,sample.key.frameToken.value_or(0),
                 sample.presentToken.value_or(0),sample.key.viewport,sample.localSerial,sample.constantsInvalidMask,
                 counts[1],counts[2],counts[3],counts[4],counts[5],counts[6],counts[7],counts[8],
                 counts[9],counts[10],counts[11],counts[12],counts[13],counts[14]);
    }

    bool Sync(XeFG_Dx12* fg,bool exactCall=false)
    {
        const auto source=fg->QualifyPresentSource(State::Instance().currentFGSwapchain);
        const auto native=DlssNr::LegacyFrame::SwapchainSource(State::Instance().currentFGSwapchain);
        const auto sdk=fg->SdkContextGeneration();
        const auto diagnosticGeneration=fg->StreamlineStatusGeneration();
        const auto scope=FrameLifecycle::Owners().Snapshot(
            reinterpret_cast<uintptr_t>(State::Instance().currentFGSwapchain));
        if(!source || !native.identity || !native.generation || !sdk || !scope || scope->maintenance)return false;
        bool changed=false;
        {
            std::lock_guard lock(mutex);
            if(legacyInFlight)return false; // A legacy SDK call must finish before its ID watermark can authorize promotion.
            const bool preservePending=exactCall || (!sdkGeneration && route.HasExact());
            const bool newContext=sdkGeneration!=sdk;
            changed=newContext || owner!=source.owner || epoch!=source.epoch || nativeIdentity!=native.identity || nativeGeneration!=native.generation ||
                bundleSession!=scope->session || bundleGeneration!=scope->generation;
            const auto provider=reinterpret_cast<uintptr_t>(fg);
            if(changed || statusProvider!=provider || statusGeneration!=diagnosticGeneration)
                ClearInputStatus();
            statusProvider=provider;statusGeneration=diagnosticGeneration;
            if(changed){owner=source.owner;epoch=source.epoch;nativeIdentity=native.identity;nativeGeneration=native.generation;
                legacyObserved=false;
                if(newContext){sdkGeneration=sdk;table.Reset(++sourceEpoch);route={};if(preservePending)route.ObserveExact();
                    for(auto [v,on]:options)table.SelectViewport(v,on);}
                else table.ResetSource(++sourceEpoch);
                lastBundle.reset();debugRecord.reset();
            }
            table.SetScope(scope->session,scope->generation);
            bundleSession=scope->session;bundleGeneration=scope->generation;
        }
        if(changed){
            decltype(payload) retired;
            std::lock_guard lock(colorMutex);
            retired=std::move(payload);payload={};
        } // COM releases occur outside both metadata locks, under existing FG ownership.
        return true;
    }
    void Reject(std::optional<uint32_t> token)
    {
        std::lock_guard lock(mutex);
        if(auto* r=token?table.Find(*token):table.Current())r->poisoned=true;
    }
    std::optional<slxefg::SlFrameRecord> Open(XeFG_Dx12* fg,uint32_t viewport,std::optional<uint32_t> token)
    {
        if(!Sync(fg,token.has_value()))return {};
        {
            std::lock_guard lock(mutex);
            if(!token)return table.Global(viewport);
            if(!route.Exact(*token,fg->UsedSdkIdWatermark()))return {};
            if(!table.CanOpen(viewport,*token))return {};
            if(auto* r=table.Find(*token))return *r;
        }
        const auto used=fg->UsedSdkIdWatermark();
        if(!used || (*token && *token<=*used) || fg->FrameCount()==UINT64_MAX)return {};
        const auto serial=fg->StartNewFrame(true); // Exact source IDs have no legacy dispatch-cursor contract.
        const auto bound=*token ? fg->BindSourceFrame(serial,*token) : std::nullopt;
        const auto index=serial%BUFFER_COUNT;
        fg->SetInterpolationRect(0,0,index);fg->SetInterpolationPos(0,0,index);
        Payload retired;
        {
            std::lock_guard lock(colorMutex);
            retired=std::move(payload[index]);payload[index]={};payload[index].bound=bound;
        }
        std::lock_guard lock(mutex);
        return table.Open(viewport,*token,serial);
    }
};

// One public slSetTag invocation keeps this route and candidate for every item.
// This is a metadata lease, not a mutex held across probes, SDK work or original SL forwarding.
struct Sl_Inputs::GlobalTagLease
{
    std::shared_ptr<ModernState> state;
    uint32_t viewport = 0;
    bool legacy = false;
    std::optional<slxefg::SlFrameKey> candidate;

    ~GlobalTagLease()
    {
        if (legacy)
        {
            std::lock_guard lock(state->mutex);
            --state->legacyInFlight;
        }
    }
};

Sl_Inputs::GlobalTagBatch Sl_Inputs::beginGlobalTags(uint32_t viewport, bool scoped, bool captureCandidate)
{
    if (!scoped)
        return {};
    auto batch = std::make_shared<GlobalTagLease>();
    batch->state = _modern;
    batch->viewport = viewport;
    std::lock_guard lock(_modern->mutex);
    batch->legacy = _modern->route.LegacyPresent();
    if (batch->legacy)
        ++_modern->legacyInFlight;
    else if (captureCandidate)
    {
        if (const auto record = _modern->table.Global(viewport))
            batch->candidate = record->key;
    }
    return batch;
}

bool Sl_Inputs::reportLegacyResource(const sl::ResourceTag& tag, void* list)
{
    if (!tag.resource || !tag.resource->native)
        return false;
    // Preserve legal legacy input, not the old missing-list lifetime promotion.
    if (!list && tag.lifecycle != sl::eValidUntilPresent)
    {
        _modern->Diagnose("yalnız gerçek kare: geçici legacy kaynağının komut listesi yok");
        return false;
    }
    _modern->Diagnose("legacy compatibility: global-only input");
    const bool accepted = reportResource(tag, list, std::nullopt);
    if (accepted)
    {
        std::lock_guard lock(_modern->mutex);
        _modern->legacyObserved = true;
    }
    return accepted;
}

Sl_Inputs::Sl_Inputs() : _modern(std::make_shared<ModernState>()) {}

bool Sl_Inputs::modernRoute() const
{
    const auto& state=State::Instance();
    return _modernApi.load(std::memory_order_acquire)==sl::RenderAPI::eD3D12 && state.streamlineVersion.major>=2 && state.activeFgInput==FGInput::DLSSG &&
        state.activeFgOutput==FGOutput::XeFG && state.swapchainInteropApi==SwapchainInteropApi::None;
}

Sl_Inputs::InputStatus Sl_Inputs::modernInputStatus() const
{
    if (!modernRoute()) return InputStatus::Legacy;
    const auto& state=State::Instance();
    const auto* fg=dynamic_cast<XeFG_Dx12*>(state.currentFG);
    if (!fg || !state.currentFGSwapchain) return InputStatus::Waiting;
    // No provider render mutex or SDK calls from the UI. Keep the existing UI
    // lifetime contract for currentFG; do not pretend this retains that object.
    const auto generation=fg->StreamlineStatusGeneration();
    const auto native=DlssNr::LegacyFrame::SwapchainSource(state.currentFGSwapchain);
    const auto now=std::chrono::steady_clock::now();
    std::unique_lock lock(_modern->mutex,std::try_to_lock);
    if (!lock.owns_lock()) return InputStatus::Waiting;
    if (!_modern->route.HasExact() && _modern->legacyObserved) return InputStatus::Legacy;
    if (!_modern->inputKey || _modern->statusProvider!=reinterpret_cast<uintptr_t>(fg) ||
        _modern->statusGeneration!=generation || !native.identity || !native.generation ||
        _modern->nativeIdentity!=native.identity || _modern->nativeGeneration!=native.generation ||
        now<_modern->inputTime || now-_modern->inputTime>std::chrono::seconds(1))
        return InputStatus::Waiting;
    const auto key=*_modern->inputKey;
    if (_modern->preparedInput==key && _modern->table.SnapshotCurrent(key))
        return InputStatus::Prepared;
    const auto* record=_modern->table.Find(key);
    if (record && !record->poisoned && record->constants.valid && _modern->table.Matches(key))
        return InputStatus::Received;
    return InputStatus::Waiting;
}

void Sl_Inputs::selectModernViewport(uint32_t viewport,bool enabled)
{
    std::lock_guard lock(_modern->mutex);
    // Keep the game's off/auto behavior: an explicit OptiScaler enable may override game off.
    const bool on=enabled || (!Config::Instance()->FGFollowsGame() && Config::Instance()->IsFGEnabled());
    auto found=std::find_if(_modern->options.begin(),_modern->options.end(),[&](auto& o){return o.first==viewport;});
    if(found!=_modern->options.end())found->second=on;
    else if(_modern->options.size()<2)_modern->options.emplace_back(viewport,on);
    _modern->table.SelectViewport(viewport,on);
}

bool Sl_Inputs::modernConstants(const sl::Constants& values,uint32_t token,uint32_t viewport)
{
    _modern->ObserveExact();
    auto* fg=dynamic_cast<XeFG_Dx12*>(State::Instance().currentFG);
    if(!fg || !Config::Instance()->FGUseMutexForSwapchain.value_or_default()){_modern->Diagnose("real-only: no FG ownership transaction");return false;}
    OwnedTryLockGuard lease(fg->Mutex,556);
    if(!lease){_modern->Reject(token);return false;}
    if(!_modern->Sync(fg,true))return false;
    const auto record=_modern->Open(fg,viewport,token);
    if(!record)return false;
    sl::Constants data{};
    if(values.structVersion==data.structVersion)data=values;
    else if(values.structVersion==sl::kStructVersion1 || values.structVersion==0){
        // Existing v1 / Spider-Man convention; never read the v2 tail from a v1 object.
        memcpy(static_cast<void*>(&data),&values,sizeof(values)-sizeof(sl::Constants::minRelativeLinearDepthObjectSeparation));
        data.structVersion=sl::kStructVersion2;data.next=nullptr;
    }else{_modern->Reject(token);return false;}
    auto* config=Config::Instance();
    const auto reversed=slxefg::ResolveBoolean(static_cast<int>(data.depthInverted),config->FGXeFGDepthInverted.has_value(),config->FGXeFGDepthInverted.value_or_default());
    const auto jittered=slxefg::ResolveBoolean(static_cast<int>(data.motionVectorsJittered),config->FGXeFGJitteredMV.has_value(),config->FGXeFGJitteredMV.value_or_default());
    const auto highRes=slxefg::ResolveBoolean(static_cast<int>(data.motionVectorsDilated),config->FGXeFGHighResMV.has_value(),config->FGXeFGHighResMV.value_or_default());
    const unsigned invalidMask=(!reversed?1u:0u)|(!jittered?2u:0u)|(!highRes?4u:0u)|
        (reversed && jittered && highRes && !fg->MatchesStreamlineConventions(*reversed,*jittered,*highRes)?8u:0u)|
        (data.orthographicProjection!=sl::Boolean::eFalse?16u:0u)|(data.reset==sl::Boolean::eInvalid?32u:0u);
    const bool valid=invalidMask==0;
    // Camera recovery must use the resolved convention as well, including explicit unknown-value fallback.
    if(reversed)data.depthInverted=*reversed?sl::Boolean::eTrue:sl::Boolean::eFalse;
    if(jittered)data.motionVectorsJittered=*jittered?sl::Boolean::eTrue:sl::Boolean::eFalse;
    if(highRes)data.motionVectorsDilated=*highRes?sl::Boolean::eTrue:sl::Boolean::eFalse;
    if (reversed && engineType != sl::EngineType::eUnreal && data.orthographicProjection == sl::eFalse)
        StreamlineProjection::Recover(data, *reversed);
    _modern->payload[record->ringIndex].constants=data;
    {
        std::lock_guard lock(_modern->mutex);
        const bool received=_modern->table.ConstantsFor(record->key,{valid,data.mvecScale.x,data.mvecScale.y,invalidMask});
        _modern->ClearInputStatus();
        if(received && valid){_modern->inputKey=record->key;_modern->inputTime=std::chrono::steady_clock::now();}
    }
    FG_Constants constants{};
    if(reversed.value_or(false))constants.flags|=FG_Flags::InvertedDepth;
    if(jittered.value_or(false))constants.flags|=FG_Flags::JitteredMVs;
    if(highRes.value_or(false))constants.flags|=FG_Flags::DisplayResolutionMVs;
    if(config->FGAsync.value_or_default())constants.flags|=FG_Flags::Async;
    if(StreamlineProjection::InfiniteFar(data.cameraNear, data.cameraFar))constants.flags|=FG_Flags::InfiniteDepth;
    fg->EvaluateStateUnderLock(State::Instance().currentD3D12Device,constants);
    if(config->IsFGEnabled() && !fg->IsActive() && !fg->IsPaused())fg->Activate();
    return valid;
}

static std::optional<size_t> ModernType(sl::BufferType type)
{
    if(type==sl::kBufferTypeDepth)return 0;
    if(type==sl::kBufferTypeMotionVectors)return 1;
    if(type==sl::kBufferTypeHUDLessColor)return 2;
    if(type==sl::kBufferTypeUIColorAndAlpha)return 3;
    if(type==sl::kBufferTypeBackbuffer)return slxefg::ColorResource;
    return {};
}
static FG_ResourceType ModernFGType(size_t type)
{
    constexpr FG_ResourceType types[]={FG_ResourceType::Depth,FG_ResourceType::Velocity,FG_ResourceType::HudlessColor,FG_ResourceType::UIColor};
    return types[type];
}
static bool ModernFormat(size_t type,DXGI_FORMAT format)
{
    if(type==0)return format==DXGI_FORMAT_R32_FLOAT || format==DXGI_FORMAT_R32_TYPELESS || format==DXGI_FORMAT_D32_FLOAT ||
        format==DXGI_FORMAT_R24G8_TYPELESS || format==DXGI_FORMAT_D24_UNORM_S8_UINT || format==DXGI_FORMAT_R16_UNORM || format==DXGI_FORMAT_D16_UNORM;
    if(type==1)return format==DXGI_FORMAT_R16G16_FLOAT || format==DXGI_FORMAT_R32G32_FLOAT || format==DXGI_FORMAT_R16G16_SNORM;
    return format==DXGI_FORMAT_R8G8B8A8_UNORM || format==DXGI_FORMAT_B8G8R8A8_UNORM ||
        format==DXGI_FORMAT_R10G10B10A2_UNORM || format==DXGI_FORMAT_R16G16B16A16_FLOAT;
}

bool Sl_Inputs::modernResource(const sl::ResourceTag& tag, void* list, std::optional<uint32_t> token,
                              uint32_t viewport, const GlobalTagBatch& batch)
{
    if (token)
        _modern->ObserveExact();
    else
    {
        // Direct callers get a one-item batch; the public hook supplies its whole-call lease.
        if (!batch)
            return modernResource(tag, list, token, viewport, beginGlobalTags(viewport));
        if (batch->state != _modern || batch->viewport != viewport)
            return false;
        if (batch->legacy)
            return reportLegacyResource(tag, list);
        if (!batch->candidate)
            return false;
    }
    auto* fg=dynamic_cast<XeFG_Dx12*>(State::Instance().currentFG);
    if(!fg || !Config::Instance()->FGUseMutexForSwapchain.value_or_default()){_modern->Diagnose("real-only: no FG ownership transaction");return false;}
    OwnedTryLockGuard lease(fg->Mutex,556);
    if (!lease)
    {
        // A global batch may have outlived its candidate; never reject a newer record.
        modernClear(token, viewport, batch);
        return false;
    }
    if(!_modern->Sync(fg,token.has_value()))return false;
    std::optional<slxefg::SlFrameRecord> record;
    if (token)
        record = _modern->Open(fg, viewport, token);
    else
    {
        std::lock_guard lock(_modern->mutex);
        if (_modern->table.Matches(*batch->candidate))
            record = *_modern->table.Find(*batch->candidate);
    }
    if(!record)return false;
    if(tag.type==sl::kBufferTypeBackbuffer && (!tag.resource || !tag.resource->native)){
        // Streamline permits a rectangle-only Backbuffer declaration. It does
        // not prove a Color resource and must not invent one from another frame.
        slxefg::Rect rect{tag.extent.left,tag.extent.top,tag.extent.width,tag.extent.height};
        std::lock_guard lock(_modern->mutex);
        return _modern->table.OutputFor(record->key,rect.width && rect.height ? std::optional(rect):std::nullopt);
    }
    const auto type=ModernType(tag.type);
    if(!type)return false; // Linear/HiRes depth are RR inventory, not native device depth proof.
    auto& payload=_modern->payload[record->ringIndex];
    if(*type==2 && record->resources[2].identity && Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default())return false;
    slxefg::Resource resource{};
    auto publish=[&]{std::lock_guard lock(_modern->mutex);return _modern->table.ResourceFor(record->key,*type,resource);};
    if(!tag.resource || !tag.resource->native){const bool ok=publish();if(ok){payload.owners[*type].Reset();
        if(*type<2)payload.debugCopies[*type].reset();}return ok;}
    auto* native=static_cast<ID3D12Resource*>(tag.resource->native);
    const auto desc=native->GetDesc();
    const bool extentSpecified=tag.extent.width || tag.extent.height || tag.extent.left || tag.extent.top;
    const slxefg::Rect rect=extentSpecified?slxefg::Rect{tag.extent.left,tag.extent.top,tag.extent.width,tag.extent.height}:
        slxefg::Rect{0,0,desc.Width<=UINT32_MAX?static_cast<uint32_t>(desc.Width):0,desc.Height};
    // This boundary precedes lifetime/list validation: an exposed mandatory duplicate
    // must neither poison nor refresh the previously accepted submission witness.
    if (*type < 2 && record->resources[*type].sdkTagged)
    {
        resource.identity = reinterpret_cast<uintptr_t>(native);
        resource.rect = rect;
        return publish();
    }
    if(desc.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || desc.DepthOrArraySize!=1 || desc.SampleDesc.Count!=1 ||
       !ModernFormat(*type,desc.Format) || !slxefg::ValidRect(rect,desc.Width,desc.Height)){
        if(*type==slxefg::ColorResource)_modern->Reject(token);else publish();
        return false;
    }
    // XeFG consumes its native swapchain backbuffer; it has no Color tag/copy
    // entry point. An expired Color pointer cannot be promoted to an SDK copy.
    if(*type==slxefg::ColorResource && tag.lifecycle!=sl::eValidUntilPresent){
        _modern->Reject(token);
        _modern->Diagnose("real-only: native Backbuffer Color must remain valid until Present");
        return false;
    }
    auto* config=Config::Instance();
    if((*type==2 && config->FGDisableHudless.value_or_default()) || (*type==3 && config->FGDisableUI.value_or_default()))return false;
    resource.identity=reinterpret_cast<uintptr_t>(native);resource.rect=rect;resource.state=tag.resource->state;
    resource.receipt.identity=record->bundle.identity;
    resource.receipt.resource=resource.identity;
    resource.receipt.resourceGeneration=record->bundle.identity.swapchainGeneration;
    resource.receipt.descriptorGeneration=record->key.sourceEpoch;
    // SL supplies the authoritative declared resource state. This is not an
    // independent D3D12 barrier trace; producer ordering is proved at submission.
    resource.receipt.trackedState=resource.receipt.expectedState=resource.state;
    resource.receipt.stateKnown=true;
    resource.receipt.nativeGameSource=true;
    resource.receipt.tagQpc=FrameLifecycle::Dx12::Qpc();
    const bool forcedNow=(*type==0 && config->FGDepthValidNow.value_or_default()) ||
        (*type==1 && config->FGVelocityValidNow.value_or_default()) || (*type==2 && config->FGHudlessValidNow.value_or_default());
    resource.presentLifetime=tag.lifecycle==sl::eValidUntilPresent && !forcedNow;
    if(tag.lifecycle!=sl::eValidUntilPresent && tag.lifecycle!=sl::eOnlyValidNow && tag.lifecycle!=sl::eValidUntilEvaluate){resource={};publish();return false;}
    if(resource.presentLifetime){
        resource.receipt.lifetime=FrameLifecycle::ResourceLifetime::BorrowedUntilPresent;
        Microsoft::WRL::ComPtr<ID3D12Resource> retained=native;
        if(*type==slxefg::ColorResource){
            const auto owner=FrameLifecycle::Dx12::OwnerOf(State::Instance().currentFGSwapchain);
            if(!owner || owner->maintenance || owner->session!=record->bundle.identity.sessionGeneration ||
               owner->generation!=record->bundle.identity.swapchainGeneration)return false;
            Microsoft::WRL::ComPtr<ID3D12Resource> retired;
            std::lock_guard colorLock(_modern->colorMutex);
            std::lock_guard metadataLock(_modern->mutex);
            if(!_modern->table.ResourceFor(record->key,*type,resource) ||
               !_modern->table.OutputFor(record->key,rect))return false;
            retired=std::move(payload.owners[*type]);
            payload.owners[*type]=std::move(retained);payload.colorChain=owner->native;
            return true;
        }
        if(!publish())return false;
        payload.owners[*type]=std::move(retained);
        if(*type<2)payload.debugCopies[*type].reset();
        return true;
    }
    resource.recording=slxefg::Recordings().Snapshot(reinterpret_cast<uintptr_t>(list));
    if(!resource.recording || !payload.bound || !list){resource={};publish();_modern->Diagnose("real-only: no current observed recording");return false;}
    // These explicit options select a separate local copy/composition path, not SDK ONLY_NOW.
    if((*type==2 && State::Instance().fgHudlessCompare) ||
       (*type==3 && (config->FGDrawUIOverFG.value_or_default() || XeFGProxy::SetUiCompositionState()==nullptr))){
        _modern->Reject(token);
        _modern->Diagnose(*type==2 ? "yalnız gerçek kare: HUD karşılaştırması ONLY_NOW yerine yerel kopya gerektiriyor" :
            config->FGDrawUIOverFG.value_or_default() ? "yalnız gerçek kare: UI üstüne çizim ONLY_NOW yerine yerel kopya gerektiriyor" :
            "yalnız gerçek kare: SDK UI etiketleme işlevi mevcut değil");
        return false;}

    if (*type >= 2)
    {
        // ONLY_NOW must be tagged inside this callback. The source's local
        // offset may differ from the separately declared back-buffer offset.
        const auto target = record->outputRect.value_or(rect);
        if (rect.width != target.width || rect.height != target.height)
        {
            _modern->Reject(token);
            return false;
        }
        fg->SetInterpolationRect(target.width, target.height, record->ringIndex);
        fg->SetInterpolationPos(target.left, target.top, record->ringIndex);
    }
    resource.recording->sourceEpoch=record->key.sourceEpoch;resource.recording->sdkId=*record->key.frameToken;
    if(record->resources[*type].sdkTagged){resource.sdkTagged=true;const bool same=publish();return same && *type>=2;}
    Dx12Resource input{};input.type=ModernFGType(*type);input.resource=native;input.cmdList=static_cast<ID3D12GraphicsCommandList*>(list);
    input.frameIndex=record->ringIndex;input.left=rect.left;input.top=rect.top;input.width=rect.width;input.height=rect.height;
    input.state=static_cast<D3D12_RESOURCE_STATES>(resource.state);input.validity=FG_ResourceValidity::ValidNow;
    resource.receipt.commandList=resource.recording->listIdentity;
    resource.receipt.recordingGeneration=resource.recording->recordingGeneration;
    resource.receipt.lifetime=FrameLifecycle::ResourceLifetime::SdkCopy;
    // Hold the source until the exact observed recording has really executed.
    // Reset after Execute cannot revoke this queued copy's ownership.
    auto& nativeUses=FrameLifecycle::Dx12::Uses();
    const auto nativeGeneration=nativeUses.Generation(resource.recording->listIdentity);
    if(!nativeUses.KeepBatch(resource.recording->listIdentity,nativeGeneration,{native}) ||
       !FrameLifecycle::Dx12::Recordings().Keep(resource.recording->listIdentity,
        resource.recording->recordingGeneration,native)){_modern->Reject(token);return false;}
    input.receipt=resource.receipt;
    // No raw list pointer is retained by this adapter. The SDK ONLY_NOW copy is recorded in this callback.
    if(!slxefg::TagOnlyNow(*resource.recording,slxefg::Recordings(),[&]{
        const int view=native::motion_debug::Selected();
        if((*type==0 && view==4) || (*type==1 && view==0))
            payload.debugCopies[*type]=native::motion_debug::CaptureOnlyNow103(input.cmdList,native,
                resource.receipt,rect,*type==0,*resource.recording);
        return fg->SetResourceForFrame(*payload.bound,&input);
    })){_modern->Reject(token);return false;}
    resource.sdkTagged=true;
    return publish();
}

void Sl_Inputs::modernClear(std::optional<uint32_t> token, uint32_t viewport, const GlobalTagBatch& batch)
{
    if (token)
        _modern->ObserveExact();
    else
    {
        if (!batch)
            return modernClear(token, viewport, beginGlobalTags(viewport));
        if (batch->state != _modern || batch->viewport != viewport || batch->legacy || !batch->candidate)
            return;
    }
    std::lock_guard lock(_modern->mutex);
    auto* record = token ? _modern->table.Find(*token) : _modern->table.Find(*batch->candidate);
    if (record && record->key.viewport == viewport &&
        (token ? record->key.frameToken == token : record->key == *batch->candidate))
        record->poisoned = true;
}

void Sl_Inputs::modernMarkPresent(uint32_t token)
{
    _modern->ObserveExact();
    auto* fg=dynamic_cast<XeFG_Dx12*>(State::Instance().currentFG);
    if(!fg || !Config::Instance()->FGUseMutexForSwapchain.value_or_default())return;
    OwnedTryLockGuard lease(fg->Mutex,556);
    if(!lease){_modern->Reject(token);return;}
    if(!_modern->Sync(fg,true))return;
    std::lock_guard lock(_modern->mutex);
    if(_modern->route.Exact(token,fg->UsedSdkIdWatermark()))_modern->table.MarkPresent(token);
}

void Sl_Inputs::modernSkipPresent(XeFG_Dx12* fg)
{
    if(!fg)return;
    std::lock_guard lock(_modern->mutex);
    if(_modern->statusProvider!=reinterpret_cast<uintptr_t>(fg) || !_modern->route.HasExact())return;
    // Do not Sync, acquire the provider mutex, call the SDK or release COM
    // owners here. Fast and nested forwarding may not own an FG transaction.
    _modern->table.DiscardPresentBoundary();
    _modern->ClearInputStatus();
    _modern->lastBundle.reset();
    _modern->debugRecord.reset();
}

bool Sl_Inputs::modernPresent(XeFG_Dx12* fg)
{
    if(!fg)return false;
    {std::lock_guard lock(_modern->mutex);_modern->lastBundle.reset();_modern->debugRecord.reset();}
    if(_modern->BeginLegacy(true)){
        _modern->Diagnose("legacy compatibility: no exact input contract yet");
        return _modern->RunLegacy([&]{return fg->Present();});
    }
    if(!Config::Instance()->FGUseMutexForSwapchain.value_or_default() || fg->Mutex.getOwner()!=2){
        _modern->Diagnose("real-only: no FG ownership transaction");return false;
    }
    if(!_modern->Sync(fg))return false;
    std::optional<slxefg::SlFrameRecord> record;
    slxefg::FrameInspection inspection;
    {std::lock_guard lock(_modern->mutex);_modern->preparedInput.reset();inspection=_modern->table.Inspect();record=_modern->table.TakePresent();}
    if(!record){_modern->DiagnoseRejected(inspection);return false;}
    record->bundle.presentQpc=FrameLifecycle::Dx12::Qpc();
    record->bundle.upstreamIdentity=FrameLifecycle::ImportedFrame().value_or(FrameLifecycle::FrameIdentity{});
    record->bundle.motionSource=FrameLifecycle::MotionSource::Native;
    struct PublishBundle {
        ModernState& state; FrameLifecycle::FrameBundle& bundle;
        bool exact=false,completed=false,prepared=false;
        ~PublishBundle(){
            {std::lock_guard lock(state.mutex);state.lastBundle=bundle;}
            Lemmylevni::Diagnostics::Frame103::Observe(bundle,exact,exact,exact,completed,
                prepared?"":exact?"sdk-admission-rejected":"resource-contract-rejected");
        }
    } publishBundle{*_modern,record->bundle};
    auto& payload=_modern->payload[record->ringIndex];
    if(!payload.bound || !payload.constants)return false;
    const auto index=record->ringIndex;
    auto data=*payload.constants;
    const bool infinite = StreamlineProjection::InfiniteFar(data.cameraNear, data.cameraFar);
    if(infinite)data.cameraFar=data.cameraNear+1;
    if(!fg->SetSourceInfiniteDepth(*payload.bound,infinite))return false;
    if(!xefg::Finite(data.cameraNear)||!xefg::Finite(data.cameraFar)||!xefg::Finite(data.cameraFOV)||
        !xefg::Finite(data.cameraAspectRatio)||!xefg::Finite(data.jitterOffset.x)||!xefg::Finite(data.jitterOffset.y))return false;
    if((record->resources[2].identity && Config::Instance()->FGDisableHudless.value_or_default()) ||
       (record->resources[3].identity && Config::Instance()->FGDisableUI.value_or_default()))return false;
    std::optional<slxefg::Rect> output=record->outputRect;
    if(!output && record->resources[2].identity)output=record->resources[2].rect;
    if(!output && record->resources[3].identity)output=record->resources[3].rect;
    DXGI_SWAP_CHAIN_DESC desc{};
    if(!State::Instance().currentFGSwapchain || FAILED(State::Instance().currentFGSwapchain->GetDesc(&desc)))return false;
    if(!output)output=slxefg::Rect{0,0,desc.BufferDesc.Width,desc.BufferDesc.Height};
    if(!slxefg::ValidRect(*output,desc.BufferDesc.Width,desc.BufferDesc.Height))return false;
    fg->SetInterpolationRect(output->width,output->height,index);fg->SetInterpolationPos(output->left,output->top,index);
    // The game's UNTIL_PRESENT contract orders its producers before this queue
    // boundary. No CPU wait is inserted for same-queue SDK consumption.
    const auto producer=FrameLifecycle::Dx12::Timelines().Signal(fg->GetCommandQueue());
    if(!producer || producer.Completed()==UINT64_MAX)return false;
    auto inputLease=std::make_unique<FrameLifecycle::Dx12::ResourceLease>();
    if(!inputLease->Admitted())return false;
    struct CancelUnexposed {
        std::unique_ptr<FrameLifecycle::Dx12::ResourceLease>& lease;
        ~CancelUnexposed(){if(lease)lease->CancelUnsubmitted();}
    } cancelUnexposed{inputLease};
    Microsoft::WRL::ComPtr<ID3D12Resource> colorOwner;
    uintptr_t colorChain=0;
    // Validate the complete snapshot before committing any deferred SDK tag.
    bool allCompleted=true;
    for(size_t type=0;type<slxefg::ResourceCount;++type){auto& r=record->resources[type];if(!r.identity)continue;
        if (type >= 2 && (r.rect.width != output->width || r.rect.height != output->height))
        {
            const bool manualFullUI = type == 3 && Config::Instance()->FGDrawUIOverFG.value_or_default() &&
                                      r.rect.width == desc.BufferDesc.Width && r.rect.height == desc.BufferDesc.Height;
            if (!manualFullUI) return false;
        }
        FrameLifecycle::Dx12::FencePoint point=producer;
        if(!r.presentLifetime){
            if(!r.sdkTagged || !r.recording || r.recording->sourceEpoch!=record->key.sourceEpoch ||
               r.recording->sdkId!=*record->key.frameToken)return false;
            const auto submitted=FrameLifecycle::Dx12::Recordings().Read(r.recording->listIdentity,
                r.recording->recordingGeneration);
            if(!submitted || submitted->Queue()!=fg->GetCommandQueue())return false;
            point=*submitted;
        }else if(type==slxefg::ColorResource){
            {
                std::lock_guard lock(_modern->colorMutex);
                colorOwner=std::move(payload.owners[type]);colorChain=payload.colorChain;payload.colorChain=0;
            }
            const auto owner=FrameLifecycle::Dx12::OwnerOf(State::Instance().currentFGSwapchain);
            Microsoft::WRL::ComPtr<IDXGISwapChain3> swap;
            Microsoft::WRL::ComPtr<ID3D12Resource> backbuffer;
            if(!colorOwner || !owner || colorChain!=owner->native ||
               owner->session!=record->bundle.identity.sessionGeneration ||
               owner->generation!=record->bundle.identity.swapchainGeneration ||
               FAILED(State::Instance().currentFGSwapchain->QueryInterface(IID_PPV_ARGS(&swap))) || !swap ||
               FAILED(swap->GetBuffer(swap->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&backbuffer))) || !backbuffer ||
               FrameLifecycle::Dx12::Identity(backbuffer.Get())!=FrameLifecycle::Dx12::Identity(colorOwner.Get()))return false;
        }else if(!payload.owners[type].Get() || !inputLease->Keep(payload.owners[type].Get()))return false;
        r.receipt.producerQueue=reinterpret_cast<uintptr_t>(point.Queue());
        r.receipt.completionFence=reinterpret_cast<uintptr_t>(point.Fence());
        r.receipt.completionValue=point.value;r.receipt.submitted=true;
        const auto valid=FrameLifecycle::Validate(record->bundle.identity,r.receipt,
            {reinterpret_cast<uintptr_t>(fg->GetCommandQueue()),point.Completed(),
             record->bundle.identity.swapchainGeneration,record->key.sourceEpoch,false});
        if(valid!=FrameLifecycle::Rejection::None)return false;
        allCompleted=allCompleted && point.Complete();
        record->bundle.Get(slxefg::ResourceRoles[type])=r.receipt;
    }
    publishBundle.exact=true;publishBundle.completed=allCompleted;
    if(native::motion_debug::Selected()>=0){std::lock_guard lock(_modern->mutex);_modern->debugRecord=*record;}
    fg->SetCameraValues(data.cameraNear,data.cameraFar,data.cameraFOV,data.cameraAspectRatio,0,index);
    fg->SetCameraData(reinterpret_cast<float*>(&data.cameraPos),reinterpret_cast<float*>(&data.cameraUp),reinterpret_cast<float*>(&data.cameraRight),reinterpret_cast<float*>(&data.cameraFwd),index);
    fg->SetJitter(data.jitterOffset.x,data.jitterOffset.y,index);
    fg->SetMVScale(data.mvecScale.x*record->resources[1].rect.width,data.mvecScale.y*record->resources[1].rect.height,index);
    fg->SetReset(data.reset==sl::Boolean::eTrue,index);fg->SetFrameTimeDelta(State::Instance().lastFGFrameTime,index);
    record->bundle.resetReason=data.reset==sl::Boolean::eTrue?FrameLifecycle::ResetReason::SceneCut:
        FrameLifecycle::ResetReason::None;
    auto current=[&]{
        const auto owner=fg->QualifyPresentSource(State::Instance().currentFGSwapchain);
        const auto native=DlssNr::LegacyFrame::SwapchainSource(State::Instance().currentFGSwapchain);
        std::lock_guard lock(_modern->mutex);
        return owner && owner.owner==_modern->owner && owner.epoch==_modern->epoch &&
            native.identity==_modern->nativeIdentity && native.generation==_modern->nativeGeneration &&
            _modern->table.SnapshotCurrent(record->key);
    };
    if(!current())return false;
    // From the first SDK tag onward, keep every borrowed resource even if a
    // later tag fails. Only an actual native Present can seal consumer use.
    {
        std::lock_guard lock(_modern->pendingMutex);
        if(_modern->pendingUses.size()>=BUFFER_COUNT*4)return false;
        inputLease->Producer(producer);
        _modern->pendingUses.push_back({std::move(inputLease),fg->GetCommandQueue(),
            record->bundle.identity.sessionGeneration,record->bundle.identity.swapchainGeneration,
            reinterpret_cast<uintptr_t>(fg),fg->SdkContextGeneration()});
    }
    // Native Color must not be hidden in the generic deferred collector: its
    // final backbuffer reference has an explicit pre-Resize retirement path.
    if(colorOwner && !ModernState::Colors().Keep(colorChain,reinterpret_cast<uintptr_t>(fg),
        fg->SdkContextGeneration(),std::move(colorOwner),producer))return false;
    bool accepted=true;
    for(size_t type=0;type<slxefg::SdkResourceCount;++type){const auto& r=record->resources[type];if(!r.identity || !r.presentLifetime)continue;
        Dx12Resource input{};input.type=ModernFGType(type);input.resource=payload.owners[type].Get();input.frameIndex=index;
        input.left=r.rect.left;input.top=r.rect.top;input.width=r.rect.width;input.height=r.rect.height;
        input.state=static_cast<D3D12_RESOURCE_STATES>(r.state);input.validity=FG_ResourceValidity::UntilPresent;
        input.receipt=r.receipt;
        if(type==2){const auto source=DlssNr::LegacyFrame::SwapchainSource(State::Instance().currentFGSwapchain);
            const auto texture=input.resource->GetDesc();
            input.nativeGameHudless=source.identity && source.generation && r.rect.left==0 && r.rect.top==0 &&
                r.rect.width==texture.Width && r.rect.height==texture.Height && texture.Format==desc.BufferDesc.Format &&
                r.rect.width==desc.BufferDesc.Width && r.rect.height==desc.BufferDesc.Height;
            input.nativeHudlessFrame=record->localSerial;input.nativeHudlessSource=source.identity;input.nativeHudlessGeneration=source.generation;}
        // Feed both mandatory records even during Task A's metadata-only recovery probe.
        if(!current())return false;
        const bool tagged=fg->SetResourceForFrame(*payload.bound,&input);accepted=tagged && accepted;
    }
    if(!current())return false;
    const bool prepared=accepted && fg->Present(*payload.bound);
    publishBundle.prepared=prepared;
    if(prepared){std::lock_guard lock(_modern->mutex);
        if(_modern->inputKey==record->key && _modern->table.SnapshotCurrent(record->key))
            _modern->preparedInput=record->key;
    }
    _modern->Diagnose(prepared?"modern exact source prepared":"real-only: exact SDK admission rejected");
    return prepared;
}

std::optional<FrameLifecycle::FrameBundle> Sl_Inputs::modernFrameBundle() const
{
    std::lock_guard lock(_modern->mutex);
    return _modern->lastBundle;
}

bool Sl_Inputs::modernDebugPresent(XeFG_Dx12* fg, IDXGISwapChain* chain, bool preparationAttempted)
try {
    namespace D=native::motion_debug;
    if(D::Selected()<0 || !modernRoute() || !fg || !chain || fg->Mutex.getOwner()!=2 ||
       !Config::Instance()->FGUseMutexForSwapchain.value_or_default() || !_modern->Sync(fg))return false;
    const auto owner=FrameLifecycle::Dx12::OwnerOf(chain);
    if(!owner || !owner->PresentActive() || owner->maintenance)return false;
    D::Frame103 frame;
    std::optional<slxefg::SlFrameRecord> record;
    {
        std::lock_guard lock(_modern->mutex);
        record=std::move(_modern->debugRecord);_modern->debugRecord.reset();
        // FG idle: consume the exact PCL-bound input solely for this diagnostic.
        // No SDK Present, activation, estimated frame number or config mutation.
        if(!preparationAttempted)record=_modern->table.TakePresent();
        if(record && !_modern->table.SnapshotCurrent(record->key))record.reset();
    }
    if(record && record->bundle.identity.sessionGeneration==owner->session &&
       record->bundle.identity.swapchainGeneration==owner->generation){
        frame.identity=record->bundle.identity;
        auto& payload=_modern->payload[record->ringIndex];
        if(payload.constants){const auto& c=*payload.constants;
            frame.motionScaleX=c.mvecScale.x*record->resources[1].rect.width;
            frame.motionScaleY=c.mvecScale.y*record->resources[1].rect.height;
            // SL declares normalized screen-space scale. No 3D projection or
            // missing convention is silently presented as a two-dimensional field.
            frame.motionKnown=c.motionVectors3D==sl::Boolean::eFalse &&
                slxefg::Finite(frame.motionScaleX) && slxefg::Finite(frame.motionScaleY) &&
                frame.motionScaleX!=0 && frame.motionScaleY!=0;
            frame.cutKnown=c.reset!=sl::Boolean::eInvalid;frame.cutValue=c.reset==sl::Boolean::eTrue;
        }
        const auto borrowedProducer=FrameLifecycle::Dx12::Timelines().Signal(fg->GetCommandQueue());
        for(size_t type=0;type<2;++type){const auto& resource=record->resources[type];auto& field=frame.fields[type];
            field.receipt=resource.receipt;field.rect=resource.rect;field.depth=type==0;
            if(resource.presentLifetime){field.borrowed=payload.owners[type];field.producer=borrowedProducer;}
            else if(resource.recording && resource.recording->sourceEpoch==record->key.sourceEpoch &&
                    resource.recording->sdkId==*record->key.frameToken){
                const auto submitted=FrameLifecycle::Dx12::Recordings().Read(resource.recording->listIdentity,
                    resource.recording->recordingGeneration);
                if(submitted){field.producer=*submitted;field.captured=payload.debugCopies[type];}
            }
            if(field.producer){field.receipt.producerQueue=reinterpret_cast<uintptr_t>(field.producer.Queue());
                field.receipt.completionFence=reinterpret_cast<uintptr_t>(field.producer.Fence());
                field.receipt.completionValue=field.producer.value;field.receipt.submitted=true;}
        }
    }
    return D::RenderNative103(chain,fg->GetCommandQueue(),frame);
}catch(...){return false;} // Optional diagnostics never replace the original Present result.

void Sl_Inputs::modernEndPresent(XeFG_Dx12* fg, bool nativeSucceeded)
{
    if(!fg || !nativeSucceeded || fg->Mutex.getOwner()!=2)return;
    // XeFG's public DX12 contract submits its internal work on the application
    // queue. UNTIL_NEXT_PRESENT resources remain retained through this actual
    // post-Present queue fence, independent of SDK status/display counters.
    const auto consumer=FrameLifecycle::Dx12::Timelines().Signal(fg->GetCommandQueue());
    if(!consumer)return;
    ModernState::Colors().Seal(reinterpret_cast<uintptr_t>(fg),fg->SdkContextGeneration(),consumer);
    std::vector<ModernState::PendingUse> retiring;
    {
        std::lock_guard lock(_modern->pendingMutex);
        for(auto& use:_modern->pendingUses)
            if(use.queue==consumer.Queue() && use.provider==reinterpret_cast<uintptr_t>(fg) &&
               use.sdkGeneration==fg->SdkContextGeneration())retiring.push_back(std::move(use));
        std::erase_if(_modern->pendingUses,[](const ModernState::PendingUse& use){return !use.lease;});
    }
    // Queue calls and COM Release can reenter. Neither runs under pendingMutex.
    for(auto& use:retiring)use.lease->Seal(consumer);
}

bool Sl_Inputs::modernBeforeResize(IUnknown* chain)
{
    if(!chain)return false;
    const auto owner=FrameLifecycle::Dx12::OwnerOf(chain);
    const auto native=owner?owner->native:FrameLifecycle::Dx12::Identity(chain);
    if(!native || !ModernState::Colors().Collect(native,true))return false;
    // A never-consumed Color declaration has no GPU use from this adapter.
    // Retire it as well, so even tag -> Resize without Present does not leave
    // an extra backbuffer owner. Reentrant COM callbacks see unlocked metadata.
    std::array<Microsoft::WRL::ComPtr<ID3D12Resource>,BUFFER_COUNT> retired;
    std::lock_guard colorLock(_modern->colorMutex);
    std::lock_guard metadataLock(_modern->mutex);
    for(size_t i=0;i<BUFFER_COUNT;++i){
        auto& payload=_modern->payload[i];
        if(payload.colorChain!=native)continue;
        retired[i]=std::move(payload.owners[slxefg::ColorResource]);payload.colorChain=0;
        if(payload.bound)
            if(auto* record=_modern->table.Find(payload.bound->sdkId);record && record->ringIndex==i)
                record->poisoned=true;
    }
    return true;
}

void Sl_Inputs::modernRetireContext(XeFG_Dx12* fg, uint64_t sdkGeneration)
{
    if(!fg || !sdkGeneration)return;
    // Called only after the vendor acknowledged Destroy for this exact context.
    // Retain on failed Signal; no age or a new SDK generation can prove this.
    std::vector<ModernState::PendingUse> retiring;
    {
        std::lock_guard lock(_modern->pendingMutex);
        for(auto& use:_modern->pendingUses)
            if(use.provider==reinterpret_cast<uintptr_t>(fg) && use.sdkGeneration==sdkGeneration)
                retiring.push_back(std::move(use));
        std::erase_if(_modern->pendingUses,[](const ModernState::PendingUse& use){return !use.lease;});
    }
    for(auto& use:retiring){
        const auto consumer=FrameLifecycle::Dx12::Timelines().Signal(use.queue);
        if(consumer){
            use.lease->Seal(consumer);
            ModernState::Colors().Seal(reinterpret_cast<uintptr_t>(fg),sdkGeneration,consumer);
        }
        // ResourceLease's unsealed destructor quarantines a failed signal;
        // its global capacity prevents unbounded future resource admission.
    }
}
