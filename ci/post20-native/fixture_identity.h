#pragma once
#include <windows.h>
#include <cstddef>
namespace DanielRuntime { void PublishFixtureModule(HMODULE module, std::size_t imageBytes); }

namespace NativeFixture
{
// Test-only ownership of the real nonblocking install gate. No product state
// other than that atomic flag is exposed or changed by this lease.
class InstallGateLease final
{
    bool owned = false;
public:
    InstallGateLease() noexcept;
    ~InstallGateLease() noexcept;
    InstallGateLease(const InstallGateLease&) = delete;
    InstallGateLease& operator=(const InstallGateLease&) = delete;
    bool Owns() const noexcept { return owned; }
    void Release() noexcept;
};
}
