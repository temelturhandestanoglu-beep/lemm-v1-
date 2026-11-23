#pragma once
#include <windows.h>

namespace DanielRuntime::Scope
{
struct Originals
{
    decltype(&GetProcAddress) getProc = nullptr;
    decltype(&GetModuleHandleA) moduleA = nullptr;
    decltype(&GetModuleHandleW) moduleW = nullptr;
    decltype(&LoadLibraryExW) load = nullptr;
};
// Exact checked host only, before HostStart. The pointers must be the product's
// retained Windows originals/trampolines, never the detoured import functions.
void Install(HMODULE host, HMODULE carrier, Originals originals);
bool Intact();
} // namespace DanielRuntime::Scope
