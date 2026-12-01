#pragma once
#include <string_view>

namespace Lemmylevni::MochizukiMemoryStatus
{
inline constexpr char InsufficientPrefix[] = "Mochizuki: ekran kartı belleği yetmedi (";
inline constexpr char RecoveryMargin[] =
    "Mochizuki: VRAM bütçesi sınırda; yeniden kurulum için 4–64 MiB güven payının oluşması bekleniyor";

inline bool IsWarning(std::string_view status)
{
    return status.starts_with(InsufficientPrefix) || status == RecoveryMargin;
}
}
