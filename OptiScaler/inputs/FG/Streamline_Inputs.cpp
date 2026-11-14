#include "pch.h"
#include "Streamline_Inputs.h"
#include <framegen/dlssg/DLSSG_Common.h>
#include <dlssnr/backend/LegacyFrameSource.h>
#include <Config.h>
#include <resource_tracking/ResTrack_dx12.h>
#include <magic_enum.hpp>

void Sl_Inputs::CheckForFrame(IFGFeature* fg, uint32_t frameId)
{
    std::scoped_lock lock(_frameBoundaryMutex);

    const bool presentMarked = _isFrameFinished && _lastPresentFrameId == _currentFrameId;
    const bool fgDispatched =
        fg->IsActive() && !fg->IsPaused() && fg->IsDispatched() && fg->FrameCount() == _currentFrameId;

    if ((presentMarked || fgDispatched) && frameId == 0 && _currentFrameId != 0)
    {
        LOG_DEBUG("1> CheckForFrame: frameId={}, currentFrameId={}, lastPresentFrameId={}, isFrameFinished={}", frameId,
                  _currentFrameId, _lastPresentFrameId, _isFrameFinished);

        _isFrameFinished = false;

        fg->StartNewFrame();
        _currentIndex = fg->GetIndex();
        _currentFrameId++;
        _frameIdIndex[_currentIndex] = _currentFrameId;
    }
    else if (frameId != 0 && frameId > _currentFrameId)
    {
        LOG_DEBUG("2> CheckForFrame: frameId={}, currentFrameId={}, lastPresentFrameId={}, isFrameFinished={}", frameId,
                  _currentFrameId, _lastPresentFrameId, _isFrameFinished);

        _isFrameFinished = false;
        //_lastPresentFrameId = frameId - 1;

        fg->StartNewFrame();
        _currentIndex = fg->GetIndex();
        _currentFrameId = frameId;
        _frameIdIndex[_currentIndex] = _currentFrameId;
    }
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

    CheckForFrame(fgOutput, frameId);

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

        // Frame data part
        // Nukem's function, licensed under GPLv3
        auto loadCameraMatrix = [&]()
        {
            if (data.orthographicProjection)
                return false;

            float projMatrix[4][4];
            memcpy(projMatrix, (void*) &data.cameraViewToClip, sizeof(projMatrix));

            // BUG: Various RTX Remix-based games pass in an identity matrix which is completely useless. No
            // idea why.
            const bool isEmptyOrIdentityMatrix = [&]()
            {
                float m[4][4] = {};
                if (memcmp(projMatrix, m, sizeof(m)) == 0)
                    return true;

                m[0][0] = m[1][1] = m[2][2] = m[3][3] = 1.0f;
                return memcmp(projMatrix, m, sizeof(m)) == 0;
            }();

            if (isEmptyOrIdentityMatrix)
                return false;

            // a 0 0 0
            // 0 b 0 0
            // 0 0 c e
            // 0 0 d 0
            const double b = projMatrix[1][1];
            const double c = projMatrix[2][2];
            const double d = projMatrix[3][2];
            const double e = projMatrix[2][3];

            if (e < 0.0)
            {
                data.cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (d / c));
                data.cameraFar = static_cast<float>(d / (c + 1.0));
            }
            else
            {
                data.cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (-d / c));
                data.cameraFar = static_cast<float>(-d / (c - 1.0));
            }

            if (data.depthInverted)
                std::swap(data.cameraNear, data.cameraFar);

            data.cameraFOV = static_cast<float>(2.0 * std::atan(1.0 / b));
            return true;
        };

        static bool dontRecalc = false;

        LOG_TRACE("Camera from SL pre recalc near: {}, far: {}", data.cameraNear, data.cameraFar);

        // UE seems to not be passing the correct cameraViewToClip
        // and we can't use it to calculate cameraNear and cameraFar.
        if (engineType != sl::EngineType::eUnreal && !dontRecalc)
            loadCameraMatrix();

        // Workaround for more games with broken cameraViewToClip
        if (!dontRecalc && (data.cameraNear < 0.0f || data.cameraFar < 0.0f))
            dontRecalc = true;

        infiniteDepth = false;
        if (data.cameraNear != 0.0f && data.cameraFar == 0.0f)
        {
            // A CameraFar value of zero indicates an infinite far plane. Due to a bug in FSR's
            // setupDeviceDepthToViewSpaceDepthParams function, CameraFar must always be greater than
            // CameraNear when in use.

            infiniteDepth = true;
            data.cameraFar = data.cameraNear + 1.0f;
        }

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
        {
            std::scoped_lock lock(_frameBoundaryMutex);
            if (viewport == 0 && frameId != 0 && frameId == _currentFrameId && fgOutput->GetIndex() == _currentIndex)
            {
                if (auto* dlssg = dynamic_cast<DLSSG_Common*>(fgOutput))
                    dlssg->SetTemporalCamera(fgOutput->FrameCount(), data.clipToPrevClip, data.prevClipToClip,
                                             data.mvecScale.x, data.mvecScale.y);
            }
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

    static UINT64 lastFrameCount = 0;
    static UINT64 repeatsInRow = 0;
    if (lastFrameCount == fgOutput->FrameCount())
    {
        repeatsInRow++;
    }
    else
    {
        lastFrameCount = fgOutput->FrameCount();
        repeatsInRow = 0;
    }

    if (repeatsInRow > 10 && fgOutput->IsActive())
    {
        LOG_WARN("Many frame count repeats in a row, stopping FG");
        State::Instance().fgChanged = true;
        repeatsInRow = 0;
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

bool Sl_Inputs::reportResource(const sl::ResourceTag& tag, void* cmdBuffer, uint32_t frameId)
{
    auto& state = State::Instance();
    state.dlssgLastFrame = state.fgLastFrame;

    auto fgOutput = state.CurrentFG();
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
              magic_enum::enum_name(tag.lifecycle), frameId);

    CheckForFrame(fgOutput, frameId);

    if (tag.resource->native == nullptr)
    {
        LOG_TRACE("tag.resource->native is null");
        return false;
    }

    if (!cmdBuffer && tag.lifecycle == sl::eOnlyValidNow)
        LOG_TRACE("cmdBuffer is null");

    auto type = GetResourceType(tag.type);

    if (!type.has_value())
        return false;

    auto validity =
        (tag.lifecycle == sl::eValidUntilPresent) ? FG_ResourceValidity::UntilPresent : FG_ResourceValidity::ValidNow;

    // If eValidUntilEvaluate is provided without cmdList when there's not much we can do
    if (!cmdBuffer && validity != FG_ResourceValidity::UntilPresent)
    {
        LOG_WARN("YOLOing resource validity due to missing cmdList");
        validity = FG_ResourceValidity::UntilPresent;
    }

    if ((type == FG_ResourceType::Depth && config->FGDepthValidNow.value_or_default()) ||
        (type == FG_ResourceType::Velocity && config->FGVelocityValidNow.value_or_default()) ||
        (type == FG_ResourceType::HudlessColor && config->FGHudlessValidNow.value_or_default()))
    {
        validity = FG_ResourceValidity::ValidNow;
    }

    int frameIndex = -1;
    bool nativeFrameMatched = false;

    if (frameId > 0)
    {
        frameIndex = IndexForFrameId(frameId);
        nativeFrameMatched = frameIndex >= 0 && frameIndex == fgOutput->GetIndex();

        if (frameIndex < 0)
        {
            LOG_WARN("Frame ID {} not found in tracking, using current index {}", frameId, _currentIndex);
            frameIndex = _currentIndex;
        }
    }
    else
    {
        frameIndex = fgOutput->GetIndexWillBeDispatched();

        if (fgOutput->HasResource(type.value(), frameIndex))
            frameIndex = fgOutput->GetIndex();
    }

    // Vulkan resources come with their size
    const bool isVulkan = state.currentFG == nullptr;
    auto d3dRes = (ID3D12Resource*) tag.resource->native;
    D3D12_RESOURCE_DESC desc {};

    if (!isVulkan)
        desc = d3dRes->GetDesc();

    uint64_t width = tag.extent ? tag.extent.width : (isVulkan ? tag.resource->width : desc.Width);
    uint32_t height = tag.extent ? tag.extent.height : (isVulkan ? tag.resource->height : desc.Height);

    if (type == FG_ResourceType::Velocity)
    {
        // Track locally for dispatch logic
        mvsWidth = width;
        mvsHeight = height;
    }
    else if (type == FG_ResourceType::HudlessColor)
    {
        fgOutput->SetInterpolationRect(width, height);
    }
    else if (type == FG_ResourceType::UIColor)
    {
        // Fallback size logic
        UINT64 rectWidth = 0;
        UINT rectHeight = 0;
        fgOutput->GetInterpolationRect(rectWidth, rectHeight, _currentIndex);

        if (rectWidth == 0)
            fgOutput->SetInterpolationRect(width, height);
    }

    if (isVulkan)
    {
        VkFGResource res {};
        res.type = type.value();
        res.image = (VkImage) tag.resource->native;
        res.view = (VkImageView) tag.resource->view;
        res.format = (VkFormat) tag.resource->nativeFormat;
        res.layout = (VkImageLayout) tag.resource->state;
        res.imageWidth = tag.resource->width;
        res.imageHeight = tag.resource->height;
        res.width = (uint32_t) width;
        res.height = height;
        res.cmdBuffer = (VkCommandBuffer) cmdBuffer;
        res.validity = validity;
        res.frameIndex = frameIndex;

        state.currentVkFG->SetResource(&res);
    }
    else
    {
        Dx12Resource res {};
        res.nativeGameHudless=type==FG_ResourceType::HudlessColor && nativeFrameMatched &&
            tag.lifecycle==sl::eValidUntilPresent && validity==FG_ResourceValidity::UntilPresent;
        if(res.nativeGameHudless){
            const auto source=DlssNr::LegacyFrame::SwapchainSource(state.currentFGSwapchain);
            res.nativeHudlessFrame=frameId;res.nativeHudlessSource=source.identity;res.nativeHudlessGeneration=source.generation;
            res.nativeGameHudless=source.identity && source.generation;
        }
        res.type = type.value();
        res.resource = d3dRes;
        res.cmdList = (ID3D12GraphicsCommandList*) cmdBuffer; // Critical for eOnlyValidNow
        res.width = width;
        res.height = height;
        res.state = (D3D12_RESOURCE_STATES) tag.resource->state;
        res.validity = validity;
        res.frameIndex = frameIndex;

        state.currentFG->SetResource(&res);
    }

    return true;
}

bool Sl_Inputs::dispatchFG()
{
    LOG_FUNC();
    return true;
}

void Sl_Inputs::markPresent(uint64_t frameId)
{
    std::scoped_lock lock(_frameBoundaryMutex);
    LOG_TRACE("frameId: {}", frameId);
    _isFrameFinished = true;
    _lastPresentFrameId = static_cast<uint32_t>(frameId);

    if (auto fg = State::Instance().CurrentFG(); fg != nullptr)
        fg->SetFrameCount(frameId);
}

// Exact SL2/native-D3D12 input. Legacy paths above retain their separate behavior.
#include "StreamlineXeFGFrame.h"
#include <framegen/xefg/XeFG_Dx12.h>

struct Sl_Inputs::ModernState
{
    std::mutex mutex;
    slxefg::SlFrameTable<BUFFER_COUNT> table;
    struct Payload {
        std::optional<xefg::FrameKey> bound;
        std::optional<sl::Constants> constants;
        std::array<Microsoft::WRL::ComPtr<ID3D12Resource>,4> owners;
    };
    std::array<Payload,BUFFER_COUNT> payload;
    std::vector<std::pair<uint32_t,bool>> options;
    uintptr_t owner=0;
    uint64_t epoch=0, nativeIdentity=0, nativeGeneration=0, sourceEpoch=0, sdkGeneration=0;
    slxefg::InputRoute route;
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

    bool Sync(XeFG_Dx12* fg,bool exactCall=false)
    {
        const auto source=fg->QualifyPresentSource(State::Instance().currentFGSwapchain);
        const auto native=DlssNr::LegacyFrame::SwapchainSource(State::Instance().currentFGSwapchain);
        const auto sdk=fg->SdkContextGeneration();
        if(!source || !native.identity || !native.generation || !sdk)return false;
        bool changed=false;
        {
            std::lock_guard lock(mutex);
            if(legacyInFlight)return false; // A legacy SDK call must finish before its ID watermark can authorize promotion.
            const bool preservePending=exactCall || (!sdkGeneration && route.HasExact());
            const bool newContext=sdkGeneration!=sdk;
            changed=newContext || owner!=source.owner || epoch!=source.epoch || nativeIdentity!=native.identity || nativeGeneration!=native.generation;
            if(changed){owner=source.owner;epoch=source.epoch;nativeIdentity=native.identity;nativeGeneration=native.generation;
                legacyObserved=false;
                if(newContext){sdkGeneration=sdk;table.Reset(++sourceEpoch);route={};if(preservePending)route.ObserveExact();
                    for(auto [v,on]:options)table.SelectViewport(v,on);}
                else table.ResetSource(++sourceEpoch);
            }
        }
        if(changed)payload={}; // COM releases occur outside metadata lock, under existing FG ownership.
        return true;
    }
    void Reject(std::optional<uint32_t> token)
    {
        std::lock_guard lock(mutex);
        if(auto* r=table.Current();r && (!token || r->key.frameToken==token))r->poisoned=true;
    }
    std::optional<slxefg::SlFrameRecord> Open(XeFG_Dx12* fg,uint32_t viewport,std::optional<uint32_t> token)
    {
        if(!Sync(fg,token.has_value()))return {};
        {
            std::lock_guard lock(mutex);
            if(!token)return table.Global(viewport);
            if(!route.Exact(*token,fg->UsedSdkIdWatermark()))return {};
            if(!table.CanOpen(viewport,*token))return {};
            if(auto* r=table.Current();r && r->key.frameToken==token)return *r;
        }
        const auto used=fg->UsedSdkIdWatermark();
        if(!used || (*token && *token<=*used) || fg->FrameCount()==UINT64_MAX)return {};
        const auto serial=fg->StartNewFrame();
        const auto bound=*token ? fg->BindSourceFrame(serial,*token) : std::nullopt;
        const auto index=serial%BUFFER_COUNT;
        fg->SetInterpolationRect(0,0,index);fg->SetInterpolationPos(0,0,index);
        payload[index]={};payload[index].bound=bound;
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
    const bool accepted = reportResource(tag, list, 0);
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
    const bool valid=reversed && jittered && highRes && fg->MatchesStreamlineConventions(*reversed,*jittered,*highRes) &&
        data.orthographicProjection==sl::Boolean::eFalse && data.reset!=sl::Boolean::eInvalid;
    // Camera recovery must use the resolved convention as well, including explicit unknown-value fallback.
    if(reversed)data.depthInverted=*reversed?sl::Boolean::eTrue:sl::Boolean::eFalse;
    if(jittered)data.motionVectorsJittered=*jittered?sl::Boolean::eTrue:sl::Boolean::eFalse;
    if(highRes)data.motionVectorsDilated=*highRes?sl::Boolean::eTrue:sl::Boolean::eFalse;
    _modern->payload[record->ringIndex].constants=data;
    {std::lock_guard lock(_modern->mutex);_modern->table.ConstantsFor(record->key,{valid,data.mvecScale.x,data.mvecScale.y});}
    FG_Constants constants{};
    if(reversed.value_or(false))constants.flags|=FG_Flags::InvertedDepth;
    if(jittered.value_or(false))constants.flags|=FG_Flags::JitteredMVs;
    if(highRes.value_or(false))constants.flags|=FG_Flags::DisplayResolutionMVs;
    if(config->FGAsync.value_or_default())constants.flags|=FG_Flags::Async;
    if(data.cameraFar==0 && data.cameraNear!=0)constants.flags|=FG_Flags::InfiniteDepth;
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
            record = *_modern->table.Current();
    }
    if(!record)return false;
    if(tag.type==sl::kBufferTypeBackbuffer){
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
    if(!tag.resource || !tag.resource->native){const bool ok=publish();if(ok)payload.owners[*type].Reset();return ok;}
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
       !ModernFormat(*type,desc.Format) || !slxefg::ValidRect(rect,desc.Width,desc.Height)){publish();return false;}
    auto* config=Config::Instance();
    if((*type==2 && config->FGDisableHudless.value_or_default()) || (*type==3 && config->FGDisableUI.value_or_default()))return false;
    resource.identity=reinterpret_cast<uintptr_t>(native);resource.rect=rect;resource.state=tag.resource->state;
    const bool forcedNow=(*type==0 && config->FGDepthValidNow.value_or_default()) ||
        (*type==1 && config->FGVelocityValidNow.value_or_default()) || (*type==2 && config->FGHudlessValidNow.value_or_default());
    resource.presentLifetime=tag.lifecycle==sl::eValidUntilPresent && !forcedNow;
    if(tag.lifecycle!=sl::eValidUntilPresent && tag.lifecycle!=sl::eOnlyValidNow && tag.lifecycle!=sl::eValidUntilEvaluate){resource={};publish();return false;}
    if(resource.presentLifetime){
        Microsoft::WRL::ComPtr<ID3D12Resource> retained=native;
        if(!publish())return false;
        payload.owners[*type]=std::move(retained);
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

    if(*type==2){fg->SetInterpolationRect(rect.width,rect.height,record->ringIndex);fg->SetInterpolationPos(rect.left,rect.top,record->ringIndex);}
    resource.recording->sourceEpoch=record->key.sourceEpoch;resource.recording->sdkId=*record->key.frameToken;
    if(record->resources[*type].sdkTagged){resource.sdkTagged=true;const bool same=publish();return same && *type>=2;}
    Dx12Resource input{};input.type=ModernFGType(*type);input.resource=native;input.cmdList=static_cast<ID3D12GraphicsCommandList*>(list);
    input.frameIndex=record->ringIndex;input.left=rect.left;input.top=rect.top;input.width=rect.width;input.height=rect.height;
    input.state=static_cast<D3D12_RESOURCE_STATES>(resource.state);input.validity=FG_ResourceValidity::ValidNow;
    // No raw list pointer is retained by this adapter. The SDK ONLY_NOW copy is recorded in this callback.
    if(!slxefg::TagOnlyNow(*resource.recording,slxefg::Recordings(),[&]{return fg->SetResourceForFrame(*payload.bound,&input);})){_modern->Reject(token);return false;}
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
    auto* record = _modern->table.Current();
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

bool Sl_Inputs::modernPresent(XeFG_Dx12* fg)
{
    if(!fg)return false;
    if(_modern->BeginLegacy(true)){
        _modern->Diagnose("legacy compatibility: no exact input contract yet");
        return _modern->RunLegacy([&]{return fg->Present();});
    }
    if(!Config::Instance()->FGUseMutexForSwapchain.value_or_default() || fg->Mutex.getOwner()!=2){
        _modern->Diagnose("real-only: no FG ownership transaction");return false;
    }
    if(!_modern->Sync(fg))return false;
    std::optional<slxefg::SlFrameRecord> record;
    {std::lock_guard lock(_modern->mutex);record=_modern->table.TakePresent();}
    if(!record){_modern->Diagnose("real-only: missing exact PCL/constants/resource record");return false;}
    auto& payload=_modern->payload[record->ringIndex];
    if(!payload.bound || !payload.constants)return false;
    const auto index=record->ringIndex;
    auto data=*payload.constants;
    // Keep the existing UE convention and projection recovery for other engines.
    if(engineType!=sl::EngineType::eUnreal && data.cameraViewToClip[1].y!=0 && data.cameraViewToClip[2].w!=0){
        const auto& m=data.cameraViewToClip;const double c=m[2].z,d=m[3].z,e=m[2].w;
        const float nearPlane=static_cast<float>(c==0?0:(e<0?d/c:-d/c));
        const float farPlane=static_cast<float>(e<0?d/(c+1):-d/(c-1));
        if(nearPlane>=0 && farPlane>=0){data.cameraNear=nearPlane;data.cameraFar=farPlane;
            if(data.depthInverted==sl::Boolean::eTrue)std::swap(data.cameraNear,data.cameraFar);
            data.cameraFOV=static_cast<float>(2.0*std::atan(1.0/m[1].y));}
    }
    const bool infinite=data.cameraFar==0 && data.cameraNear>0;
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
    // Validate the complete snapshot before committing any deferred SDK tag.
    for(size_t type=0;type<4;++type){const auto& r=record->resources[type];if(!r.identity)continue;
        if(type>=2 && (!output || r.rect!=*output))return false;
        if(!r.presentLifetime && (!r.sdkTagged || !r.recording || r.recording->sourceEpoch!=record->key.sourceEpoch || r.recording->sdkId!=*record->key.frameToken || !slxefg::Recordings().Submitted(*r.recording,reinterpret_cast<uintptr_t>(fg->GetCommandQueue()))))return false;
    }
    fg->SetCameraValues(data.cameraNear,data.cameraFar,data.cameraFOV,data.cameraAspectRatio,0,index);
    fg->SetCameraData(reinterpret_cast<float*>(&data.cameraPos),reinterpret_cast<float*>(&data.cameraUp),reinterpret_cast<float*>(&data.cameraRight),reinterpret_cast<float*>(&data.cameraFwd),index);
    fg->SetJitter(data.jitterOffset.x,data.jitterOffset.y,index);
    fg->SetMVScale(data.mvecScale.x*record->resources[1].rect.width,data.mvecScale.y*record->resources[1].rect.height,index);
    fg->SetReset(data.reset==sl::Boolean::eTrue,index);fg->SetFrameTimeDelta(State::Instance().lastFGFrameTime,index);
    auto current=[&]{
        const auto owner=fg->QualifyPresentSource(State::Instance().currentFGSwapchain);
        const auto native=DlssNr::LegacyFrame::SwapchainSource(State::Instance().currentFGSwapchain);
        std::lock_guard lock(_modern->mutex);
        return owner && owner.owner==_modern->owner && owner.epoch==_modern->epoch &&
            native.identity==_modern->nativeIdentity && native.generation==_modern->nativeGeneration &&
            _modern->table.SnapshotCurrent(record->key);
    };
    if(!current())return false;
    bool accepted=true;
    for(size_t type=0;type<4;++type){const auto& r=record->resources[type];if(!r.identity || !r.presentLifetime)continue;
        Dx12Resource input{};input.type=ModernFGType(type);input.resource=payload.owners[type].Get();input.frameIndex=index;
        input.left=r.rect.left;input.top=r.rect.top;input.width=r.rect.width;input.height=r.rect.height;
        input.state=static_cast<D3D12_RESOURCE_STATES>(r.state);input.validity=FG_ResourceValidity::UntilPresent;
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
    _modern->Diagnose(prepared?"modern exact source prepared":"real-only: exact SDK admission rejected");
    return prepared;
}
