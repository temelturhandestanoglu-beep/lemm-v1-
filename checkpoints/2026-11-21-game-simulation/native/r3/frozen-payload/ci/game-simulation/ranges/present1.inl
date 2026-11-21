HRESULT WrappedIDXGISwapChain4::Present1Impl(UINT SyncInterval, UINT Flags,
                                           const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{
    if (_real1 == nullptr)
        return DXGI_ERROR_DEVICE_REMOVED;



    MenuOverlayDx::SpaceFrameGenerationPresent(Flags);

#ifdef USE_LOCAL_MUTEX
    // Preserve nonblocking semantics at our own lock boundary as well as DXGI's.
    std::optional<OwnedLockGuard> blockingLock;
    std::optional<OwnedTryLockGuard> nonblockingLock;
    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0)
    {
        nonblockingLock.emplace(_localMutex, 5);
        if (!static_cast<bool>(*nonblockingLock))
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else
        blockingLock.emplace(_localMutex, 5);
#endif

    if (_composition && !IsCompositionWindow(_handle))
        _handle = FindCompositionWindow();
    if (_composition && _handle == nullptr)
        return _real1->Present1(SyncInterval, Flags, pPresentParameters);

    HRESULT result;

    if ((Flags & DXGI_PRESENT_TEST) == 0)
    {
        DanielSwapchainInterop::RetryPending(_real);
        result = LocalPresent(_real1, SyncInterval, Flags, pPresentParameters, _device, _handle, _uwp, _real);

        // When Reflex can't be used to limit, sleep in present
        // DXVK's DXGI presents through Vulkan where the limiter already sleeps
        if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) == 0 && !State::Instance().reflexLimitsFps &&
            State::Instance().activeFgOutput == FGOutput::NoFG &&
            !IdentifyGpu::getPrimaryGpu().dxgiIsDxvk && !InputCommon::can_limit_fps())
            FrameLimit::sleep(false);
    }
    else
    {
        result = _real1->Present1(SyncInterval, Flags, pPresentParameters);
    }

    return result;
}