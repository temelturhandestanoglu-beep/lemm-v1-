static void BindDanielNativeResult(IDXGISwapChain* created, IUnknown* creationDevice)
{
    if (State::Instance().activeFgNvngx != FGNvngxReplacement::Daniel) return;
    // Match the native endpoints retained by WrappedIDXGISwapChain4 below.
    // Keep this at the successful native-call boundary so an already wrapped
    // result or a skipped outer wrapper still receives exactly one attempt.
    IDXGISwapChain* native = nullptr;
    if (!Util::CheckForRealObject(__FUNCTION__, created, (IUnknown**) &native)) native = created;
    IUnknown* queue = nullptr;
    if (!Util::CheckForRealObject(__FUNCTION__, creationDevice, &queue)) queue = creationDevice;
    DanielSwapchainInterop::Bind(native, queue);
}