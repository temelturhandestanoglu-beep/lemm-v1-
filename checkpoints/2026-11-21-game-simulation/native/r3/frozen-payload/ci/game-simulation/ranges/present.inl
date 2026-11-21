HRESULT WrappedIDXGISwapChain4::PresentImpl(UINT SyncInterval, UINT Flags)
{
    if (_real == nullptr)
        return DXGI_ERROR_DEVICE_REMOVED;



    // Before the lock: a present from the game's thread must not wait for this one's spacing.
    MenuOverlayDx::SpaceFrameGenerationPresent(Flags);

#ifdef USE_LOCAL_MUTEX
    // Preserve nonblocking semantics at our own lock boundary as well as DXGI's.
    std::optional<OwnedLockGuard> blockingLock;
    std::optional<OwnedTryLockGuard> nonblockingLock;
    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0)
    {
        nonblockingLock.emplace(_localMutex, 4);
        if (!static_cast<bool>(*nonblockingLock))
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else
        blockingLock.emplace(_localMutex, 4);
#endif

    if (_composition && !IsCompositionWindow(_handle))
        _handle = FindCompositionWindow();
    if (_composition && _handle == nullptr)
        return _real->Present(SyncInterval, Flags);

    HRESULT result;

    if ((Flags & DXGI_PRESENT_TEST) == 0)
    {
        DanielSwapchainInterop::RetryPending(_real);
        result = LocalPresent(_real, SyncInterval, Flags, nullptr, _device, _handle, _uwp, _real);

        // When Reflex can't be used to limit, sleep in present
        // DXVK's DXGI presents through Vulkan where the limiter already sleeps
        if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) == 0 && !State::Instance().reflexLimitsFps &&
            State::Instance().activeFgOutput == FGOutput::NoFG &&
            !IdentifyGpu::getPrimaryGpu().dxgiIsDxvk && !InputCommon::can_limit_fps())
            FrameLimit::sleep(false);
    }
    else
    {
        result = _real->Present(SyncInterval, Flags);
    }

    return result;
}