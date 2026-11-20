#include "shim/pch.h"
#include "fixture_identity.h"
#include <atomic>
#include <cstdint>
#include "DanielRuntime.h"
namespace DanielRuntime
{
namespace
{
struct FixturePublication
{
    std::atomic<HMODULE> module { nullptr };
    std::atomic<std::size_t> imageBytes { 0 };
};
FixturePublication& Get() { static FixturePublication publication; return publication; }
}
// Complete function copied verbatim from the pinned 2.0 DanielRuntime.cpp.
#include "production/IsHostCaller.inl"
void PublishFixtureModule(HMODULE module, std::size_t imageBytes)
{
    Get().imageBytes.store(imageBytes, std::memory_order_relaxed);
    Get().module.store(module, std::memory_order_release);
}
}

// Include the complete pinned file unchanged exactly once. The build must not
// also compile it as a separate TU. This gives only this fixture access to the
// actual install gate without adding a test API to any production snapshot.
#include "production/OptiScaler/framegen/nvngx/DanielSwapchainInterop.cpp"

namespace NativeFixture
{
InstallGateLease::InstallGateLease() noexcept
    : owned(!DanielSwapchainInterop::installing.test_and_set(std::memory_order_acquire))
{}
InstallGateLease::~InstallGateLease() noexcept { Release(); }
void InstallGateLease::Release() noexcept
{
    if (!owned) return;
    owned = false;
    DanielSwapchainInterop::installing.clear(std::memory_order_release);
}
}
