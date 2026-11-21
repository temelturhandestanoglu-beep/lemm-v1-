#include "shim/pch.h"
#include "DanielRuntime.h"
#include <atomic>
namespace DanielRuntime
{
struct FixtureModule {
    std::atomic<HMODULE> module{};
    std::atomic<size_t> imageBytes{};
};
static FixtureModule& Get() { static FixtureModule image; return image; }
#include "ranges/host_caller.inl"
void PublishFixtureModule(HMODULE module, size_t bytes)
{
    Get().imageBytes.store(bytes);
    Get().module.store(module, std::memory_order_release);
}
}
