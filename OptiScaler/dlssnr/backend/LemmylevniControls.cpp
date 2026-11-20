#include "LemmylevniControlsSettings.h"
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include <Util.h>
#include <filesystem>

namespace DlssNr::LemmylevniControls {
namespace {
std::filesystem::path File() { return Util::DllPath().parent_path() / L"dlssnr-amd.ini"; }
}
Options Read()
{
    std::string text; bool missing = false;
    if (!lemmy::store::ReadText(File(), text, missing)) text.clear();
    return ReadOptions(text);
}
bool Write(const Options& options)
{
    const auto updates = Updates(options, nullptr);
    return updates && lemmy::store::Save(File(), *updates);
}
bool WriteChanges(const Options& options, const Options& baseline)
{
    const auto updates = Updates(options, &baseline);
    return updates && lemmy::store::Save(File(), *updates);
}
bool OriginalModelInstalled()
{
    std::error_code error;
    return std::filesystem::is_regular_file(nr::model_paths::base(Util::DllPath().parent_path() / L"dlssnr-amd", false), error);
}
bool Int4ModelInstalled()
{
    const auto root = Util::DllPath().parent_path() / L"dlssnr-amd";
    std::error_code error;
    return std::filesystem::is_regular_file(root / L"dlssnr-int4.bin", error) &&
           std::filesystem::file_size(root / L"dlssnr-int4.bin", error) > 0 && !error &&
           std::filesystem::is_regular_file(root / L"int4" / L"settings.txt", error) &&
           std::filesystem::is_directory(root / L"int4" / L"shaders" / L"temporal", error) &&
           std::filesystem::is_directory(root / L"int4" / L"vit", error) &&
           std::filesystem::is_directory(root / L"aco" / L"int4" / L"records", error);
}
} // namespace DlssNr::LemmylevniControls
