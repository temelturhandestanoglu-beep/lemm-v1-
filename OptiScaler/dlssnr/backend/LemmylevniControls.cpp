#include "LemmylevniControlsSettings.h"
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
std::filesystem::path File()
{
    const auto& roots = StorageRoots();
    return mochi::storage::Usable(roots) ? roots.data / L"dlssnr-amd.ini" : std::filesystem::path {};
}
}
Options Read()
{
    std::string text; bool missing = false;
    const auto file = File();
    if (file.empty() || !lemmy::store::ReadText(file, text, missing)) text.clear();
    return ReadOptions(text);
}
bool Write(const Options& options)
{
    const auto updates = Updates(options, nullptr);
    const auto file = File();
    return updates && !file.empty() && lemmy::store::Save(file, *updates);
}
bool WriteChanges(const Options& options, const Options& baseline)
{
    const auto updates = Updates(options, &baseline);
    const auto file = File();
    return updates && !file.empty() && lemmy::store::Save(file, *updates);
}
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
