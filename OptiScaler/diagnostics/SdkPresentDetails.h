#pragma once
#include <cstdint>
namespace Lemmylevni::Diagnostics::HostProgress {
enum class PresentPath : std::uint32_t { Unknown, Normal, Generic, Nested };
struct SdkPresentDetail {
    PresentPath path;
    bool present1, sdkTransaction;
    constexpr std::uint32_t Raw() const noexcept {
        return 0x53000000u | static_cast<std::uint32_t>(path) | (present1 ? 4u : 0u) | (sdkTransaction ? 8u : 0u);
    }
};
}
