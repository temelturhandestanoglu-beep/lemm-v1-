#pragma once
#include "LemmylevniModelChoice.h"
#include <optional>
#include <memory>
#include "mochizuki_runtime/MochizukiStorageRoots.h"
#include "mochizuki_runtime/MochizukiSettingsMigration.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_lemmy_fast.hpp"

namespace DlssNr::LemmylevniControls
{
struct Options
{
    nr::lemmy_fast::Settings fast;
    int model = 0; // 0: Small FP8, 2: Silver Aardwold; retired input indices are normalized.
    int warmup = 0;
    int interleaved = 0;       // Lemmylevni 1.4.9: [Network] Interleaved Passes, 0 off or 2..8
    int interleavedPreset = 1; // [Network] Interleaved Preset, 1 or 2
    bool optimizedWanted = false; // Stored preference, including when the active network cannot use it.
    uint32_t networkChoice = 0, optimizedLayers = UINT32_MAX;
    bool officialModelExplicit = false;
};
struct MenuSettings {
    std::string document;
    mochi::settings110::RouteRequest route;
    Options options;
    std::optional<bool> originalInstalled;
};
// Track only successful revision CAS operations inside this writer's synchronous
// notifications. An intervening revision on another thread breaks the chain.
class MenuWriteRevision {
    inline static thread_local MenuWriteRevision* active=nullptr;
    MenuWriteRevision* previous;
public:
    uint64_t generation;
    explicit MenuWriteRevision(uint64_t initial) : previous(active), generation(initial) { active=this; }
    ~MenuWriteRevision() { active=previous; }
    MenuWriteRevision(const MenuWriteRevision&)=delete;
    static void Advanced(uint64_t before) noexcept {
        if(active && before!=UINT64_MAX && active->generation==before) ++active->generation;
    }
};
std::shared_ptr<const MenuSettings> ObserveMenuSettings();
Options Read();
std::optional<Options> TryReadObservedOptions();
// Menu rendering can observe the first selected root without initiating resolution.
class ObserveStorageRoots {
    inline static thread_local bool observing=false;
    bool previous;
public:
    ObserveStorageRoots() : previous(observing) { observing=true; }
    ~ObserveStorageRoots() { observing=previous; }
    ObserveStorageRoots(const ObserveStorageRoots&)=delete;
    static bool Active() { return observing; }
};
mochi::storage::Roots StorageRoots();
bool Write(const Options& options);
bool WriteChanges(const Options& options, const Options& baseline);
bool OriginalModelInstalled();
// One-time semantic migration, called by the route owner before native initialization.
bool EnsureMochi010Settings(std::string& error);
bool ReadNativeConfig(std::string& text,std::string& error);
bool SaveNativeConfig(const std::string& expected,const std::string& edited,std::string& error);
bool SelectNativeAdapter(const char* preference,std::string& error);
mochi::settings110::RouteRequest NativeRouteRequest();
} // namespace DlssNr::LemmylevniControls
