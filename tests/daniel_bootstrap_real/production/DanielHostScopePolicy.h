#pragma once
#include <string_view>
namespace DanielRuntime::Scope {
enum class Resolve { Forward, Deny };
inline Resolve ResolveName(bool kernelModule, bool ownedCarrier, std::string_view name) {
    if (name.starts_with("ffx") && !ownedCarrier) return Resolve::Deny;
    if (kernelModule && (name=="GetProcAddress" || name=="GetProcAddressForCaller" ||
        name=="LoadLibraryExW" || name=="GetModuleHandleA" || name=="GetModuleHandleW"))
        return Resolve::Deny;
    return Resolve::Forward;
}
}
