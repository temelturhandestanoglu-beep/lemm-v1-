#pragma once
#include "LemmylevniSettingsStore.h"
#include <windows.h>
#include <atomic>
#include <filesystem>

namespace lemmy::store {
inline std::filesystem::path Utf8Path(const std::string& text)
{
    return std::filesystem::path(std::u8string(text.begin(), text.end()));
}
inline bool ReadText(const std::filesystem::path& path, std::string& text, bool& missing)
{
    text.clear(); missing = false;
    const HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                    nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE)
    {
        missing = GetLastError() == ERROR_FILE_NOT_FOUND;
        return missing;
    }
    LARGE_INTEGER size {};
    bool ok = GetFileSizeEx(file, &size) && size.QuadPart >= 0 && size.QuadPart <= 16 * 1024 * 1024;
    if (ok)
    {
        text.resize(static_cast<size_t>(size.QuadPart));
        size_t done = 0;
        while (done < text.size())
        {
            DWORD read = 0;
            if (!ReadFile(file, text.data() + done, static_cast<DWORD>(text.size() - done), &read, nullptr) || !read)
            { ok = false; break; }
            done += read;
        }
    }
    CloseHandle(file);
    if (!ok) text.clear();
    return ok;
}
class WindowsOps final : public Ops
{
    std::filesystem::path path_, temporary_;
    HANDLE mutex_ = nullptr;
    bool locked_ = false, missing_ = false;
public:
    explicit WindowsOps(std::filesystem::path path) : path_(std::move(path)) {}
    ~WindowsOps() override { Discard(); if (locked_) Unlock(); if (mutex_) CloseHandle(mutex_); }
    bool Lock() override
    {
        const auto name = L"Local\\Lemmylevni.Settings." + std::to_wstring(GetCurrentProcessId());
        mutex_ = CreateMutexW(nullptr, FALSE, name.c_str());
        if (!mutex_) return false;
        const auto wait = WaitForSingleObject(mutex_, 1000);
        locked_ = wait == WAIT_OBJECT_0 || wait == WAIT_ABANDONED;
        return locked_;
    }
    void Unlock() override { if (locked_) ReleaseMutex(mutex_); locked_ = false; }
    bool Read(std::string& text, bool& missing) override
    {
        const bool ok = ReadText(path_, text, missing); missing_ = missing; return ok;
    }
    bool Stage(const std::string& text) override
    {
        static std::atomic<unsigned long long> sequence { 0 };
        HANDLE file = INVALID_HANDLE_VALUE;
        for (int attempt = 0; attempt < 16; ++attempt)
        {
            auto candidate = path_;
            candidate += L".tmp." + std::to_wstring(GetCurrentProcessId()) + L"." +
                         std::to_wstring(sequence.fetch_add(1));
            file = CreateFileW(candidate.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
            if (file != INVALID_HANDLE_VALUE) { temporary_ = candidate; break; }
            if (GetLastError() != ERROR_FILE_EXISTS && GetLastError() != ERROR_ALREADY_EXISTS) return false;
        }
        if (file == INVALID_HANDLE_VALUE) return false;
        bool ok = true;
        size_t done = 0;
        while (done < text.size())
        {
            DWORD written = 0;
            if (!WriteFile(file, text.data() + done, static_cast<DWORD>(text.size() - done), &written, nullptr) || !written)
            { ok = false; break; }
            done += written;
        }
        if (ok) ok = FlushFileBuffers(file) != FALSE;
        if (!CloseHandle(file)) ok = false;
        return ok;
    }
    bool Publish() override
    {
        const DWORD flags = MOVEFILE_WRITE_THROUGH | (missing_ ? 0 : MOVEFILE_REPLACE_EXISTING);
        const bool ok = MoveFileExW(temporary_.c_str(), path_.c_str(), flags) != FALSE;
        if (ok) temporary_.clear();
        return ok;
    }
    void Discard() override { if (!temporary_.empty()) DeleteFileW(temporary_.c_str()); temporary_.clear(); }
};
inline bool Save(const std::filesystem::path& path,
                 const std::vector<std::pair<std::string, std::string>>& changes)
{
    WindowsOps ops(path); return Commit(ops, changes);
}
} // namespace lemmy::store
