#pragma once
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>
using DWORD = std::uint32_t;
using HANDLE = void*;
using BOOL = int;
constexpr BOOL FALSE = 0;
constexpr DWORD PAGE_READWRITE = 4, FILE_MAP_READ = 4, FILE_MAP_WRITE = 2, ERROR_ALREADY_EXISTS = 183;
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-1))
namespace WinBoundary
{
struct alignas(64) Storage { std::array<std::byte, 320> bytes {}; };
struct Handle { std::shared_ptr<Storage> storage; };
inline std::unordered_map<std::wstring, std::weak_ptr<Storage>> named;
inline std::unordered_map<void*, std::vector<std::shared_ptr<Storage>>> views;
inline thread_local DWORD error = 0, thread = 43;
inline DWORD process = 42;
inline std::uint64_t now = 1000;
inline unsigned creates = 0, opens = 0, handles = 0;
}
inline DWORD GetLastError() { return WinBoundary::error; }
inline void SetLastError(DWORD value) { WinBoundary::error = value; }
inline DWORD GetCurrentProcessId() { return WinBoundary::process; }
inline DWORD GetCurrentThreadId() { WinBoundary::error=888; return WinBoundary::thread; }
inline std::uint64_t GetTickCount64() { WinBoundary::error=999; return WinBoundary::now; }
inline HANDLE CreateFileMappingW(HANDLE file, void* security, DWORD flags, DWORD high, DWORD bytes, const wchar_t* name)
{
    using namespace WinBoundary;
    assert(file == INVALID_HANDLE_VALUE && !security && flags == PAGE_READWRITE && high == 0 && bytes == 320);
    ++creates;
    auto storage = named[name].lock();
    error = storage ? ERROR_ALREADY_EXISTS : 0;
    if (!storage) { storage = std::make_shared<Storage>(); named[name] = storage; }
    ++handles;
    return new Handle{storage};
}
inline HANDLE OpenFileMappingW(DWORD flags, BOOL inherit, const wchar_t* name)
{
    using namespace WinBoundary;
    assert(flags == (FILE_MAP_READ|FILE_MAP_WRITE) && !inherit);
    ++opens;
    auto storage = named[name].lock();
    if (!storage) { error = 2; return nullptr; }
    ++handles;
    return new Handle{storage};
}
inline void* MapViewOfFile(HANDLE handle, DWORD flags, DWORD high, DWORD low, std::size_t bytes)
{
    using namespace WinBoundary;
    assert(flags == (FILE_MAP_READ|FILE_MAP_WRITE) && !high && !low && bytes == 320);
    auto storage = static_cast<Handle*>(handle)->storage;
    auto* address = storage->bytes.data();
    views[address].push_back(storage);
    return address;
}
inline BOOL UnmapViewOfFile(const void* view)
{
    auto found = WinBoundary::views.find(const_cast<void*>(view));
    assert(found != WinBoundary::views.end() && !found->second.empty());
    found->second.pop_back();
    if (found->second.empty()) WinBoundary::views.erase(found);
    return 1;
}
inline BOOL CloseHandle(HANDLE handle)
{
    delete static_cast<WinBoundary::Handle*>(handle);
    --WinBoundary::handles;
    return 1;
}
