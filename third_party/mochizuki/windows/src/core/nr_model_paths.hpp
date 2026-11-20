#pragma once
// v0.0.9 names the two unchanged base-model packs by their network codenames.
// Existing Lemmylevni installs retain their selected legacy files and file pins.
#include <filesystem>
#include <system_error>

namespace nr::model_paths {
inline std::filesystem::path base(const std::filesystem::path& data, bool small_model) {
    const auto legacy = data / (small_model ? "dlssnr-small.bin" : "dlssnr.bin");
    std::error_code error;
    // An existing legacy path, including an unreadable/non-file one, must not
    // silently switch the user's selected data to another file.
    // Inspect the entry itself so a dangling legacy link is preserved too.
    const auto legacy_status = std::filesystem::symlink_status(legacy, error);
    if (std::filesystem::exists(legacy_status) ||
        (error && error != std::errc::no_such_file_or_directory)) return legacy;
    const auto current = data / (small_model ? "CC_SMALL_FP8.bin" : "CC_SILVER_AARDWOLD.bin");
    if (std::filesystem::is_regular_file(current, error)) return current;
    return legacy; // preserve existing missing-model fallback and diagnostics
}
} // namespace nr::model_paths
