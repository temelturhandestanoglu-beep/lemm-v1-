#pragma once
#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <mutex>
#include <optional>
#include <string>
#ifdef _WIN32
// Do not introduce min/max macros into later control headers, or change the caller's NOMINMAX state.
#pragma push_macro("NOMINMAX")
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#pragma pop_macro("NOMINMAX")
#endif

namespace mochi::storage {
namespace fs = std::filesystem;
enum class Entry { Missing, Directory, Invalid };

// Shared by the host and runtime without changing OptiScaler's global path helpers.
// The callback has GetModuleFileNameW's bounded-buffer return contract.
template<class Query> std::wstring ModuleFileName(Query&& query)
{
    std::wstring file(260, L'\0');
    for (;;) {
        const auto size = query(file.data(), static_cast<std::uint32_t>(file.size()));
        if (!size) return {};
        if (size < file.size()) { file.resize(size); return file; }
        if (file.size() >= 65536) return {};
        file.resize(std::min<std::size_t>(file.size() * 2, 65536));
    }
}

inline std::wstring ParentDirectory(const std::wstring& file)
{
    const auto slash = file.find_last_of(L"\\/");
    // Keep the separator: C:\\file.dll must produce C:\\, never drive-relative C:.
    return slash == std::wstring::npos ? std::wstring {} : file.substr(0, slash + 1);
}

inline fs::path Normalize(fs::path path)
{
    path = path.lexically_normal();
    while (!path.has_filename() && path != path.root_path()) path = path.parent_path();
    return path;
}

inline Entry DirectoryEntry(const fs::path& path)
{
#ifdef _WIN32
    const auto attributes = GetFileAttributesW(path.c_str());
    if (attributes == INVALID_FILE_ATTRIBUTES) {
        const auto error = GetLastError();
        return error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND ? Entry::Missing : Entry::Invalid;
    }
    return (attributes & FILE_ATTRIBUTE_DIRECTORY) && !(attributes & FILE_ATTRIBUTE_REPARSE_POINT)
        ? Entry::Directory : Entry::Invalid;
#else
    std::error_code error;
    const auto status = fs::symlink_status(path, error);
    if (status.type() == fs::file_type::not_found || error == std::errc::no_such_file_or_directory)
        return Entry::Missing;
    return !error && fs::is_directory(status) && !fs::is_symlink(status) ? Entry::Directory : Entry::Invalid;
#endif
}

inline bool PlainRoot(const fs::path& root)
{
    if (root.empty() || !root.is_absolute()) return false;
    for (const auto& part : root.relative_path()) if (part == "." || part == "..") return false;
    // These are known module/EXE parents. A Steam library junction in their
    // ancestry is supported; only the owned dlssnr-amd entry is refused below.
    std::error_code error;
    return fs::is_directory(root, error) && !error;
}

inline bool SamePath(const fs::path& left, const fs::path& right)
{
    if (left.empty() || right.empty()) return false;
#ifdef _WIN32
    const auto a = Normalize(left).native(), b = Normalize(right).native();
    return CompareStringOrdinal(a.c_str(), static_cast<int>(a.size()), b.c_str(), static_cast<int>(b.size()), TRUE) == CSTR_EQUAL;
#else
    return Normalize(left) == Normalize(right);
#endif
}

struct Roots {
    fs::path module, data;
    bool valid = false;
};

inline bool Usable(const Roots& roots)
{
    return roots.valid && PlainRoot(roots.module) && PlainRoot(roots.data) &&
        DirectoryEntry(roots.data / L"dlssnr-amd") != Entry::Invalid;
}

// Only the current process's module and executable parents are candidates.
// A present but unsafe local entry is never hidden by an executable fallback.
inline Roots Resolve(const fs::path& module, const fs::path& executable)
{
    Roots roots {Normalize(module), Normalize(module), false};
    if (!PlainRoot(module)) return roots;
    const auto local = DirectoryEntry(module / L"dlssnr-amd");
    if (local == Entry::Invalid) return roots;
    if (local == Entry::Directory) { roots.valid = true; return roots; }
    if (!PlainRoot(executable)) return roots;
    const auto fallback = DirectoryEntry(executable / L"dlssnr-amd");
    if (fallback == Entry::Invalid) return roots;
    if (fallback == Entry::Directory) roots.data = Normalize(executable);
    roots.valid = true; // No data yet: retain the ordinary module-root default.
    return roots;
}

// One runtime DLL owns one root for its process lifetime. Early logging/data
// access consumes that decision too; Create cannot silently replace it later.
class Binding {
    std::mutex mutex_;
    std::optional<Roots> roots_;
public:
    Roots Read(const fs::path& module, const fs::path& executable)
    {
        std::lock_guard lock(mutex_);
        if (!roots_) {
            auto next = Resolve(module, executable);
            if (!next.valid) return next; // A failed access did not consume a data root.
            roots_ = std::move(next);
        }
        return *roots_;
    }

    bool Bind(const fs::path& module, const fs::path& executable, const fs::path* requested = nullptr) noexcept
    {
        try {
            if (requested && (!PlainRoot(*requested) ||
                (!SamePath(*requested, module) && !SamePath(*requested, executable)))) return false;
            std::lock_guard lock(mutex_);
            if (roots_) {
                return SamePath(roots_->module, module) && (!requested || SamePath(roots_->data, *requested)) && Usable(*roots_);
            }
            Roots next = requested ? Roots {Normalize(module), Normalize(*requested), true} : Resolve(module, executable);
            if (!Usable(next)) return false;
            roots_.emplace(std::move(next));
            return true;
        } catch (...) { return false; }
    }
};
} // namespace mochi::storage
