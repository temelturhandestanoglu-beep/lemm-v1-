#include "LemmylevniControlsSettings.h"
#include "ObservedNrOptions.h"
#include "Selector.h"
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include <Util.h>
#include <filesystem>

namespace DlssNr::LemmylevniControls {
mochi::storage::Roots StorageRoots()
{
    static const std::filesystem::path module = [] {
        HMODULE self = nullptr;
        GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                          reinterpret_cast<LPCWSTR>(&StorageRoots), &self);
        if (!self) return std::wstring {};
        return mochi::storage::ParentDirectory(mochi::storage::ModuleFileName([self](wchar_t* buffer, uint32_t capacity) {
            return GetModuleFileNameW(self, buffer, capacity);
        }));
    }();
    static const std::filesystem::path executable = mochi::storage::ParentDirectory(
        mochi::storage::ModuleFileName([](wchar_t* buffer, uint32_t capacity) {
            return GetModuleFileNameW(nullptr, buffer, capacity);
        }));
    static mochi::storage::Binding roots;
    return roots.Read(module, executable);
}
namespace {
ObservedNrOptions observed;
std::filesystem::path File()
{
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) ? roots.data / L"dlssnr-amd.ini" : std::filesystem::path {};
}
}
Options Read()
{
    const auto epoch=observed.BeginRead();
    std::string text;
    bool missing=false;
    const auto file=File();
    const bool ok=!file.empty() && lemmy::store::ReadText(file,text,missing);
    auto options=ReadOptions(text);
    observed.EndRead(epoch,ok && !missing && text.find('\0')==std::string::npos ? std::optional(options) : std::nullopt);
    return options;
}
std::optional<Options> TryReadObservedOptions() { return observed.Read(); }

static bool SaveObserved(const Options& options, const Options* baseline)
{
    const auto updates=Updates(options,baseline);
    const auto file=File();
    if (!updates || file.empty()) return false;
    if (updates->empty()) return true;
    const auto previous = observed.Read();
    const bool saved = observed.Write([&](std::string& committed) {
        lemmy::store::WindowsOps ops(file);
        return lemmy::store::Commit(ops,*updates,&committed);
    },ReadOptions);
    if (saved && (baseline ? baseline->model != options.model : !previous || previous->model != options.model))
        Backend::ModelChanged(Backend::Kind::Mochizuki);
    return saved;
}
bool Write(const Options& options) { return SaveObserved(options,nullptr); }
bool WriteChanges(const Options& options, const Options& baseline) { return SaveObserved(options,&baseline); }
bool OriginalModelInstalled()
{
    std::error_code error;
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) &&
        std::filesystem::is_regular_file(nr::model_paths::base(roots.data / L"dlssnr-amd", false), error);
}
bool Int4ModelInstalled()
{
    const auto& roots = StorageRoots();
    if (!mochi::storage::Usable(roots)) return false;
    const auto root = roots.data / L"dlssnr-amd";
    std::error_code error;
    return std::filesystem::is_regular_file(root / L"dlssnr-int4.bin", error) &&
           std::filesystem::file_size(root / L"dlssnr-int4.bin", error) > 0 && !error &&
           std::filesystem::is_regular_file(root / L"int4" / L"settings.txt", error) &&
           std::filesystem::is_directory(root / L"int4" / L"shaders" / L"temporal", error) &&
           std::filesystem::is_directory(root / L"int4" / L"vit", error) &&
           std::filesystem::is_directory(root / L"aco" / L"int4" / L"records", error);
}
} // namespace DlssNr::LemmylevniControls
