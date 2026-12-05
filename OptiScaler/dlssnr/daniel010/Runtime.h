#pragma once
// Lemmylevni 2.0 (GPL-3.0): NeuralHub v0.10.0-pre.1 as the NR runtime of NR without upscaling (NrBackend=daniel010).
//
// The user's own NeuralHub host is started once per process on a worker thread, the first time NR asks for it:
//   1. find the host and the imported NR model (Paths.h) and check their sizes and SHA-256;
//   2. check the copy carrier this package ships (OptiScaler\Daniel010\amd_fidelityfx_dx12.dll and its .sha256);
//   3. write this process's private host settings (Settings.h): NR only, nothing else of the host;
//   4. load the carrier, then the host, pin both, and limit the host's view of FidelityFX modules to the carrier
//      (HostScope.h: five of the host's KERNEL32 import slots, no host code);
//   5. call NeuralHub_HostStart with HostArgs ABI 1 (Contract.h).
// NR then runs when Backend.cpp dispatches the carrier's ffxDispatch: the started host substitutes its NR result
// for the dispatch's colour, and the carrier copies that into the output. Started is not proof of NR: Backend
// checks every frame that the substitution and the copy happened.
// Taken from Lemmylevni 1.1.x (framegen/nvngx/DanielRuntime.cpp), NR only, without the Daniel frame generation.
#include "Settings.h"
#include <windows.h>
#include <filesystem>
#include <mutex>
#include <string>
#include <string_view>

namespace Daniel010
{
enum class Phase
{
    Idle,
    Starting,
    Ready,
    Failed
};
Phase CurrentPhase();
// Starts the worker once per process. Later calls do nothing.
void StartAsync();
bool NrReady();
std::string Status();
HMODULE Module();
// The address lies in the started host's image.
bool IsHostCaller(const void* address);
// The carrier's own load, on the thread loading it: the library hooks leave this one load alone.
bool IsNrCarrierLoad(std::wstring_view path) noexcept;
FARPROC CarrierExport(const char* name);
// Serializes the backend's calls into the carrier with settings writes.
std::recursive_mutex& ApiMutex();
std::filesystem::path CarrierPath();
NrSettings ConfiguredSettings();
// Rewrites this session's host INI with the current settings. true: written, or nothing changed.
bool ApplySettings();
} // namespace Daniel010
