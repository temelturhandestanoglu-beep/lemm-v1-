#pragma once
#include <string>
#include <string_view>

namespace Lemmylevni::MochizukiMemoryStatus
{
inline constexpr std::string_view Insufficient = "insufficient VRAM for ";
inline constexpr std::string_view RecoveryMargin =
    "VRAM bütçesi sınırda; yeniden kurulum için 4–64 MiB güven payının oluşması bekleniyor";
inline constexpr std::string_view WarningPrefix = "Mochizuki: ekran kartı belleği yetmedi (";
inline constexpr std::string_view Brand = "Mochizuki: ";

inline bool IsBudgetRefusal(std::string_view reason)
{
    return reason.starts_with(Insufficient) || reason == RecoveryMargin;
}

inline bool IsWarning(std::string_view text)
{
    return text.starts_with(WarningPrefix) || (text.starts_with(Brand) && text.substr(Brand.size()) == RecoveryMargin);
}

inline std::string Warning(std::string_view reason)
{
    constexpr std::string_view host = "mochizuki: ";
    if (reason.starts_with(host)) reason.remove_prefix(host.size());
    if (reason == RecoveryMargin) return std::string(Brand).append(reason);
    if (!reason.starts_with(Insufficient)) return {};

    constexpr std::string_view needMark = " (need ", freeMark = " MB, free ", budgetMark = " MB of a ";
    const auto needAt = reason.find(needMark, Insufficient.size());
    if (needAt == std::string_view::npos) return {};
    reason.remove_prefix(needAt + needMark.size());
    const auto freeAt = reason.find(freeMark);
    if (freeAt == std::string_view::npos) return {};
    const auto need = reason.substr(0, freeAt);
    reason.remove_prefix(freeAt + freeMark.size());
    const auto budgetAt = reason.find(budgetMark);
    if (budgetAt == std::string_view::npos) return {};
    return std::string(WarningPrefix).append("gereken ").append(need).append(" MB, boş ")
        .append(reason.substr(0, budgetAt)).append(" MB). NR şu an çalışmıyor; bellek boşalınca yeniden denenir.");
}

inline std::string Display(std::string status)
{
    if (auto warning = Warning(status); !warning.empty()) return warning;
    return status;
}
}
