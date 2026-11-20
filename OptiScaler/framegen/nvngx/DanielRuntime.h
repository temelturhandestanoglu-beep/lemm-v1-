#pragma once
#include <windows.h>
#include <string>
#include <string_view>

// Only the selected Daniel provider may request startup. Discovery never loads
// executable code. Once loaded the verified host and argument backing are kept
// for the process lifetime; bootstrap is not proof of working frame generation.
namespace DanielRuntime
{
bool IsAvailable();
void StartAsync();
bool EnsureStarted();
bool IsStarted();
std::string_view StartedVersion();
HMODULE Module();
FARPROC GetExport(const char* name);
bool IsHostCaller(const void* address);
bool ShouldSuppressOverlayKey(int virtualKey, const void* caller);
std::string Status();
std::string RuntimePath();
void SetProviderStatus(const std::string& message);
} // namespace DanielRuntime
