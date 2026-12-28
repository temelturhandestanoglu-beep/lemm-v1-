#pragma once
#include <atomic>
#include <charconv>
#include <cstdint>
#include <cwchar>

// OpenNR-OptiScaler 484649c8bc4 / c782f738f6c (GPL-3.0): retain crash and
// device loss evidence. Write one independent record at the event, so an
// async logger, short session or second process cannot truncate it on startup.
namespace Fault222
{
using Tick = std::uint64_t;
static_assert(std::atomic<Tick>::is_always_lock_free);

struct Line
{
    char data[1024];
    unsigned size = 0;

    void Text(const char* s) noexcept
    {
        while (*s && size < sizeof(data))
            data[size++] = *s++;
    }
    void Number(Tick n, int base = 10) noexcept
    {
        auto r = std::to_chars(data + size, data + sizeof(data), n, base);
        if (r.ec == std::errc())
            size = static_cast<unsigned>(r.ptr - data);
    }
};

// Feature creation and release are infrequent. Do not wait for an event
// that is being published by the caller of the exception callback itself.
struct Journal
{
    static constexpr unsigned slots = 8;
    struct Entry
    {
        std::atomic<Tick> sequence { 0 }, ms { 0 }, info { 0 };
    };
    Entry entry[slots];
    std::atomic<Tick> last { 0 };

    void Feature(Tick now, unsigned api, unsigned feature, unsigned id, bool create) noexcept
    {
        const Tick ticket = ++last;
        auto& item = entry[ticket % slots];
        auto previous = item.sequence.load();
        if ((previous & 1) || previous >= ticket * 2 || !item.sequence.compare_exchange_strong(previous, ticket * 2 - 1))
            return;
        item.ms = now;
        item.info = id | (Tick(feature & 0xffff) << 32) | (Tick(api & 0xff) << 48) | (Tick(create) << 56);
        item.sequence = ticket * 2;
    }

    void Format(Line& line, bool exception, Tick now, unsigned pid, unsigned tid, unsigned code,
                unsigned reason, Tick created, Tick offset) const noexcept
    {
        line.Text("tick_ms="); line.Number(now);
        line.Text(" pid="); line.Number(pid);
        line.Text(" tid="); line.Number(tid);
        line.Text(exception ? " exception=0x" : " HRESULT=0x"); line.Number(code, 16);
        line.Text(exception ? " module_offset=0x" : " GetDeviceRemovedReason=0x");
        line.Number(exception ? offset : reason, 16);
        line.Text(" device_age_ms=");
        if (created && created <= now)
            line.Number(now - created);
        else
            line.Text("unknown");
        line.Text("\r\n");

        const Tick end = last.load();
        for (Tick ticket = end < slots ? 1 : end - slots + 1; ticket <= end; ++ticket)
        {
            const auto& item = entry[ticket % slots];
            if (item.sequence.load() != ticket * 2)
                continue;
            const Tick time = item.ms.load(), bits = item.info.load();
            if (item.sequence.load() != ticket * 2)
                continue;
            line.Text("  "); line.Number(time);
            line.Text((bits >> 56) ? " + api=" : " - api="); line.Number((bits >> 48) & 0xff);
            line.Text(" id="); line.Number(bits & 0xffffffff);
            if (bits >> 56)
            {
                line.Text(" feature="); line.Number((bits >> 32) & 0xffff);
            }
            line.Text("\r\n");
        }
    }
};

#ifdef _WIN32
using OpenGetter = decltype(&CreateFileW) (*)();
inline OpenGetter original = nullptr;
inline Journal journal;
inline wchar_t path[1024] {};
inline std::uintptr_t moduleBase = 0;
inline unsigned moduleSize = 0;
inline void* handler = nullptr;
inline std::atomic<bool> seenException { false }, seenRemoval { false };
inline constexpr GUID bornGuid = { 0xb9ba33c5, 0xc3af, 0x4a40, { 0x88, 0xa4, 0x0d, 0x4b, 0xdc, 0x00, 0x3b, 0x98 } };

template <typename Device> Tick Birth(Device* device)
{
    Tick created = 0;
    UINT size = sizeof(created);
    if (SUCCEEDED(device->GetPrivateData(bornGuid, &size, &created)) && size == sizeof(created))
        return created;
    return 0;
}

template <typename Device> void NoteDevice(Device* device)
{
    if (device && !Birth(device))
    {
        const Tick now = GetTickCount64();
        device->SetPrivateData(bornGuid, sizeof(now), &now);
    }
}

inline void Save(bool exception, unsigned code, unsigned reason, Tick created, Tick offset) noexcept
{
    auto& seen = exception ? seenException : seenRemoval;
    if (!path[0] || seen.exchange(true))
        return;

    Line line;
    journal.Format(line, exception, GetTickCount64(), GetCurrentProcessId(), GetCurrentThreadId(),
                   code, reason, created, offset);
    // One append-only write. No spdlog, stack walk, DRED scan, heap or GPU call.
    // The normal hook consults Config and constructs paths. Read the
    // trampoline at use time, since hooks can be installed after Start.
    const auto raw = original ? original() : nullptr;
    const auto open = raw ? raw : &CreateFileW;
    HANDLE file = open(path, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr,
                       OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file != INVALID_HANDLE_VALUE)
    {
        DWORD written = 0;
        WriteFile(file, line.data, line.size, &written, nullptr);
        CloseHandle(file);
    }
}

template <typename Device> void Removed(Device* device, HRESULT result, HRESULT reason)
{
    if (FAILED(reason) || FAILED(result))
        Save(false, static_cast<unsigned>(result), static_cast<unsigned>(reason), Birth(device), 0);
}

inline LONG WINAPI Observe(EXCEPTION_POINTERS* p)
{
    // A first-chance exception may still be handled. Record only serious
    // faults in this module, and never consume the game's exception.
    if (p && p->ExceptionRecord)
    {
        const auto* e = p->ExceptionRecord;
        const auto offset = reinterpret_cast<std::uintptr_t>(e->ExceptionAddress) - moduleBase;
        if (offset < moduleSize && (e->ExceptionCode == EXCEPTION_ACCESS_VIOLATION ||
                                    e->ExceptionCode == EXCEPTION_ILLEGAL_INSTRUCTION ||
                                    e->ExceptionCode == EXCEPTION_IN_PAGE_ERROR))
            Save(true, e->ExceptionCode, 0, 0, offset);
    }
    return EXCEPTION_CONTINUE_SEARCH;
}

inline void Start(HMODULE module, OpenGetter getOriginal = nullptr)
{
    if (handler)
        return;
    const auto length = GetModuleFileNameW(module, path, 1024);
    auto slash = length && length < 1024 ? wcsrchr(path, L'\\') : nullptr;
    constexpr wchar_t name[] = L"OptiScaler.crash.log";
    if (!slash || slash + 1 - path > 1024 - static_cast<int>(sizeof(name) / sizeof(wchar_t)))
    {
        path[0] = 0;
        return;
    }
    std::wmemcpy(slash + 1, name, sizeof(name) / sizeof(wchar_t));
    original = getOriginal;
    moduleBase = reinterpret_cast<std::uintptr_t>(module);
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(module);
    moduleSize = reinterpret_cast<const IMAGE_NT_HEADERS*>(moduleBase + dos->e_lfanew)->OptionalHeader.SizeOfImage;
    handler = AddVectoredExceptionHandler(0, Observe);
}

inline void Stop()
{
    if (handler)
    {
        RemoveVectoredExceptionHandler(handler);
        handler = nullptr;
    }
}
#endif
}
