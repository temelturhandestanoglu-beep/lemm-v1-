#pragma once
#include <windows.h>
#include <filesystem>
#include <string>
#include <string_view>
#include <mutex>
#include <stop_token>
#include <optional>
#include <vector>
#include "DanielSharedSettings.h"
#include "DanielNrAssets.h"

// Verified optional NR capacity is initialized once; actual owners control the
// documented live Provider setting. Discovery never loads executable code.
// Once loaded the verified host and argument backing are kept
// for the process lifetime; bootstrap is not proof of working frame generation.
namespace DanielRuntime
{
bool IsAvailable();
// A restart can enable a discovered FG model while the running host owns only NR.
bool FgSelectableForRestart();
// Resolve the indexed roles once for one generic SDK search.
std::vector<std::wstring> IndexedModelPaths();
bool IsIndexedModelPath(const std::filesystem::path& candidate, const std::vector<std::wstring>& models);
// Explicit read-only integrity check. It never loads executable code or starts
// the host. Availability means verified assets, not model/GPU execution.
bool VerifyNrAssets();
bool IsNrAvailable();
bool NrReady();
// Stable owner/source epochs. true requests the documented live Provider=DLSS-NR
// setting; the return proves atomic INI delivery only, never GPU inference.
// false retires only the matching owner epoch and never changes the FG slot.
bool SetNrDemand(std::uintptr_t owner,std::uint64_t epoch,bool enabled);
bool NrDemandWriteFailed();
bool NrSettingsRestartNeeded();
// Strength committed after successful settings delivery. Render threads never wait on INI I/O.
Shared::FastRequest CommittedNrFastRequest();
// Publish the host controls to this session's private game INI.
// This never starts/restarts the host. Provider demand belongs to real owners;
// editing settings alone leaves Provider Off when no owner requests Daniel NR.
// Success is file delivery, not acknowledgement of a rendered model result.
bool ApplyNrSettings(const Shared::NrSettings& settings);
// Model edits are staged until every old public context has actually retired.
bool RequestNrSettings(const Shared::NrSettings& settings);
std::optional<Shared::NrSettings> RequestedOrWrittenNrSettings();
void SetNrRetirementObserver(void (*callback)());
void NrContextCreated();
void NrContextDestroyed();
std::optional<Shared::NrSettings> WrittenNrSettings();
std::string NrSettingsStatus();
bool FgReady();
std::string NrStatus();
HMODULE NrCarrierModule();
bool NrCarrierHooksReady();
FARPROC GetNrCarrierExport(const char* name);
bool IsNrCarrier(HMODULE module);
// True only for the exact verified carrier path on its loading thread, while
// the original Windows loader is running. Never a basename-wide exemption.
bool IsNrCarrierLoad(std::wstring_view path) noexcept;
// Serialize explicit NR/FG API calls into the shared host. Render NR uses a
// try-lock and skips when another feature is initializing/evaluating.
std::recursive_mutex& ApiMutex();
bool RetainDeviceForNr();
void CaptureLaunchFg(bool selected);
void StartAsync();
bool EnsureStarted();
// Worker only. Wait for this bootstrap attempt or provider cancellation.
bool AwaitFgStartup(std::stop_token stop);
bool PinFgWorker();
bool ProcessTerminating();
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
