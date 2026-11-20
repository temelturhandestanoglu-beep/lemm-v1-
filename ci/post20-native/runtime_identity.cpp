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
