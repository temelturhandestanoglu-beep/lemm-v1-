#include "pch.h"
#include <framegen/nvngx/DanielRuntimeGpu.h>

#include "DLSSG_Common.h"
#include "DLSSGStateQuery103.h"
#include <framegen/CameraPose.h>
#include <framegen/nvngx/DanielEvaluationHealth.h>
#include <framegen/nvngx/DanielRuntime.h>

#include <hooks/Reflex_Hooks.h>
#include <dlssnr/amd/AmdBridge.h>

#include <magic_enum.hpp>

#include <DirectXMath.h>

using namespace DirectX;

feature_version DLSSG_Common::Version()
{
    if (StreamlineProxy::LoadStreamline())
        return StreamlineProxy::Version();

    return { 0, 0, 0 };
}

void DLSSG_Common::Activate()
{
    LOG_DEBUG("");

    if (DanielInterpolationBlocked())
    {
        _isActive = false;
        _waitingNewFrameData = false;
        return;
    }
    if (!_isActive)
    {
        UpdateTarget();
        _isActive = true;
    }
}

bool DLSSG_Common::DisableInterpolation(bool retainResources)
{
    // Deactivate has a void interface. Keep even its rejected/busy request until
    // a later public Present or options boundary actually applies it.
    _pendingDisable.fetch_or(retainResources ? 1u : 2u, std::memory_order_release);
    return ApplyOptions(DlssgOptions::Off(retainResources), false);
}

bool DLSSG_Common::ApplyOptions(const sl::DLSSGOptions& requested, bool gameMarkersReachStreamline, uint64_t dispatchEpoch,
                                const DlssgOptions::IdleShutdown* idleShutdown)
{
    bool idle = false;
    if (!_optionsBusy.compare_exchange_strong(idle, true, std::memory_order_acq_rel))
    {
        if (idleShutdown)
            _pendingDisable.fetch_or(2u, std::memory_order_release);
        return false;
    }
    struct ReleaseGate
    {
        std::atomic<bool>& busy;
        ~ReleaseGate() { busy.store(false, std::memory_order_release); }
    } release { _optionsBusy };

    auto options = requested;
    const bool requestedOn = requested.mode != sl::DLSSGMode::eOff;
    if (requestedOn && !_guideFormat.AllowsOn(dispatchEpoch, _danielOffConfirmed.load()))
        return false;

    const auto set = StreamlineProxy::DLSSGSetOptions();
    const auto setter = reinterpret_cast<std::uintptr_t>(set);
    const sl::ViewportHandle submittedViewport = _viewport;
    const auto viewportId = static_cast<std::uint32_t>(submittedViewport);
    if (idleShutdown)
    {
        const auto reflexSetter = reinterpret_cast<std::uintptr_t>(StreamlineProxy::ReflexSetOptions());
        const auto epoch = DlssgOptions::MutationClock::Snapshot();
        if (idleShutdown->allowReuse && epoch && !_pendingDisable.load(std::memory_order_acquire) &&
            _danielOptionsCache.MatchesIdle(idleShutdown->context, viewportId, setter, reflexSetter, *epoch))
            return true;
        // Register a full release on a miss, including when a retained Off is pending.
        _pendingDisable.fetch_or(2u, std::memory_order_release);
    }
    const auto pending = _pendingDisable.exchange(0, std::memory_order_acq_rel);
    if (pending || (requestedOn && DanielInterpolationBlocked()))
    {
        options.mode = sl::DLSSGMode::eOff;
        options.flags = (pending & 2u) ? sl::DLSSGFlags {} : sl::DLSSGFlags::eRetainResourcesWhenOff;
    }
    const bool off = options.mode == sl::DLSSGMode::eOff;
    // D3D12's override keeps native admission closed for this whole transaction.
    // A request can become Off only here, after consuming a concurrent disable.
    // Preserve that request until the admitted native reader returns. Vulkan
    // never registers NativeUse and keeps its existing options behavior.
    if ((off || _danielOffConfirmed.load(std::memory_order_acquire)) && _guideFormat.NativeInUse())
    {
        if (off)
            _pendingDisable.fetch_or(pending ? pending :
                (options.flags & sl::DLSSGFlags::eRetainResourcesWhenOff ? 1u : 2u), std::memory_order_release);
        return false;
    }
    // Invalidate before every setter, including failed calls. A previous eOff
    // receipt must never authorize a late eOn or an overlapping native Present.
    _danielOffConfirmed.store(false, std::memory_order_release);
    const auto activeProvider = [] {
        const auto& state = State::Instance();
        return DlssgOptions::IdentifyProvider(state.activeFgNvngx == FGNvngxReplacement::Daniel,
                                             state.activeFgNvngx == FGNvngxReplacement::Custom,
                                             state.activeFgNvngxCustom);
    };
    const auto provider = activeProvider();
    const bool cacheEligible = requestedOn && !off && !pending &&
                               provider != DlssgOptions::ProviderIdentity::Uncached &&
                               State::Instance().activeFgOutput == FGOutput::DLSSG &&
                               DlssgOptions::DanielCache::Known(options);
    auto receipt = DlssgOptions::MutationClock::Snapshot();
    const bool reused = cacheEligible && set && receipt &&
                        _danielOptionsCache.Matches(options, viewportId, setter, *receipt, provider);
    // A failed/partial call must never leave an older successful setting usable.
    _danielOptionsCache.Clear();
    bool applied = reused;
    std::optional<DlssgOptions::MutationClock::Mutation> mutation;
    if (idleShutdown || (!reused && set))
        mutation.emplace();
    if (!reused && set)
    {
        const auto result = set(submittedViewport, options);
        if (!idleShutdown)
            receipt = mutation->Finish();
        applied = result == sl::Result::eOk;
        if (!applied)
            LOG_ERROR("Couldn't set DLSSG options, error: {}", magic_enum::enum_name(result));
    }

    // Reflex is global and can be changed by the game/other code. Do NOT cache it.
    sl::ReflexOptions reflex {};
    reflex.mode = off ? sl::ReflexMode::eOff : sl::ReflexMode::eLowLatency;
    reflex.useMarkersToOptimize = !off && gameMarkersReachStreamline && ReflexHooks::gameIsSendingMarkers();
    ScopedOptiScalerReflex optiScalerCall {};
    const auto setReflex = StreamlineProxy::ReflexSetOptions();
    bool reflexApplied = false;
    if (setReflex)
    {
        const auto result = setReflex(reflex);
        reflexApplied = result == sl::Result::eOk;
        if (!reflexApplied)
            LOG_ERROR("Couldn't set Reflex options, error: {}", magic_enum::enum_name(result));
    }

    // An actual idle shutdown replaces Deactivate's SDK transaction. Keep
    // foreign Present admission closed through both setters, including callbacks.
    if (idleShutdown)
        receipt = mutation->Finish();

    if (off)
    {
        if (applied)
        {
            // A callback may repeat the same request while the setter is busy.
            // This successful off already satisfies it; retain cannot satisfy
            // a concurrent request to release the allocations.
            const unsigned satisfied = options.flags & sl::DLSSGFlags::eRetainResourcesWhenOff ? 1u : 3u;
            _pendingDisable.fetch_and(~satisfied, std::memory_order_acq_rel);
        }
        else
            _pendingDisable.fetch_or(pending ? pending :
                (options.flags & sl::DLSSGFlags::eRetainResourcesWhenOff ? 1u : 2u), std::memory_order_release);
        _danielOffConfirmed.store(applied, std::memory_order_release);
    }
    else if (_guideFormat.Epoch() != dispatchEpoch)
        _pendingDisable.fetch_or(2u, std::memory_order_release);
    else if (DanielInterpolationBlocked())
        _pendingDisable.fetch_or(1u, std::memory_order_release);

    // A nested/concurrent disable remains pending, including a stronger release
    // request arriving during a retained eOff. No caller may report it completed.
    const bool completed = applied && (!requestedOn || reflexApplied) && requestedOn != off &&
                           _pendingDisable.load(std::memory_order_acquire) == 0 &&
                           (!requestedOn || (!DanielInterpolationBlocked() && _guideFormat.Epoch() == dispatchEpoch));
    // DLSSG alone can authorize releasing copies. Only a full, unambiguous
    // acknowledgement from both setters can end this owner's idle polling.
    if (idleShutdown && completed && reflexApplied && receipt && DlssgOptions::MutationClock::IsCurrent(*receipt))
        _danielOptionsCache.RememberIdle(idleShutdown->context, viewportId, setter,
                                         reinterpret_cast<std::uintptr_t>(setReflex), *receipt);
    if (cacheEligible)
    {
        // Recheck after callbacks, including the uncached Reflex call. A late
        // mutation cannot bless an obsolete receipt, provider or viewport.
        const bool current = completed && receipt && DlssgOptions::MutationClock::IsCurrent(*receipt) &&
                             activeProvider() == provider &&
                             State::Instance().activeFgOutput == FGOutput::DLSSG &&
                             static_cast<std::uint32_t>(_viewport) == viewportId;
        if (current)
            _danielOptionsCache.Remember(options, viewportId, setter, *receipt, provider);
        else if (reused)
            return false;
        // A real SDK call may reenter an observed native hook. An ambiguous
        // epoch makes it uncacheable, NOT a new SDK failure. Preserve its result;
        // the next request will call the SDK again. A cache hit has no such
        // fresh SDK result and must reject invalidation observed during Reflex.
    }
    // Publish only an acknowledged on transaction, while the setter gate still
    // belongs to this call. A rejected request must not replace the last
    // accepted multiplier, and a returning older caller must not overwrite a
    // newer caller's count after the gate has been released.
    if (completed && requestedOn && _framesToInterpolate != static_cast<int>(options.numFramesToGenerate))
    {
        LOG_INFO("Interpolation count changed {} -> {}", _framesToInterpolate, options.numFramesToGenerate);
        _framesToInterpolate = static_cast<int>(options.numFramesToGenerate);
    }
    return completed;
}

void DLSSG_Common::Deactivate()
{
    DlssgOptions::MutationClock::Mutation contextMutation;
    _presentedRate.Reset();
    ClearTemporalCamera();
    LOG_DEBUG("");
    if (_isActive)
    {
        if (DanielInterpolationBlocked())
            DLSSG_Common::PrepareDanielPresentation(); // Internal continuation of the checked D3D12 deactivation.
        else
            DisableInterpolation(false);
        _isActive = false;
    }
}

void DLSSG_Common::PauseAfterError()
{
    State::Instance().fgChanged = true;
    UpdateTarget();
    Deactivate();
}

void DLSSG_Common::QueryState()
{
    DlssgOptions::MutationClock::Mutation contextMutation;
    _presentedRate.Reset();
    sl::DLSSGState dlssgState {};
    sl::DLSSGOptions dlssgOptions {};
    DLSSGStateQuery103 query;
    const auto get = StreamlineProxy::DLSSGGetState();
    if (query && get && get(_viewport, dlssgState, &dlssgOptions) == sl::Result::eOk)
    {
        State::Instance().dlssgMfgMax = dlssgState.numFramesToGenerateMax;
        _maxInterpolationCount = dlssgState.numFramesToGenerateMax;
        LOG_INFO("Max supported interpolations: {}", dlssgState.numFramesToGenerateMax);

        _supportsDMFG = dlssgState.bIsDynamicMFGSupported == sl::Boolean::eTrue;
    }
}

bool DLSSG_Common::DanielInterpolationBlocked() const
{
    return State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel &&
           DanielEvaluationHealth::FirstFailure().has_value();
}

bool DLSSG_Common::DanielPresentSafe() const
{
    return !_optionsBusy.load(std::memory_order_acquire) &&
           _pendingDisable.load(std::memory_order_acquire) == 0 &&
           (!DanielInterpolationBlocked() || _danielOffConfirmed.load(std::memory_order_acquire));
}

bool DLSSG_Common::CanObservePresentedRate() const
{
    return State::Instance().activeFgNvngx != FGNvngxReplacement::Daniel ||
           (DanielEvaluationHealth::HasAcceptedEvaluation() && DanielRuntime::Gpu::HasCompletedOutput());
}

bool DLSSG_Common::PrepareDanielPresentation()
{
    if (!DanielInterpolationBlocked())
        return _pendingDisable.load(std::memory_order_acquire) ? DisableInterpolation(true) :
               !_optionsBusy.load(std::memory_order_acquire);
    _isActive = false;
    _waitingNewFrameData = false;
    State::Instance().dlssgDetectedInterpolationCount = 0;
    _presentedRate.Reset();
    if (DanielPresentSafe())
        return true;
    // The native Evaluate worker only publishes the failure. Calling Streamline
    // from that worker while holding its NGX/provider locks can deadlock.
    // Keep the feature resources alive for work already submitted by Streamline.
    const bool disabled = DisableInterpolation(true);
    const auto failure = DanielEvaluationHealth::FirstFailure().value();
    DanielRuntime::SetProviderStatus(disabled ?
        std::format("Kare üretimi durduruldu (0x{:08X}); yalnız gerçek kare sunumu açık. Yeniden denemek için oyunu yeniden başlatın.",
                    static_cast<unsigned>(failure)) :
        std::format("Kare üretimi kapatılamadı (0x{:08X}); gerçek kareye dönüş doğrulanamadı, sunum ertelendi. Oyunu yeniden başlatın.",
                    static_cast<unsigned>(failure)));
    return disabled;
}

void DLSSG_Common::ObservePresent(bool succeeded,PresentedRate::PresentScope* present,bool measureRate)
{
    const auto presentId = present ? present->Id() : 0;
    const bool inputQuery = NeedsInputPresent103(presentId);
    if (!succeeded || !_isActive || IsPaused() || !CanObservePresentedRate() || (!inputQuery && !measureRate))
    {
        EndInputPresent103(presentId, false);
        _presentedRate.Reset();
        return;
    }

    // Only the owner of this D3D12 Streamline swapchain calls here, after Present.
    // UI, trace and this report share the result; none performs a second query.
    const double now=Util::MillisecondsNow();
    int apiResult=-1;
    std::uint32_t status=0,groupCount=0;
    PresentedRate::Observation sample;
    const bool observed=_presentedRate.Observe(now, [&]() -> std::optional<std::uint32_t> {
        sl::DLSSGState state {};
        DLSSGStateQuery103 query;
        const auto get = StreamlineProxy::DLSSGGetState();
        if (!query || !get)
            return std::nullopt;
        const auto result=get(_viewport,state,nullptr);
        apiResult=static_cast<int>(result);
        status=static_cast<std::uint32_t>(state.status);
        groupCount=state.numFramesActuallyPresented;
        if (result==sl::Result::eOk && state.status==sl::DLSSGStatus::eOk)
            CaptureInputPresent103(presentId, state);
        if (result!=sl::Result::eOk || state.status!=sl::DLSSGStatus::eOk || !CanObservePresentedRate())
            return std::nullopt;
        return state.numFramesActuallyPresented;
    },&sample,present,inputQuery);
    // Observe rechecks overlap and epoch after the SDK returns. A valid private
    // fence is assigned only to the exact snapshot frozen before this Present.
    EndInputPresent103(presentId, observed && CanObservePresentedRate());
    // Logging can reenter or overlap a later Present after this query finished.
    // Retire the interval first; the receipt already owns its report reservation.
    if(present)present->End();
    // A native Evaluate worker can publish a failure while the SDK query is
    // running. Never turn that stale successful group into a new Ready report.
    if (!measureRate || !CanObservePresentedRate())
    {
        _presentedRate.Reset();
        return;
    }
    if (observed && sample.reportDue)
    {
        LOG_INFO("DLSSG-PRESENT-163 owner={:x} api={} status={} group={} samples={} frames={} "
                 "spanMs={:.3f} sdkFps={:.3f} reason={} counter=per-present-groups",
                 reinterpret_cast<std::uintptr_t>(this),apiResult,status,groupCount,
                 sample.windowPresents,sample.windowFrames,sample.windowMs,sample.fps.value_or(-1),
                 PresentedRate::ReasonName(sample.reason));
    }
}

void DLSSG_Common::SetOptions(bool gameMarkersReachStreamline)
{
    TrySetOptions(gameMarkersReachStreamline);
}

bool DLSSG_Common::TrySetOptions(bool gameMarkersReachStreamline, uint64_t dispatchEpoch)
{
    if (DanielInterpolationBlocked())
    {
        PrepareDanielPresentation();
        return false; // A successful fallback off cannot acknowledge an on request.
    }
    auto config = Config::Instance();

    if (config->FGDLSSGInterpolationCount.value_or_default() > _maxInterpolationCount)
    {
        config->FGDLSSGInterpolationCount = _maxInterpolationCount;
        LOG_WARN("Requested interpolation count is higher than max supported, setting to max: {}",
                 _maxInterpolationCount);
    }

    const int targetCount =
        std::clamp(config->FGInterpolationCount(config->FGDLSSGInterpolationCount.value_or_default()), 1,
                   std::max(_maxInterpolationCount, 1));

    sl::DLSSGOptions options {};
    options.mode = sl::DLSSGMode::eOn;
    options.numFramesToGenerate = targetCount;
    options.queueParallelismMode = sl::DLSSGQueueParallelismMode::eBlockPresentingClientQueue;

    if (config->FGDLSSGForceDMFG.value_or_default())
    {
        if (_supportsDMFG)
        {
            options.mode = sl::DLSSGMode::eDynamic;
            options.dynamicTargetFrameRate = config->FGDLSSGFramerateTargetDMFG.value_or_default();
        }
        else
        {
            static bool reported = false;
            if (!reported)
            {
                reported = true;
                LOG_WARN("Dynamic MFG asked for, but {}: fixed multiplier instead",
                         "Streamline reports it unsupported");
            }
        }
    }

    return ApplyOptions(options, gameMarkersReachStreamline, dispatchEpoch);
}

void DLSSG_Common::ClearTemporalCamera()
{
    std::lock_guard lock(_temporalMutex);
    _temporalFrames = {};
}

bool DLSSG_Common::ResolveTemporalCamera(int index, uint64_t frame, sl::Constants& constants)
{
    std::lock_guard lock(_temporalMutex);
    const auto& slot = _temporalFrames[index];
    if (State::Instance().activeFgInput != FGInput::DLSSG || slot.stamp != frame)
        return false;

    // Native Streamline scales are already normalized, including after a resize.
    TemporalCamera::ResolveMotionScale(slot, frame, true, constants.mvecScale.x, constants.mvecScale.y);
    const auto supplied = [](sl::Boolean flag) { return flag == sl::eTrue || flag == sl::eFalse; };
    const bool sceneCut = supplied(slot.reset) ? slot.reset == sl::eTrue : _reset[index] != 0;
    if (supplied(slot.reset))
        constants.reset = Config::Instance()->FGSkipReset.value_or_default() ? sl::eFalse : slot.reset;
    TemporalCamera::Resolve(slot, frame, sceneCut, true, constants.clipToPrevClip, constants.prevClipToClip);
    if (supplied(slot.jittered))
        constants.motionVectorsJittered = slot.jittered;
    if (supplied(slot.dilated))
        constants.motionVectorsDilated = slot.dilated;
    if (supplied(slot.cameraMotionIncluded))
    {
        constants.cameraMotionIncluded = slot.cameraMotionIncluded;
        if (slot.cameraMotionIncluded == sl::eFalse)
            constants.motionVectorsInvalidValue = slot.invalidMotionValue;
    }
    if (supplied(slot.motionVectors3D))
        constants.motionVectors3D = slot.motionVectors3D;

    if (!slot.projectionValid)
        return false;

    constants.cameraViewToClip = std::bit_cast<sl::float4x4>(slot.viewToClip);
    constants.clipToCameraView = std::bit_cast<sl::float4x4>(slot.clipToView);
    if (supplied(slot.orthographic))
        constants.orthographicProjection = slot.orthographic;
    if (supplied(slot.depthInverted))
        constants.depthInverted = slot.depthInverted;
    return true;
}

bool DLSSG_Common::SetConstants(int fIndex, uint64_t frameId, uint32_t mvWidth, uint32_t mvHeight,
                                sl::FrameToken*& frameToken)
{
    sl::Constants constData = {};

    // Streamline wants near < far, the upscaler input has them swapped for inverted depth like FFX wants
    float cameraNear = std::min(_cameraNear[fIndex], _cameraFar[fIndex]);
    float cameraFar = std::max(_cameraNear[fIndex], _cameraFar[fIndex]);

    const bool infiniteDepth = IsInfiniteDepth();
    if (infiniteDepth)
    {
        // FFX may encode the unbounded plane as zero, including in swapped order.
        if (cameraNear == 0.0f)
            cameraNear = cameraFar;
        cameraFar = std::numeric_limits<float>::infinity();
    }

    const bool hasPose = CameraPose::Usable(_cameraPosition[fIndex], _cameraRight[fIndex],
                                             _cameraUp[fIndex], _cameraForward[fIndex]);
    if (hasPose)
    {
        constData.cameraPos.x = _cameraPosition[fIndex][0];
        constData.cameraPos.y = _cameraPosition[fIndex][1];
        constData.cameraPos.z = _cameraPosition[fIndex][2];

        constData.cameraUp.x = _cameraUp[fIndex][0];
        constData.cameraUp.y = _cameraUp[fIndex][1];
        constData.cameraUp.z = _cameraUp[fIndex][2];

        constData.cameraFwd.x = _cameraForward[fIndex][0];
        constData.cameraFwd.y = _cameraForward[fIndex][1];
        constData.cameraFwd.z = _cameraForward[fIndex][2];

        constData.cameraRight.x = _cameraRight[fIndex][0];
        constData.cameraRight.y = _cameraRight[fIndex][1];
        constData.cameraRight.z = _cameraRight[fIndex][2];
    }
    else
    {
        constData.cameraPos = { 0.0f, 0.0f, 0.0f };
        constData.cameraUp = { 0.0f, 0.0f, 1.0f };
        constData.cameraRight = { 0.0f, 1.0f, 0.0f };
        constData.cameraFwd = { 1.0f, 0.0f, 0.0f };
    }

    // Retain the neutral lens and temporal fallback used at the origin. A matching
    // game-provided temporal pair can still replace it in ResolveTemporalCamera.
    if (!hasPose || (_cameraPosition[fIndex][0] == 0.f && _cameraPosition[fIndex][1] == 0.f &&
                     _cameraPosition[fIndex][2] == 0.f))
    {
        constData.cameraPinholeOffset = { 0.0f, 0.0f };

        auto prev = XMMatrixIdentity();

        XMFLOAT4X4 temp;
        XMStoreFloat4x4(&temp, prev);
        memcpy(&constData.clipToLensClip, &temp, sizeof(sl::float4x4));
        memcpy(&constData.clipToPrevClip, &temp, sizeof(sl::float4x4));
        memcpy(&constData.prevClipToClip, &temp, sizeof(sl::float4x4));
    }

    constData.jitterOffset.x = _jitterX[fIndex];
    constData.jitterOffset.y = _jitterY[fIndex];

    constData.mvecScale.x = _mvScaleX[fIndex] / (float) mvWidth;
    constData.mvecScale.y = _mvScaleY[fIndex] / (float) mvHeight;

    if (!Config::Instance()->FGSkipReset.value_or_default())
        constData.reset = _reset[fIndex] != 0 ? sl::Boolean::eTrue : sl::Boolean::eFalse;
    else
        constData.reset = sl::Boolean::eFalse;

    constData.depthInverted = IsInvertedDepth() ? sl::Boolean::eTrue : sl::Boolean::eFalse;
    constData.cameraMotionIncluded = sl::Boolean::eTrue;
    constData.motionVectors3D = sl::Boolean::eFalse;
    constData.orthographicProjection = sl::Boolean::eFalse;
    constData.motionVectorsDilated = IsLowResMV() ? sl::Boolean::eFalse : sl::Boolean::eTrue;
    constData.motionVectorsJittered = IsJitteredMVs() ? sl::Boolean::eTrue : sl::Boolean::eFalse;

    if (!ResolveTemporalCamera(fIndex, frameId, constData))
    {
        XMMATRIX cameraViewToClip {};
        XMMATRIX clipToCameraView {};

        float vFov = _cameraVFov[fIndex];

        // XMMatrixPerspectiveFovRH will fail if input values are incorrect
        if (infiniteDepth)
        {
            // Limit of the right-handed DirectX projection as the far plane tends to infinity.
            const auto finite = [](float v) { return (std::bit_cast<uint32_t>(v) & 0x7f800000u) != 0x7f800000u; };
            const float aspect = _cameraAspectRatio[fIndex];
            if (!finite(cameraNear) || !(cameraNear > 0.0f) || !finite(aspect) || !(aspect > 0.0f) ||
                !finite(vFov) || !(vFov > 0.0f && vFov < 3.14159265f))
                return false;
            const float y = 1.0f / std::tan(vFov * 0.5f);
            const bool reversed = IsInvertedDepth();
            cameraViewToClip = XMMatrixSet(y / aspect, 0, 0, 0, 0, y, 0, 0, 0, 0,
                                           reversed ? 0.f : -1.f, -1, 0, 0,
                                           reversed ? cameraNear : -cameraNear, 0);
            clipToCameraView = XMMatrixInverse(nullptr, cameraViewToClip);
        }
        else if (cameraNear > 0.f && std::isfinite(cameraFar) && !XMScalarNearEqual(vFov, 0.0f, 0.00001f) &&
            !XMScalarNearEqual(_cameraAspectRatio[fIndex], 0.0f, 0.00001f))
        {
            if (XMScalarNearEqual(cameraNear, cameraFar, 0.00001f))
                cameraFar++;

            // A reverse-Z projection for inverted depth, like the game's. DLSSG replacements like Nukem's read near
            // and far back out of it, a regular one loses the far plane to float precision.
            auto projectionNear = IsInvertedDepth() ? cameraFar : cameraNear;
            auto projectionFar = IsInvertedDepth() ? cameraNear : cameraFar;

            cameraViewToClip =
                XMMatrixPerspectiveFovRH(vFov, _cameraAspectRatio[fIndex], projectionNear, projectionFar);
            clipToCameraView = XMMatrixInverse(nullptr, cameraViewToClip);
        }
        else
        {
            LOG_WARN("Can't calculate projectionMatrix");
        }

        // Convert to sl::float4x4 for Streamline
        XMFLOAT4X4 temp;
        XMStoreFloat4x4(&temp, cameraViewToClip);
        memcpy(&constData.cameraViewToClip, &temp, sizeof(sl::float4x4));
        XMStoreFloat4x4(&temp, clipToCameraView);
        memcpy(&constData.clipToCameraView, &temp, sizeof(sl::float4x4));
    }

    constData.cameraAspectRatio = _cameraAspectRatio[fIndex];
    constData.cameraFOV = _cameraVFov[fIndex];
    constData.cameraNear = cameraNear;
    constData.cameraFar = cameraFar;

    uint32_t slFrameId = static_cast<uint32_t>(frameId);
    auto tokenResult = StreamlineProxy::GetNewFrameToken()(frameToken, &slFrameId);
    if (tokenResult != sl::Result::eOk || frameToken == nullptr)
    {
        LOG_ERROR("GetNewFrameToken error: {} ({})", magic_enum::enum_name(tokenResult), (UINT) tokenResult);
        PauseAfterError();
        return false;
    }

    auto result = StreamlineProxy::SetConstants()(constData, *frameToken, _viewport);
    if (result != sl::Result::eOk)
    {
        LOG_ERROR("SetConstants error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        PauseAfterError();
        return false;
    }

    return true;
}
