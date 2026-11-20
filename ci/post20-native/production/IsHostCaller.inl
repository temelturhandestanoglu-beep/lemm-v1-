bool IsHostCaller(const void* address)
{
    if (!address) return false;
    auto& state = Get();
    const auto module = state.module.load(std::memory_order_acquire);
    if (!module) return false;
    const auto base = reinterpret_cast<std::uintptr_t>(module);
    const auto caller = reinterpret_cast<std::uintptr_t>(address);
    return caller >= base && caller - base < state.imageBytes.load(std::memory_order_relaxed);
}
