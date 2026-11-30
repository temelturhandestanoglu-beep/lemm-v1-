#pragma once
#include <filesystem>

namespace Lemmylevni::Logging
{
// One path policy for the logger and the explicitly requested measurement file.
inline std::filesystem::path FilePath(std::filesystem::path configured,
                                     const std::filesystem::path& executable)
{
    if (!configured.has_parent_path() && !configured.is_absolute())
        return executable.parent_path() / (configured.has_filename() ? configured : std::filesystem::path(L"OptiScaler.log"));
    if (std::filesystem::is_directory(configured))
        configured /= L"OptiScaler.log";
    if (!std::filesystem::is_directory(configured.parent_path()))
        configured = executable.parent_path() / L"OptiScaler.log";
    return configured;
}
}
