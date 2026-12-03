#include "pch.h"

#include "DLSSG_Dx12.h"

#include <hudfix/Hudfix_Dx12.h>
#include <hudfix/Hudfix_Dx11.h>

#include <menu/menu_overlay_dx.h>
#include <resource_tracking/ResTrack_dx12.h>

#include <hooks/DxgiFactory_Hooks.h>
#include <hooks/Streamline_Hooks.h>
#include <telemetry/LemmylevniMeasure.h>
#include <dlssnr/amd/AmdBridge.h>

#include <utility>
#include <magic_enum.hpp>
#include <misc/QueueIdle.h>
#include <misc/GpuCopyRetirement103.h>

HWND DLSSG_Dx12::Hwnd() { return _hwnd; }

bool DLSSG_Dx12::CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue,
                                         DXGI_SWAP_CHAIN_DESC* desc, IDXGISwapChain** swapChain)
{
    if (StreamlineProxy::Module() == nullptr)
    {
        LOG_ERROR("Streamline proxy can't find sl.interposer.dll!");
        return false;
    }

    // Resources are tagged per frame: a Streamline without slSetTagForFrame (2.7.1 has none) left a null call in
    // SetResource.
    if (StreamlineProxy::SetTagForFrame() == nullptr)
    {
        LOG_ERROR("The Streamline in the streamline folder has no slSetTagForFrame: too old for the DLSSG output");
        return false;
    }

    if (!StreamlineProxy::IsD3D12Inited())
    {
        if (State::Instance().currentD3D12Device != nullptr &&
            !StreamlineProxy::InitWithD3D12(State::Instance().currentD3D12Device))
        {
            return false;
        }
    }

    _width = desc->BufferDesc.Width;
    _height = desc->BufferDesc.Height;

    // CheckForRealObject balances its QI reference and returns a borrowed pointer.
    IDXGIFactory* slFactory = nullptr;
    if (!Util::CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &slFactory))
    {
        StreamlineProxy::UpgradeInterface()((void**) &factory);
        DxgiFactoryHooks::HookToDLSSGFactory(factory);
    }

    StreamlineProxy::SetFeatureLoaded()(sl::kFeatureDLSS_G, true);

    desc->Flags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;

    if (State::Instance().gameQuirks & GameQuirk::DLSSGFrameLatencyWaitable)
        desc->Flags |= DXGI_SWAP_CHAIN_FLAG_FRAME_LATENCY_WAITABLE_OBJECT;

    auto result = S_FALSE;

    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
        result = factory->CreateSwapChain(cmdQueue, desc, swapChain);
    }

    if (result != S_OK)
    {
        LOG_ERROR("CreateSwapChain error: {:X}", (UINT) result);
        return false;
    }

    QueryState();

    _gameCommandQueue = cmdQueue;
    _swapChain = *swapChain;
    _hwnd = desc->OutputWindow;

    return true;
}

bool DLSSG_Dx12::CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                          DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                          IDXGISwapChain1** swapChain)
{
    if (StreamlineProxy::Module() == nullptr)
    {
        LOG_ERROR("Streamline proxy can't find sl.interposer.dll!");
        return false;
    }

    if (StreamlineProxy::SetTagForFrame() == nullptr)
    {
        LOG_ERROR("The Streamline in the streamline folder has no slSetTagForFrame: too old for the DLSSG output");
        return false;
    }

    if (!StreamlineProxy::IsD3D12Inited())
    {
        if (State::Instance().currentD3D12Device != nullptr &&
            !StreamlineProxy::InitWithD3D12(State::Instance().currentD3D12Device))
        {
            return false;
        }
    }

    _width = desc->Width;
    _height = desc->Height;

    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};

        // CheckForRealObject balances its QI reference and returns a borrowed pointer.
        IDXGIFactory* slFactory = nullptr;
        if (!Util::CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &slFactory))
        {
            StreamlineProxy::UpgradeInterface()((void**) &factory);
            DxgiFactoryHooks::HookToDLSSGFactory(factory);
        }

        IDXGIFactory2* factory2 = nullptr;
        if (factory->QueryInterface(IID_PPV_ARGS(&factory2)) != S_OK)
            return false;

        StreamlineProxy::SetFeatureLoaded()(sl::kFeatureDLSS_G, true);

        desc->Flags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;

        if (State::Instance().gameQuirks & GameQuirk::DLSSGFrameLatencyWaitable)
            desc->Flags |= DXGI_SWAP_CHAIN_FLAG_FRAME_LATENCY_WAITABLE_OBJECT;

        auto result = factory2->CreateSwapChainForHwnd(cmdQueue, hwnd, desc, pFullscreenDesc, nullptr, swapChain);

        factory2->Release();
        factory2 = nullptr;

        if (result != S_OK)
        {
            LOG_ERROR("CreateSwapChain error: {:X}", (UINT) result);
            return false;
        }
    }

    QueryState();

    _gameCommandQueue = cmdQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;

    return true;
}

void DLSSG_Dx12::CreateContext(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_DEBUG("");

    if (_device != nullptr)
        return;

    DlssgOptions::MutationClock::Mutation contextMutation;
    _device = device;
    CreateObjects(device);

    if (_isActive)
    {
        LOG_INFO("FG context recreated while active, pausing");
        State::Instance().fgChanged = true;
        UpdateTarget();
        Deactivate();
    }
}

void DLSSG_Dx12::DestroyFGContext()
{
    TryDestroyFGContext();
}

bool DLSSG_Dx12::TryDestroyFGContext()
{
    GuidePresentUpdate present(*this, false);
    if (!present || !present.NativeIdle())
        return false;
    DeactivateUnderLock();
    return TryReleaseObjects(false);
}

bool DLSSG_Dx12::Shutdown()
{
    GuidePresentUpdate present(*this, false);
    if (!present || !present.NativeIdle())
        return false;
    DeactivateUnderLock();
    if (!TryReleaseObjects(true))
        return false;

    if (State::Instance().isShuttingDown)
        StreamlineProxy::Shutdown()();

    return true;
}

bool DLSSG_Dx12::Dispatch(sl::FrameToken*& frameToken)
{
    _inputUses103.ClearPrepared();
    LOG_FUNC();

    if (DanielInterpolationBlocked())
    {
        PrepareDanielPresentation();
        return false;
    }

    const auto dispatchEpoch = _guideFormat.Epoch();
    if (dispatchEpoch & 1)
        return false;

    UINT64 willDispatchFrame = 0;
    auto fIndex = GetDispatchIndex(willDispatchFrame);
    if (fIndex < 0)
        return false;

    if (!IsActive() || IsPaused())
        return false;

    LOG_DEBUG("_frameCount: {}, willDispatchFrame: {}, fIndex: {}", _frameCount, willDispatchFrame, fIndex);

    if (!_resourceReady[fIndex].contains(FG_ResourceType::Depth) ||
        !_resourceReady[fIndex].at(FG_ResourceType::Depth) ||
        !_resourceReady[fIndex].contains(FG_ResourceType::Velocity) ||
        !_resourceReady[fIndex].at(FG_ResourceType::Velocity))
    {
        LOG_WARN("Depth or Velocity is not ready, skipping");
        return false;
    }

    // A warm recovery may only enable after this exact frame's accepted tags/constants.
    if (_guideHolding && willDispatchFrame != _frameCount)
        return false;
    if (!_guideHolding && !TrySetOptions(true, dispatchEpoch))
    {
        if (!_guideFormat.AllowsOn(dispatchEpoch, _danielOffConfirmed.load()))
            return false; // A retired Dispatch cannot pause its successor.
        // The SDK may have accepted DLSSG before Reflex failed. Use the same
        // checked off/error pause path as guide recovery before another Present.
        PauseAfterError();
        return false;
    }

    if (!_haveHudless.has_value())
    {
        _haveHudless = IsUsingHudless(fIndex);
    }

    if (!_noHudless[fIndex])
    {
        auto res = &_frameResources[fIndex][FG_ResourceType::HudlessColor];
        if (res->validity != FG_ResourceValidity::ValidNow)
        {
            res->validity = FG_ResourceValidity::UntilPresentFromDispatch;
            res->frameIndex = fIndex;
            if (!SetResource(res) && _guideFormat.Pending())
                return false;
        }
    }

    if (!_noDistortionField[fIndex])
    {
        auto res = &_frameResources[fIndex][FG_ResourceType::Distortion];
        if (res->validity != FG_ResourceValidity::ValidNow)
        {
            res->validity = FG_ResourceValidity::UntilPresentFromDispatch;
            res->frameIndex = fIndex;
            SetResource(res);
        }
    }

    auto mv = GetResource(FG_ResourceType::Velocity, fIndex);

    if (!mv)
    {
        LOG_ERROR("Motion vectors missing for: {}", fIndex);
        return false;
    }

    if (!SetConstants(fIndex, willDispatchFrame, (uint32_t) mv->width, mv->height, frameToken))
        return false;

    if (_guideHolding)
    {
        bool failed = false;
        {
            GuidePresentUpdate present(*this, false);
            if (!present || !present.NativeIdle())
                return false;
            _guideOffConfirmed = false;
            if (!TrySetOptions(true, dispatchEpoch))
            {
                if (!_guideFormat.AllowsOn(dispatchEpoch, _danielOffConfirmed.load()))
                    return false;
                failed = true;
            }
            else
            {
                _guideHolding = _guideRetiring = false;
                _guideRetireIdle.reset();
            }
        }
        if (failed)
        {
            PauseAfterError();
            return false;
        }
        LOG_DEBUG("ANR-GUIDE resumed on frame {}", willDispatchFrame);
    }
    LOG_DEBUG("Result: Ok");
    _inputUses103.Prepared(InputOwner103(willDispatchFrame));
    return true;
}

DLSSGInputUses103::Key DLSSG_Dx12::InputOwner103(std::uint64_t frame) const
{
    const auto& state = State::Instance();
    return { state.currentFG == this ? reinterpret_cast<std::uintptr_t>(state.currentFGSwapchain) : 0,
             streamlineInputGeneration.Get(), frame, static_cast<std::uint32_t>(_viewport) };
}

void DLSSG_Dx12::BeginInputPresent103(std::uint64_t id)
{
    _inputUses103.Begin(id, InputOwner103());
}

bool DLSSG_Dx12::NeedsInputPresent103(std::uint64_t id) const
{
    return _inputUses103.NeedsQuery(id);
}

void DLSSG_Dx12::CaptureInputPresent103(std::uint64_t id, const sl::DLSSGState& state)
{
    _inputUses103.Capture(id, static_cast<ID3D12Fence*>(state.inputsProcessingCompletionFence),
                          state.lastPresentInputsProcessingCompletionFenceValue);
}

void DLSSG_Dx12::EndInputPresent103(std::uint64_t id, bool attributable)
{
    _inputUses103.End(id, InputOwner103(), attributable);
}

void* DLSSG_Dx12::FrameGenerationContext() { return (void*) 0x13371337; }

void* DLSSG_Dx12::SwapchainContext() { return (void*) 0x23372337; }

DLSSG_Dx12::~DLSSG_Dx12()
{
    if (!Shutdown())
    {
        // A destructor cannot report a failed retirement. Preserve unproven GPU
        // lifetimes, like DeferredRelease's dropped shutdown captures, rather
        // than deleting helpers while the SDK/client queue may still use them.
        _renderUI.release();
        _hudlessCompare.release();
        _mvFlip.release();
        _depthFlip.release();
        _reproject.release();
        if (_gameCommandQueue)
            _gameCommandQueue->AddRef();
        LOG_ERROR("DLSSG shutdown retained resources after an unproven retirement");
    }
}

void DLSSG_Dx12::EvaluateState(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_FUNC();

    OwnedLockGuard lock(Mutex, 555);

    EvaluateStateUnderLock(device, fgConstants);
}

void DLSSG_Dx12::EvaluateStateUnderLock(ID3D12Device* device, FG_Constants& fgConstants)
{
    auto& state = State::Instance();

    const bool previousIdle = std::exchange(_previousDanielIdle, false);

    // A published fallback swapchain does not establish a live DLSSG context.
    const bool contextReady = StreamlineProxy::LoadStreamline() && _swapChain != nullptr;
    if (!state.currentFGSwapchain || state.isShuttingDown)
        return;

    if (!contextReady || DanielInterpolationBlocked())
    {
        // Disabled final-image callers delegate deactivation here. A terminal
        // evaluation failure cannot retire held guides or recover their format.
        const bool needsDeactivate = _guideHolding || _guideFormat.Pending() || (!contextReady && _isActive);
        if (needsDeactivate && state.activeFgOutput == FGOutput::DLSSG &&
            state.activeFgNvngx == FGNvngxReplacement::Daniel && !Config::Instance()->FGEnabled.value_or_default() &&
            !Config::Instance()->IsFGEnabled())
            Deactivate();
        if (contextReady)
            PrepareDanielPresentation();
        return;
    }

    _constants = fgConstants;
    if (_guideHolding && (_guideRetiring || GuideHoldExpired()))
    {
        ReleaseGuideHold(false);
        if (_guideHolding)
            return; // No new tags/on while a checked retirement is pending.
    }
    if (_guideHolding && !_guideOffConfirmed)
    {
        // An earlier native callback may have prevented even the first Off.
        // Complete that request before admitting this frame's recovery tags.
        PauseForMissingHostGuides();
        if (_guideHolding && !_guideOffConfirmed)
            return;
    }

    // If FG Enabled from menu
    if (Config::Instance()->IsFGEnabled())
    {
        if (_device == nullptr)
        {
            // Create it again
            CreateContext(device, fgConstants);
        }
        else if (state.fgChanged || _guideFormat.Pending())
        {
            LOG_DEBUG("FGChanged");
            Deactivate();

            // Pause for 10 frames
            UpdateTarget();
        }

        if (State::Instance().activeFgInput == FGInput::Upscaler && !IsPaused())
        {
            if (_guideHolding && !state.fgChanged)
            {
                // Only the current input frame is eligible, even after an earlier
                // recovery attempt had tags but no accepted constants.
                _lastDispatchedFrame = _frameCount - 1;
                _isActive = true;
            }
            else if (!_guideHolding && !IsActive())
                Activate();
        }
    }
    else
    {
        LOG_DEBUG("!FGEnabled");
        const bool daniel = state.activeFgNvngx == FGNvngxReplacement::Daniel;
        if (daniel && state.activeFgOutput == FGOutput::DLSSG && !_guideHolding && !_guideFormat.Pending())
        {
            _previousDanielIdle = true;
            if (!DeactivateForIdle(previousIdle) || _guideFormat.Pending())
                return;
        }
        else
        {
            Deactivate();
            if (_guideFormat.Pending())
                return;
            if (daniel && !_guideHolding && !DisableInterpolation(false))
                return;
        }
        if (!_guideHolding)
        {
            GuidePresentUpdate present(*this);
            if (!present || !present.NativeIdle() || _pendingDisable.load(std::memory_order_acquire) != 0)
                return;
            ReleaseResourceCopies();
        }

        state.clearCapturedHudlesses = true;
        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();
    }

    if (state.fgChanged)
    {
        LOG_DEBUG("FGchanged");

        state.fgChanged = false;

        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();

        // Pause for 10 frames
        UpdateTarget();

        // The public entry's guard or the outer Present owns the mutex. An
        // under-lock evaluation must never release that caller's lease here.
    }

    state.scChanged = false;
}

bool DLSSG_Dx12::DeactivateForIdle(bool consecutive)
{
    auto& state = State::Instance();
    const DlssgOptions::IdleShutdown idle {
        {state.currentFG, _device, _swapChain, state.currentFGSwapchain, _gameCommandQueue, streamlineInputGeneration.Get()},
        consecutive && !_isActive && !state.fgChanged && !state.scChanged
    };

    _presentedRate.Reset();
    ClearTemporalCamera();
    const bool disabled = ApplyOptions(DlssgOptions::Off(false), false, 0, &idle);
    _isActive = false;
    return disabled;
}

void DLSSG_Dx12::ReleaseObjects()
{
    TryReleaseObjects(false);
}

bool DLSSG_Dx12::TryReleaseObjects(bool cleanupRenderTarget)
{
    GuidePresentUpdate present(*this);
    if (!present || !present.NativeIdle())
        return false;
    DlssgOptions::MutationClock::Mutation contextMutation;
    _presentedRate.Reset();
    if (_guideHolding)
    {
        ReleaseGuideHold(true);
        if (_guideHolding)
            return false;
    }
    if (_guideFormat.Pending())
    {
        DeactivateUnderLock();
        if (_guideFormat.Pending())
            return false;
    }
    if (State::Instance().activeFgNvngx == FGNvngxReplacement::Daniel ||
        _pendingDisable.load(std::memory_order_acquire) != 0)
    {
        _isActive = false;
        _waitingNewFrameData = false;
        // Deactivate can leave a rejected or overlapping off pending even when
        // the local feature is inactive. Do not let the void base adapter or a
        // later teardown release helpers until a full off is acknowledged.
        if (!DisableInterpolation(false))
            return false;
    }
    if (cleanupRenderTarget && FAILED(MenuOverlayDx::CleanupRenderTarget(true, NULL)))
        return false;
    ReleasePresentCommandLists();
    for (auto& fence : dlssgFence)
        SAFE_RELEASE(fence);

    _renderUI.reset();
    _hudlessCompare.reset();
    _mvFlip.reset();
    _depthFlip.reset();

    ReleaseResourceCopies();
    streamlineInputGeneration.Renew();
    return true;
}

void DLSSG_Dx12::CreateObjects(ID3D12Device* InDevice)
{
    _device = InDevice;

    if (_uiCommandAllocator[0] != nullptr)
        return;

    LOG_DEBUG("");

    do
    {
        HRESULT result;
        ID3D12CommandQueue* cmdQueue = nullptr;

        // FG
        for (size_t i = 0; i < BUFFER_COUNT; i++)
        {
            // Reset command list state
            _scSlotUnavailable[i] = false;
            _scAllocatorFenceValues[i] = 0;

            _uiCommandListResetted[i] = false;
            _uiAllocatorFenceValues[i] = 0;

            result =
                InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_uiCommandAllocator[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocators _uiCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                break;
            }

            _uiCommandAllocator[i]->SetName(std::format(L"_uiCommandAllocator[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _uiCommandAllocator[i]);

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _uiCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_uiCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _uiCommandList[i]->SetName(std::format(L"_uiCommandList[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _uiCommandList[i]);

            result = _uiCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_uiCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
            }

            if (_uiFence == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_uiFence));
                if (FAILED(result))
                {
                    LOG_ERROR("Create UI fence failed: {:X}", (UINT) result);
                    break;
                }
            }

            if (_uiFenceEvent == nullptr)
            {
                _uiFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
                if (_uiFenceEvent == nullptr)
                {
                    LOG_ERROR("CreateEvent for UI fence failed");
                    break;
                }
            }

            result =
                InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_scCommandAllocator[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocators _scCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                break;
            }

            _scCommandAllocator[i]->SetName(std::format(L"_scCommandAllocator[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _scCommandAllocator[i]);

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _scCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_scCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _scCommandList[i]->SetName(std::format(L"_scCommandList[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _scCommandList[i]);

            result = _scCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_scCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
            }

            if (_scFences[i] == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_scFences[i]));
                if (FAILED(result))
                {
                    LOG_ERROR("Create SC fence failed: {:X}", (UINT) result);
                    break;
                }
            }
        }

    } while (false);
}

bool DLSSG_Dx12::Present()
{
    sl::FrameToken* unused = nullptr;
    return PresentWithToken(unused);
}

bool DLSSG_Dx12::PresentWithToken(sl::FrameToken*& frameToken)
{
    _inputUses103.ClearPrepared();
    frameToken = nullptr;
    auto fIndex = GetIndexWillBeDispatched();
    LOG_DEBUG("fIndex: {}", fIndex);

    if (!SubmitUICommandList((UINT) fIndex))
        return false;

    SCRecording scCommands(*this, fIndex);
    if (Config::Instance()->FGDrawUIOverFG.value_or_default())
    {
        auto ui = GetResource(FG_ResourceType::UIColor, fIndex);
        if (ui && (ui->validity == FG_ResourceValidity::UntilPresent ||
                   ui->validity == FG_ResourceValidity::UntilPresentFromDispatch))
        {
            LOG_DEBUG("UI[{}] resource: {:X}, copy: {}", fIndex, (size_t) ui->resource, (size_t) ui->copy);
            const bool premultiplied = Config::Instance()->FGUIPremultipliedAlpha.value_or_default();
            if (!_renderUI || _renderUI->IsPreMultipliedAlpha() != premultiplied)
                _renderUI = std::make_unique<RUI_Dx12>("RenderUI", _device, premultiplied);

            if (_renderUI->IsInit())
            {
                UINT recordingSlot;
                auto commandList = scCommands.Get(&recordingSlot);
                if (commandList == nullptr)
                    return false;
                const bool fullDisplay = ui->width == _width && ui->height == _height;
                const UINT targetLeft = fullDisplay ? 0 : _interpolationLeft[fIndex].value_or(0);
                const UINT targetTop = fullDisplay ? 0 : _interpolationTop[fIndex].value_or(0);
                if (!_renderUI->Dispatch((IDXGISwapChain3*) _swapChain, commandList, ui->GetResource(), ui->state,
                                         recordingSlot, { ui->left, ui->top, ui->width, ui->height, targetLeft, targetTop },
                                         scCommands.Resources()))
                {
                    scCommands.CancelEmpty();
                    return false;
                }
            }
        }
        else if (!ui)
        {
            LOG_WARN("UI resource is nullptr");
        }
    }

    if (IsActive() && !IsPaused())
    {
        if (State::Instance().fgHudlessCompare)
        {
            auto hudless = GetResource(FG_ResourceType::HudlessColor, fIndex);
            if (hudless && (hudless->validity == FG_ResourceValidity::UntilPresent ||
                            hudless->validity == FG_ResourceValidity::UntilPresentFromDispatch))
            {
                LOG_DEBUG("Hudless[{}] resource: {:X}, copy: {}", fIndex, (size_t) hudless->resource,
                          (size_t) hudless->copy);
                if (_hudlessCompare.get() == nullptr)
                {
                    _hudlessCompare = std::make_unique<HC_Dx12>("HudlessCompare", _device);
                }
                else
                {
                    if (_hudlessCompare->IsInit())
                    {
                        UINT recordingSlot;
                        auto commandList = scCommands.Get(&recordingSlot);
                        if (commandList == nullptr)
                            return false;
                        _hudlessCompare->Dispatch((IDXGISwapChain3*) _swapChain, commandList, hudless->GetResource(),
                                                  hudless->state, recordingSlot, scCommands.Resources());
                    }
                }
            }
            else if (!hudless)
            {
                LOG_WARN("Hudless resource is nullptr");
            }
        }
    }

    if (!scCommands.Submit())
        return false;

    if ((_fgFramePresentId - _lastFGFramePresentId) > 3 && IsActive() && !_waitingNewFrameData)
    {
        LOG_DEBUG("Pausing FG");
        Deactivate();
        _waitingNewFrameData = true;
        return false;
    }

    _fgFramePresentId++;

    return Dispatch(frameToken);
}

bool DLSSG_Dx12::SetResource(Dx12Resource* inputResource)
{
    if (inputResource == nullptr || inputResource->resource == nullptr ||
        (inputResource->type != FG_ResourceType::UIColor && (!IsActive() || IsPaused())))
    {
        return false;
    }

    const auto generation = streamlineInputGeneration.Get();
    const auto& state = State::Instance();
    auto* const published = state.currentFG;
    auto* const chain = state.currentFGSwapchain;
    const auto stillCurrent = [&] {
        return state.currentFG == published && state.currentFGSwapchain == chain &&
               streamlineInputGeneration.Get() == generation;
    };

    // For late sent SL resources
    // we use provided frame index
    auto fIndex = inputResource->frameIndex;
    if (fIndex < 0)
        fIndex = GetIndex();
    if (fIndex < 0 || fIndex >= BUFFER_COUNT)
        return false;

    auto& type = inputResource->type;

    // Prevent a reentrant SDK callback or a parallel slot from crossing an Off
    // transition. Never wait for another HUDless SDK call from a callback.
    std::optional<OwnedTryLockGuard> hudlessWrite;
    if (type == FG_ResourceType::HudlessColor)
    {
        hudlessWrite.emplace(_hudlessWrite, 1);
        if (!*hudlessWrite || _guideFormat.Pending() || !IsActive() || IsPaused())
            return false;
    }

    std::unique_lock<std::shared_mutex> lock(_resourceMutex[fIndex]);

    if (type == FG_ResourceType::HudlessColor)
    {
        if (Config::Instance()->FGDisableHudless.value_or_default())
            return false;

        // Making a copy if it's just valid now to be able to use it later
        if (State::Instance().fgHudlessCompare && inputResource->validity == FG_ResourceValidity::ValidNow)
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;

        if (!_noHudless[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }

        if (!_noHudless[fIndex] && Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default() &&
            inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
        {
            return false;
        }
    }

    if (type == FG_ResourceType::UIColor)
    {
        if (Config::Instance()->FGDisableUI.value_or_default())
            return false;

        // Making a copy if it's just valid now
        if (Config::Instance()->FGDrawUIOverFG.value_or_default() &&
            inputResource->validity == FG_ResourceValidity::ValidNow)
        {
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;
        }

        if (!_noUi[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }
    }

    if (type == FG_ResourceType::Distortion)
    {
        if (!_noDistortionField[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }
    }

    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) && _frameResources[fIndex].contains(type))
    {
        return false;
    }

    if (inputResource->cmdList == nullptr &&
        (inputResource->validity == FG_ResourceValidity::ValidNow ||
         inputResource->validity == FG_ResourceValidity::ValidButMakeCopy))
    {
        LOG_ERROR("{}: temporary resource requires a command list", magic_enum::enum_name(type));
        return false;
    }

    if (type == FG_ResourceType::Distortion)
    {
        LOG_TRACE("Distortion field is not supported by XeFG");
        return false;
    }

    DXGI_FORMAT hudlessFormat = DXGI_FORMAT_UNKNOWN;
    if (type == FG_ResourceType::HudlessColor)
    {
        hudlessFormat = inputResource->GetResource()->GetDesc().Format;
        if (!stillCurrent())
            return false;
        if (_hudlessFormat != DXGI_FORMAT_UNKNOWN && _hudlessFormat != hudlessFormat)
        {
            _guideFormat.Request(_pendingDisable);
            return false;
        }
    }

    // Stage independently: a fresh declaration can replace a copied UI in the same frame.
    Dx12Resource candidate = *inputResource;
    auto fResource = &candidate;
    fResource->frameIndex = fIndex;

    auto willFlip = State::Instance().activeFgInput == FGInput::Upscaler &&
                    Config::Instance()->FGResourceFlip.value_or_default() &&
                    (type == FG_ResourceType::Velocity || type == FG_ResourceType::Depth);

    // Resource flipping
    if (willFlip)
    {
        if (!FlipResource(fResource))
            return false;
        if (!stillCurrent())
            return false;
    }

    // We usually don't copy any resources for DLSSG, the ones with this tag are the exception
    if (fResource->validity == FG_ResourceValidity::ValidButMakeCopy)
    {
        LOG_DEBUG("Making a resource copy of: {}", magic_enum::enum_name(type));

        ID3D12Resource* copyOutput = nullptr;

        if (_resourceCopy[fIndex].contains(type))
            copyOutput = _resourceCopy[fIndex][type];

        if (!CopyResource(inputResource->cmdList, inputResource->resource, &copyOutput, inputResource->state))
        {
            LOG_ERROR("{}, CopyResource error!", magic_enum::enum_name(type));
            return false;
        }

        _resourceCopy[fIndex][type] = copyOutput;
        _resourceCopy[fIndex][type]->SetName(std::format(L"_resourceCopy[{}][{}]", fIndex, (UINT) type).c_str());
        if (!stillCurrent())
            return false;
        fResource->copy = copyOutput;
        fResource->state = D3D12_RESOURCE_STATE_COPY_DEST;
        fResource->RecordCopyReceipt(fResource->cmdList, FrameLifecycle::Dx12::Uses().Generation(
            reinterpret_cast<std::uintptr_t>(fResource->cmdList)));

        fResource->validity = FG_ResourceValidity::UntilPresent;
    }

    // Streamline accepts premultiplied UI color and alpha. When manual composition
    // owns the layer it must not also be tagged as a separate persistent UI.
    const bool nativeUI = type == FG_ResourceType::UIColor && !Config::Instance()->FGDrawUIOverFG.value_or_default() &&
                          Config::Instance()->FGUIPremultipliedAlpha.value_or_default();

    if (type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity || nativeUI ||
        fResource->validity != FG_ResourceValidity::UntilPresent)
    {
        fResource->validity = (fResource->validity != FG_ResourceValidity::ValidNow || willFlip)
                                  ? FG_ResourceValidity::UntilPresent
                                  : FG_ResourceValidity::ValidNow;

        sl::Resource resource {};
        resource.height = fResource->height;
        resource.native = fResource->GetResource();
        resource.state = fResource->state;
        resource.type = sl::ResourceType::eTex2d;
        resource.width = (uint32_t) fResource->width;

        sl::ResourceTag resourceTag {};
        resourceTag.resource = &resource;

        switch (fResource->type)
        {
        case FG_ResourceType::Depth:
            resourceTag.type = fResource->streamlineDepthType.value_or(sl::kBufferTypeDepth);
            break;

        case FG_ResourceType::HudlessColor:
            resourceTag.type = sl::kBufferTypeHUDLessColor;
            break;

        case FG_ResourceType::UIColor:
            resourceTag.type = sl::kBufferTypeUIColorAndAlpha;
            break;

        case FG_ResourceType::Velocity:
            resourceTag.type = sl::kBufferTypeMotionVectors;
            break;

        default:
            return false;
        }

        resourceTag.lifecycle = fResource->validity == FG_ResourceValidity::UntilPresent
                                    ? ::sl::ResourceLifecycle::eValidUntilPresent
                                    : sl::ResourceLifecycle::eOnlyValidNow;

        resourceTag.extent.left = fResource->left;
        resourceTag.extent.top = fResource->top;
        resourceTag.extent.width = (uint32_t) fResource->width;
        resourceTag.extent.height = fResource->height;

        int indexDiff = GetIndex() - fIndex;
        if (indexDiff < 0)
            indexDiff += BUFFER_COUNT;

        // Resolve the game frame for this slot, including late declarations.
        {
            if (_frameCount < static_cast<UINT64>(indexDiff))
                return false;
            const auto fullFrame = _frameCount - indexDiff;
            auto frameId = static_cast<uint32_t>(fullFrame);

            sl::FrameToken* tagToken = nullptr;
            auto tokenResult = StreamlineProxy::GetNewFrameToken()(tagToken, &frameId);
            if (!stillCurrent())
                return false;
            if (tokenResult != sl::Result::eOk || tagToken == nullptr)
            {
                LOG_ERROR("GetNewFrameToken error: {} ({})", magic_enum::enum_name(tokenResult), (UINT) tokenResult);
                return false;
            }

            DLSSGInputUses103::Use vendorUse;
            if (resourceTag.lifecycle == sl::ResourceLifecycle::eValidUntilPresent)
            {
                vendorUse = _inputUses103.ReserveTag(
                    { reinterpret_cast<std::uintptr_t>(chain), generation, fullFrame,
                      static_cast<std::uint32_t>(_viewport) }, fResource->GetResource());
                if (!vendorUse)
                {
                    LOG_WARN("DLSSG input lifetime capacity is pending; keeping previous resources and declining this tag");
                    return false;
                }
            }
            else
            {
                // ONLY_NOW is copied by the SDK into this exact caller recording.
                // Its original input remains alive through every replay of it.
                const auto list = reinterpret_cast<std::uintptr_t>(fResource->cmdList);
                auto& uses = FrameLifecycle::Dx12::Uses();
                if (!uses.KeepBatch(list, uses.Generation(list), { fResource->GetResource() }))
                    return false;
            }
            if (!stillCurrent())
            {
                if (vendorUse)
                {
                    _inputUses103.Forget(vendorUse);
                    FrameLifecycle::Dx12::Uses().CancelVendorUnexposed(vendorUse);
                }
                return false;
            }
            if (vendorUse && !FrameLifecycle::Dx12::Uses().MarkVendorExposed(vendorUse))
            {
                _inputUses103.Forget(vendorUse);
                FrameLifecycle::Dx12::Uses().CancelVendorUnexposed(vendorUse);
                return false;
            }
            auto result =
                StreamlineProxy::SetTagForFrame()(*tagToken, _viewport, &resourceTag, 1, fResource->cmdList);
            LOG_DEBUG("SetTagForFrame, frameId: {}, type: {} result: {} ({})", frameId, magic_enum::enum_name(type),
                      magic_enum::enum_name(result), (int32_t) result);

            if (!stillCurrent() || result != sl::Result::eOk)
            {
                // The SDK call may already have exposed some input work. Neither
                // failure nor a changed provider proves that work was cancelled.
                if (vendorUse) _inputUses103.Forget(vendorUse);
                if (stillCurrent() && result != sl::Result::eOk) PauseAfterError();
                return false;
            }
            if (vendorUse) _inputUses103.Accepted(vendorUse);
        }

        // Tagging reports the resource's incoming state. This path made no transition to restore.
        SetResourceReady(type, fIndex);
    }

    _frameResources[fIndex][type] = candidate;
    // SDK input tags above own a private-consumer lease; locally composed UI is
    // retained by its actual renderer recording. This provider has no hidden
    // consumer of its common copy beyond those tracked boundaries.
    if (candidate.copy) GpuCopyRetirement103::ObserveUses(candidate.copy);
    if (type == FG_ResourceType::UIColor)
        _noUi[fIndex] = false;
    else if (type == FG_ResourceType::Distortion)
        _noDistortionField[fIndex] = false;
    else if (type == FG_ResourceType::HudlessColor)
    {
        _hudlessFormat = hudlessFormat;
        _noHudless[fIndex] = false;
    }

    LOG_TRACE("_frameResources[{}][{}]: {:X}", fIndex, magic_enum::enum_name(type), (size_t) fResource->GetResource());

    return true;
}

void DLSSG_Dx12::SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) { _gameCommandQueue = queue; }

bool DLSSG_Dx12::GuideHoldExpired() const
{
    return _guideHolding && uint32_t(GetTickCount() - _guideHoldSince) >= 2000;
}

bool DLSSG_Dx12::HostGuidePresentSafe() const
{
    const auto published = _guidePresentState.load();
    if (published == GuidePresentState::Changing)
        return false;
    if (DanielInterpolationBlocked())
        return DanielPresentSafe();
    return published == GuidePresentState::Open;
}

bool DLSSG_Dx12::ApplyOptions(const sl::DLSSGOptions& options, bool gameMarkersReachStreamline, uint64_t dispatchEpoch,
                              const DlssgOptions::IdleShutdown* idleShutdown)
{
    // Protected options calls are private continuations of hold/retirement or
    // state evaluation. Common decides the final On/Off only after draining
    // pending requests; keep this publication closed through that decision.
    GuidePresentUpdate present(*this);
    if (!present)
    {
        if (options.mode == sl::DLSSGMode::eOff || idleShutdown)
            _pendingDisable.fetch_or(idleShutdown || !(options.flags & sl::DLSSGFlags::eRetainResourcesWhenOff) ?
                                         2u : 1u, std::memory_order_release);
        return false;
    }
    return DLSSG_Common::ApplyOptions(options, gameMarkersReachStreamline, dispatchEpoch, idleShutdown);
}

bool DLSSG_Dx12::PrepareDanielPresentation()
{
    GuidePresentUpdate present(*this, false);
    if (!present)
        return false;
    if (!present.NativeIdle() &&
        (_pendingDisable.load(std::memory_order_acquire) != 0 || DanielInterpolationBlocked()))
        return false;
    // A late disable/terminal failure is checked again by the options boundary.
    // A healthy already-On query can continue during an overlapping Present.
    return DLSSG_Common::PrepareDanielPresentation();
}

void DLSSG_Dx12::PauseForMissingHostGuides()
{
    bool failed = false;
    {
        GuidePresentUpdate present(*this, false);
        if (!present)
        {
            _pendingDisable.fetch_or(1u, std::memory_order_release);
            return;
        }
        if (_guideHolding)
        {
            _isActive = false;
            _waitingNewFrameData = false;
            if (GuideHoldExpired() || _guideRetiring)
            {
                ReleaseGuideHold(false);
                return;
            }
            if (_guideOffConfirmed)
                return;
        }
        else
        {
            if (!_isActive)
                return;
            _guideHolding = true;
            const auto& state = State::Instance();
            _guideHoldUsesPoll = state.activeFgNvngx == FGNvngxReplacement::Custom &&
                                 state.activeFgNvngxCustom == "Apex Neural Rendering FG";
            _guideOffConfirmed = false;
            _guideHoldSince = GetTickCount();
            Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::AnrGuidePause);
            _presentedRate.Reset();
            ClearTemporalCamera();
            _waitingNewFrameData = false;
            _isActive = false;
        }
        // An admitted Present can be inside SDK/client-queue locks. Do not reenter
        // Off from that callback or wait for another native worker to finish.
        if (!present.NativeIdle())
            return;
        // The SDK must stop interpolation; retention changes only allocation lifetime.
        _guideOffConfirmed = DisableInterpolation(true);
        failed = !_guideOffConfirmed;
    }
    if (failed)
    {
        PauseAfterError();
        return;
    }
    LOG_DEBUG("ANR-GUIDE suspended on frame {}", _frameCount);
}

void DLSSG_Dx12::ReleaseGuideHold(bool forceRetry)
{
    GuidePresentUpdate present(*this);
    if (!present || !_guideHolding)
        return;
    _isActive = false;
    _waitingNewFrameData = false;
    const auto now = GetTickCount();
    if (!forceRetry && _guideRetiring && uint32_t(now - _guideFreeAttempt) < 250)
        return;
    _guideRetiring = true;
    _guideFreeAttempt = now;
    if (!present.NativeIdle())
        return;
    // Keep allocations retained until the presenting client queue is proven idle.
    // This matches the integration's eBlockPresentingClientQueue contract.
    if (_guideHoldUsesPoll)
    {
        if (!_gameCommandQueue || (_guideRetireIdle && _guideRetireIdle->Queue() != _gameCommandQueue))
            _guideRetireIdle.reset();
        if (!_guideRetireIdle)
        {
            _guideOffConfirmed = DisableInterpolation(true);
            if (!_guideOffConfirmed || !_gameCommandQueue)
                return;
            _guideRetireIdle.emplace(_gameCommandQueue);
        }
        if (_guideRetireIdle->Poll() != S_OK)
            return;
        _guideRetireIdle.reset();
    }
    else
    {
        _guideOffConfirmed = DisableInterpolation(true);
        if (!_guideOffConfirmed || !_gameCommandQueue)
            return;
        QueueIdle queue(_gameCommandQueue);
        if (FAILED(queue.Wait(50)))
            return;
    }
    if (!DisableInterpolation(false) || !FreeGuideResources())
        return;
    LOG_DEBUG("ANR-GUIDE retired suspended resources");
}

void DLSSG_Dx12::Deactivate()
{
    GuidePresentUpdate present(*this, false);
    if (!present || !present.NativeIdle())
    {
        // The void entry cannot ask its caller to retry. Preserve the request
        // without touching another owner's lifecycle fields or SDK transaction.
        _pendingDisable.fetch_or(2u, std::memory_order_release);
        return;
    }
    DeactivateUnderLock();
}

void DLSSG_Dx12::DeactivateUnderLock()
{
    if (_guideHolding)
    {
        _presentedRate.Reset();
        ClearTemporalCamera();
        ReleaseGuideHold(false);
        return;
    }
    if (_guideFormat.Pending())
    {
        // The void base adapter cannot report a refused Off, including when a
        // previous attempt already set the local feature inactive. Retry until
        // the SDK confirms the transition before admitting another format.
        _isActive = false;
        _waitingNewFrameData = false;
        DLSSG_Common::Deactivate();
        OwnedTryLockGuard write(_hudlessWrite, 2);
        if (write && DisableInterpolation(false))
        {
            _hudlessFormat = DXGI_FORMAT_UNKNOWN;
            _guideFormat.Recovered();
        }
        return;
    }
    DLSSG_Common::Deactivate();
}

bool DLSSG_Dx12::SuspendForHostSwitch()
{
    GuidePresentUpdate present(*this, false);
    if (!present || !present.NativeIdle())
        return false;
    if (!StreamlineProxy::IsD3D12Inited()) return !_isActive;
    const bool disabled = DisableInterpolation(_guideHolding);
    if (_guideHolding)
        _guideOffConfirmed = disabled;
    if (!disabled) return false;
    _presentedRate.Reset();
    _isActive = false;
    return true;
}

bool DLSSG_Dx12::FreeForHostSwitch()
{
    GuidePresentUpdate present(*this, false);
    if (!present || !present.NativeIdle())
        return false;
    return FreeGuideResources();
}

bool DLSSG_Dx12::FreeGuideResources()
{
    DlssgOptions::MutationClock::Mutation contextMutation;
    if (!StreamlineProxy::IsD3D12Inited()) return !_isActive;
    const auto free = StreamlineProxy::FreeResources();
    // slFreeResources requires prior submissions to have completed. The host
    // caller fences its copy and provider queue before entering here.
    const bool freed = free && free(sl::kFeatureDLSS_G, _viewport) == sl::Result::eOk;
    if (freed)
    {
        _guideHolding = _guideRetiring = false;
        _guideRetireIdle.reset();
    }
    return freed;
}

bool DLSSG_Dx12::ReleaseSwapchain(HWND hwnd)
{
    // Public retirement is not an internal continuation of a live rearm. The
    // try-lock also refuses same-thread callbacks, independent of the UI option.
    OwnedTryLockGuard owner(Mutex, 1);
    if (!owner)
        return false;
    if (hwnd != _hwnd || _hwnd == NULL)
        return false;

    LOG_DEBUG("");

    // if (_fgContext != nullptr)
    //     DestroyFGContext();

    // if (!State::Instance().isShuttingDown)
    //{
    //     if (_swapChainContext != nullptr)
    //         DestroySwapchainContext();

    //    _swapChainContext = nullptr;
    //    State::Instance().currentFGSwapchain = nullptr;
    //}

    const bool released = TryReleaseObjects(true);

    return released;
}
