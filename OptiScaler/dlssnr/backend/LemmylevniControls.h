#pragma once
#include "LemmylevniModelChoice.h"
#include <optional>
#include "mochizuki_runtime/MochizukiStorageRoots.h"
#include "mochizuki_runtime/MochizukiSettingsMigration.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_lemmy_fast.hpp"

namespace DlssNr::LemmylevniControls
{
struct Options
{
    nr::lemmy_fast::Settings fast;
    int model = 0; // Small, EXPERIMENTAL, original 310.8, original INT4 Mixed
    int warmup = 0;
    int interleaved = 0;       // Lemmylevni 1.4.9: [Network] Interleaved Passes, 0 off or 2..8
    int interleavedPreset = 1; // [Network] Interleaved Preset, 1 or 2
    bool optimizedWanted = false; // Stored preference, including when the active network cannot use it.
};
Options Read();
std::optional<Options> TryReadObservedOptions();
mochi::storage::Roots StorageRoots();
bool Write(const Options& options);
bool WriteChanges(const Options& options, const Options& baseline);
bool OriginalModelInstalled();
bool Int4ModelInstalled();
// One-time semantic migration, called by the route owner before native initialization.
bool EnsureMochi010Settings(std::string& error);
bool ReadNativeConfig(std::string& text,std::string& error);
bool SaveNativeConfig(const std::string& expected,const std::string& edited,std::string& error);
bool SelectNativeAdapter(const char* preference,std::string& error);
mochi::settings110::RouteRequest NativeRouteRequest();
} // namespace DlssNr::LemmylevniControls
