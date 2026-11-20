#pragma once
#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"
#include "mochizuki_runtime/LemmylevniSettingsStore.h"
#ifdef _WIN32
#include "mochizuki_runtime/LemmylevniSettingsWin.h"
#endif
#include <cstdint>
#include <filesystem>
#include <fstream>

namespace DlssNr::Backend::Assets
{
struct ModelSelection
{
    std::filesystem::path base;
    bool classic = false;
    bool int4 = false;
    int networkModel = lemmy::kOld;
    bool classicAvailable = false;
    std::filesystem::file_type modelDirectoryType = std::filesystem::file_type::none;
    std::filesystem::file_type int4Type = std::filesystem::file_type::none;
    std::filesystem::file_type baseType = std::filesystem::file_type::none;
    bool operator==(const ModelSelection&) const = default;
};

inline lemmy::Settings ReadNetworkSettings(const std::filesystem::path& ini)
{
    std::string text;
#ifdef _WIN32
    bool missing = false;
    lemmy::store::ReadText(ini, text, missing);
#else
    // Portable receipt validation uses the same 16 MiB limit as the runtime reader.
    std::ifstream file(ini, std::ios::binary | std::ios::ate);
    const auto bytes = file.tellg();
    if (bytes > 0 && bytes <= 16 * 1024 * 1024)
    {
        text.resize(static_cast<size_t>(bytes));
        file.seekg(0);
        if (!file.read(text.data(), bytes)) text.clear();
    }
#endif
    return lemmy::Parse(lemmy::document::Lines(text));
}

inline ModelSelection ResolveModelSelection(const std::filesystem::path& root, bool original, bool int4)
{
    const auto data = root / L"dlssnr-amd";
    const auto base = nr::model_paths::base(data, false);
    std::error_code error;
    ModelSelection selection;
    selection.int4 = int4;
    selection.classic = original || int4;
    if (!selection.classic)
    {
        auto settings = ReadNetworkSettings(root / L"dlssnr-amd.ini");
#ifdef _WIN32
        // Match lemmy::File::Read, including the attributes of a legacy reparse point.
        const auto attributes = GetFileAttributesW(base.c_str());
        settings.oldAvailable = attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_DIRECTORY);
#else
        const auto entry = std::filesystem::symlink_status(base, error);
        settings.oldAvailable = std::filesystem::exists(entry) && !std::filesystem::is_directory(base, error);
#endif
        selection.networkModel = settings.model;
        selection.classicAvailable = settings.oldAvailable;
        selection.classic = settings.Effective() == lemmy::kOld;
    }
    selection.base = selection.classic ? base : nr::model_paths::base(data, true);
    selection.modelDirectoryType = std::filesystem::symlink_status(data, error).type();
    selection.baseType = std::filesystem::symlink_status(selection.base, error).type();
    if (int4) selection.int4Type = std::filesystem::symlink_status(data / L"dlssnr-int4.bin", error).type();
    return selection;
}

// Watch only while a manual validation result is displayed. Compare the actual
// resolved file so an alias change or a previously missing file invalidates it.
class ModelSelectionWatch
{
    ModelSelection checked_;
    bool original_ = false;
    std::uint64_t lastPoll_ = 0;

public:
    const ModelSelection& Refresh(const std::filesystem::path& root, bool original, bool int4, std::uint64_t now)
    {
        checked_ = ResolveModelSelection(root, original, int4);
        original_ = original;
        lastPoll_ = now;
        return checked_;
    }

    bool Changed(const std::filesystem::path& root, bool original, bool int4, std::uint64_t now)
    {
        if (original != original_ || int4 != checked_.int4) return true;
        if (now - lastPoll_ < 1000) return false;
        lastPoll_ = now;
        return checked_ != ResolveModelSelection(root, original, int4);
    }
};
}
