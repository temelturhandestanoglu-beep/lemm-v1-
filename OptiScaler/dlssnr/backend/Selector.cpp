#include "pch.h"
#include "Selector.h"
#include <Config.h>
namespace DlssNr::Backend
{
namespace
{
const std::optional<std::string>& LaunchValue()
{
    // Hook ownership is fixed for the process; runtime enable/disable is separate.
    static const std::optional<std::string> value =
        Config::Instance()->NrBackend.has_value() ? std::optional(Config::Instance()->NrBackend.value()) : std::nullopt;
    return value;
}
}
Kind RequestedKind()
{
    const auto& raw = LaunchValue();
    return raw ? ParseKind(*raw) : Kind::Mochizuki;
}
Kind ActiveKindFromConfig() { return ActiveKind(RequestedKind()); }
bool SubmissionHooksWanted() { return ActiveKindFromConfig() == Kind::Mochizuki; }
bool PresentRuntimeSupported() { return ActiveKindFromConfig() == Kind::Mochizuki; }
}
