#pragma once
#include "PresentationObservation.h"

#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <bcrypt.h>
#include <sddl.h>
#include <atomic>
#include <filesystem>
#include <string>
#include <string_view>
#include <vector>
#if defined(_MSC_VER)
#pragma comment(lib, "advapi32.lib")
#pragma comment(lib, "bcrypt.lib")
#endif

namespace Lemmylevni::Telemetry::Presentation
{
namespace Win32Transport
{
class Handle final
{
    HANDLE value = nullptr;
  public:
    Handle() = default;
    explicit Handle(HANDLE h) : value(h) {}
    ~Handle() { Reset(); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    HANDLE Get() const { return value; }
    HANDLE Release() { const auto h = value; value = nullptr; return h; }
    void Reset(HANDLE h = nullptr)
    {
        if (value && value != INVALID_HANDLE_VALUE) CloseHandle(value);
        value = h;
    }
};
inline std::uint64_t QpcNow()
{
    LARGE_INTEGER q {}; return QueryPerformanceCounter(&q) && q.QuadPart > 0 ? std::uint64_t(q.QuadPart) : 0;
}
inline std::uint64_t QpcFrequency()
{
    LARGE_INTEGER q {}; return QueryPerformanceFrequency(&q) && q.QuadPart > 0 ? std::uint64_t(q.QuadPart) : 0;
}
inline bool CreationTime(HANDLE process, std::uint64_t& result)
{
    FILETIME created {}, exited {}, kernel {}, user {};
    if (!GetProcessTimes(process, &created, &exited, &kernel, &user)) return false;
    result = (std::uint64_t(created.dwHighDateTime) << 32) | created.dwLowDateTime;
    return result != 0;
}
inline bool OpenVerifiedProcess(std::uint32_t pid, std::uint64_t creationTime, Handle& process, DWORD& error)
{
    process.Reset(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, pid));
    if (!process.Get()) { error = GetLastError(); return false; }
    std::uint64_t actual = 0;
    if (!CreationTime(process.Get(), actual)) { error = GetLastError(); process.Reset(); return false; }
    if (actual != creationTime || WaitForSingleObject(process.Get(), 0) != WAIT_TIMEOUT)
    { error = ERROR_INVALID_PARAMETER; process.Reset(); return false; }
    return true;
}
inline bool WindowBelongsTo(std::uint64_t hwnd, std::uint32_t pid)
{
    if (!hwnd) return true;
    const auto handle = reinterpret_cast<HWND>(static_cast<UINT_PTR>(hwnd));
    // HWNDs are OS handles, not swapchain pointers. Never truncate a supplied
    // native swapchain pointer when a 32-bit game targets a 64-bit presenter.
    if (std::uint64_t(reinterpret_cast<UINT_PTR>(handle)) != hwnd) return false;
    DWORD owner = 0;
    return GetWindowThreadProcessId(handle, &owner) && owner == pid;
}
inline std::wstring Hex(std::uint64_t n)
{
    std::wstring s(16, L'0');
    for (unsigned i = 0; i < 16; ++i) s[15-i] = L"0123456789abcdef"[(n >> (i*4)) & 15];
    return s;
}
inline std::wstring Quote(std::wstring_view value)
{
    std::wstring result = L"\"";
    std::size_t slashes = 0;
    for (wchar_t c : value)
    {
        if (c == L'\\') { ++slashes; continue; }
        result.append(c == L'\"' ? slashes*2+1 : slashes, L'\\');
        slashes = 0; result.push_back(c);
    }
    result.append(slashes*2, L'\\'); result.push_back(L'\"'); return result;
}
inline bool ValidMappingName(std::wstring_view name)
{
    constexpr std::wstring_view prefix = L"Local\\Lemmylevni.PresentData.";
    if (name.size() <= prefix.size() || name.size() > 200 || name.substr(0, prefix.size()) != prefix) return false;
    for (auto c : name.substr(prefix.size()))
        if (!((c >= L'0' && c <= L'9') || (c >= L'a' && c <= L'f') || c == L'.')) return false;
    return true;
}

// Named objects are session-local, unpredictable, and restricted to the current
// user plus SYSTEM. No elevation, network download, shell or broad inherited
// handle table is needed to launch the optional observer child.
class ObjectSecurity final
{
    PSECURITY_DESCRIPTOR descriptor = nullptr;
  public:
    SECURITY_ATTRIBUTES attributes { sizeof(SECURITY_ATTRIBUTES), nullptr, FALSE };
    ~ObjectSecurity() { if (descriptor) LocalFree(descriptor); }
    bool Initialize(DWORD& error)
    {
        HANDLE rawToken = nullptr;
        if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &rawToken)) { error = GetLastError(); return false; }
        Handle token(rawToken);
        DWORD bytes = 0;
        GetTokenInformation(token.Get(), TokenUser, nullptr, 0, &bytes);
        if (!bytes || bytes > 65536) { error = ERROR_INVALID_DATA; return false; }
        std::vector<unsigned char> buffer(bytes);
        if (!GetTokenInformation(token.Get(), TokenUser, buffer.data(), bytes, &bytes)) { error = GetLastError(); return false; }
        LPWSTR sid = nullptr;
        if (!ConvertSidToStringSidW(reinterpret_cast<TOKEN_USER*>(buffer.data())->User.Sid, &sid))
        { error = GetLastError(); return false; }
        const std::wstring sddl = std::wstring(L"D:P(A;;GA;;;SY)(A;;GA;;;") + sid + L")";
        LocalFree(sid);
        if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl.c_str(), SDDL_REVISION_1, &descriptor, nullptr))
        { error = GetLastError(); return false; }
        attributes.lpSecurityDescriptor = descriptor; return true;
    }
};

class Channel final
{
    Handle mapping, stop;
    SharedBlock* block = nullptr;
  public:
    Channel() = default;
    ~Channel() { Close(); }
    Channel(const Channel&) = delete;
    Channel& operator=(const Channel&) = delete;
    SharedBlock* Block() const { return block; }
    HANDLE StopEvent() const { return stop.Get(); }
    HANDLE DetachStopEvent() { return stop.Release(); }
    bool ClaimWriter(std::uint32_t pid)
    {
        return block && pid && InterlockedCompareExchange(reinterpret_cast<volatile LONG*>(&block->writerProcessId),
                                                         static_cast<LONG>(pid), 0) == 0;
    }
    void Close()
    {
        if (block) { UnmapViewOfFile(block); block = nullptr; }
        mapping.Reset(); stop.Reset();
    }
    bool Create(const std::wstring& name, const Request& request, DWORD& error)
    {
        Close();
        if (!ValidMappingName(name)) { error = ERROR_INVALID_NAME; return false; }
        ObjectSecurity security;
        if (!security.Initialize(error)) return false;
        mapping.Reset(CreateFileMappingW(INVALID_HANDLE_VALUE, &security.attributes, PAGE_READWRITE, 0,
                                         static_cast<DWORD>(sizeof(SharedBlock)), name.c_str()));
        const auto mappingError = GetLastError();
        if (!mapping.Get() || mappingError == ERROR_ALREADY_EXISTS)
        { error = mapping.Get() ? ERROR_ALREADY_EXISTS : mappingError; Close(); return false; }
        block = static_cast<SharedBlock*>(MapViewOfFile(mapping.Get(), FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, sizeof(SharedBlock)));
        if (!block) { error = GetLastError(); Close(); return false; }
        InitializeSharedBlock(*block, request);
        stop.Reset(CreateEventW(&security.attributes, TRUE, FALSE, (name+L".Stop").c_str()));
        const auto eventError = GetLastError();
        if (!stop.Get() || eventError == ERROR_ALREADY_EXISTS)
        { error = stop.Get() ? ERROR_ALREADY_EXISTS : eventError; Close(); return false; }
        return true;
    }
    bool Open(const std::wstring& name, std::uint64_t nonceHigh, std::uint64_t nonceLow, Request& request, DWORD& error)
    {
        Close();
        if (!ValidMappingName(name) || (!nonceHigh && !nonceLow)) { error = ERROR_INVALID_PARAMETER; return false; }
        mapping.Reset(OpenFileMappingW(FILE_MAP_READ | FILE_MAP_WRITE, FALSE, name.c_str()));
        if (!mapping.Get()) { error = GetLastError(); return false; }
        block = static_cast<SharedBlock*>(MapViewOfFile(mapping.Get(), FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, sizeof(SharedBlock)));
        if (!block) { error = GetLastError(); Close(); return false; }
        request = block->request;
        if (!HeaderMatches(*block, request) || !ValidSource(request.source) ||
            !request.clientProcessId || !request.clientCreationTime || !ValidFrequency(request.qpcFrequency) ||
            request.nonceHigh != nonceHigh || request.nonceLow != nonceLow)
        { error = ERROR_INVALID_DATA; Close(); return false; }
        stop.Reset(OpenEventW(SYNCHRONIZE, FALSE, (name+L".Stop").c_str()));
        if (!stop.Get()) { error = GetLastError(); Close(); return false; }
        return true;
    }
    bool Read(Snapshot& output) const
    {
        if (!block) return false;
        auto* sequence = reinterpret_cast<volatile LONG64*>(&block->sequence);
        for (unsigned attempt = 0; attempt != 3; ++attempt)
        {
            const auto before = static_cast<std::uint64_t>(InterlockedCompareExchange64(sequence, 0, 0));
            if (!before || (before & 1)) continue;
            MemoryBarrier();
            std::memcpy(&output, &block->snapshot, sizeof(output));
            MemoryBarrier();
            const auto after = static_cast<std::uint64_t>(InterlockedCompareExchange64(sequence, 0, 0));
            if (IsStableSequence(before, after)) return true;
        }
        return false;
    }
    void Publish(const Snapshot& snapshot)
    {
        if (!block) return;
        auto* sequence = reinterpret_cast<volatile LONG64*>(&block->sequence);
        InterlockedIncrement64(sequence);
        MemoryBarrier();
        std::memcpy(&block->snapshot, &snapshot, sizeof(snapshot));
        MemoryBarrier();
        InterlockedIncrement64(sequence);
    }
};
} // namespace Win32Transport

// Start, Poll, Target, Active and CommandLine belong to one UI/control thread.
// RequestStop is thread-safe: it only sets an atomic request and signals an event;
// it never joins, waits for ETW, destroys shared memory or races CloseHandle.
// The instance itself must outlive callers, as with any C++ object.
class Client final
{
    Win32Transport::Channel channel;
    Win32Transport::Handle process;
    Request request {};
    std::wstring mappingName, commandLine;
    std::atomic<ClientStatus> status { ClientStatus::Disabled };
    std::atomic<std::uint32_t> error { 0 }, signalReaders { 0 };
    std::atomic<bool> stopRequested { false };
    std::atomic<HANDLE> signalEvent { nullptr };
    HANDLE retiredEvent = nullptr; // At most one; Start refuses while unreaped.
    std::uint32_t producerPid = 0;
    std::uint64_t producerCreation = 0, lastPublication = 0;

    void ReapSignal()
    {
        if (retiredEvent && signalReaders.load() == 0) { CloseHandle(retiredEvent); retiredEvent = nullptr; }
    }
    void FinishStop()
    {
        signalEvent.exchange(nullptr);
        const auto h = channel.DetachStopEvent();
        // A new channel cannot be started while an older retired event exists.
        if (h) retiredEvent = h;
        channel.Close(); process.Reset(); ReapSignal();
        producerPid = 0; producerCreation = lastPublication = 0;
        status.store(ClientStatus::Stopped);
    }
    bool Fail(ClientStatus state, DWORD code)
    {
        RequestStop(); FinishStop(); stopRequested.store(false);
        error.store(code); status.store(state); return false;
    }
    static ClientStatus Translate(ObserverState state)
    {
        switch (state)
        {
        case ObserverState::Starting: return ClientStatus::Starting;
        case ObserverState::WaitingForStream: return ClientStatus::WaitingForStream;
        case ObserverState::Running: return ClientStatus::Running;
        case ObserverState::AmbiguousStream: return ClientStatus::AmbiguousStream;
        case ObserverState::TargetExited: return ClientStatus::TargetExited;
        case ObserverState::Stopped: return ClientStatus::Stopped;
        case ObserverState::PermissionDenied: return ClientStatus::PermissionDenied;
        case ObserverState::EtwFailure: return ClientStatus::EtwFailure;
        case ObserverState::ProtocolFailure: return ClientStatus::ProtocolMismatch;
        default: return ClientStatus::InternalFailure;
        }
    }
  public:
    Client() = default; // No process, event, thread or ETW session is created here.
    ~Client() { RequestStop(); FinishStop(); }
    Client(const Client&) = delete;
    Client& operator=(const Client&) = delete;

    static bool IdentifyTarget(std::uint32_t pid, std::uint64_t hwnd, std::uint64_t nativeSwapChain,
                               std::uint64_t epoch, SourceIdentity& out)
    {
        out = {};
        if (!pid || !epoch || (!hwnd && !nativeSwapChain) || !Win32Transport::WindowBelongsTo(hwnd, pid)) return false;
        Win32Transport::Handle target(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, pid));
        std::uint64_t creation = 0;
        if (!target.Get() || !Win32Transport::CreationTime(target.Get(), creation) ||
            WaitForSingleObject(target.Get(), 0) != WAIT_TIMEOUT) return false;
        out = {pid, 0, creation, hwnd, nativeSwapChain, epoch}; return true;
    }
    ClientStatus Status() const { return status.load(); }
    std::uint32_t LastError() const { return error.load(); }
    bool Active() const { return channel.Block() != nullptr; }
    const SourceIdentity& Target() const { return request.source; }
    const std::wstring& CommandLine() const { return commandLine; }
    const std::wstring& MappingName() const { return mappingName; }

    void RequestStop() noexcept
    {
        stopRequested.store(true);
        // Seq-cst ordering is intentional: cleanup clears signalEvent before it
        // checks readers, so no caller can use a handle after it is closed.
        signalReaders.fetch_add(1);
        const auto h = signalEvent.load();
        if (h) SetEvent(h);
        signalReaders.fetch_sub(1);
    }
    bool Start(const std::wstring& absoluteExe, SourceIdentity target, bool launchChild = true)
    {
        if (stopRequested.exchange(false)) FinishStop();
        ReapSignal();
        if (Active() || retiredEvent) { status.store(ClientStatus::Busy); return false; }
        error.store(0);
        try
        {
            if (!ValidSource(target) || !Win32Transport::WindowBelongsTo(target.hwnd, target.processId))
                return Fail(ClientStatus::InvalidSource, ERROR_INVALID_PARAMETER);
            DWORD failure = ERROR_SUCCESS;
            Win32Transport::Handle targetProcess;
            if (!Win32Transport::OpenVerifiedProcess(target.processId, target.processCreationTime, targetProcess, failure))
                return Fail(failure == ERROR_ACCESS_DENIED ? ClientStatus::PermissionDenied : ClientStatus::InvalidSource, failure);
            const std::filesystem::path executable(absoluteExe);
            const auto attributes = absoluteExe.empty() ? INVALID_FILE_ATTRIBUTES : GetFileAttributesW(absoluteExe.c_str());
            if (!executable.is_absolute() || attributes == INVALID_FILE_ATTRIBUTES || (attributes & FILE_ATTRIBUTE_DIRECTORY))
                return Fail(ClientStatus::MissingExecutable, ERROR_FILE_NOT_FOUND);
            request = {}; request.source = target;
            request.clientProcessId = GetCurrentProcessId();
            request.qpcFrequency = Win32Transport::QpcFrequency();
            if (!Win32Transport::CreationTime(GetCurrentProcess(), request.clientCreationTime) || !ValidFrequency(request.qpcFrequency))
                return Fail(ClientStatus::InvalidClock, ERROR_INVALID_DATA);
            std::uint64_t nonce[2] {};
            if (BCryptGenRandom(nullptr, reinterpret_cast<PUCHAR>(nonce), static_cast<ULONG>(sizeof(nonce)),
                               BCRYPT_USE_SYSTEM_PREFERRED_RNG) < 0 || (!nonce[0] && !nonce[1]))
                return Fail(ClientStatus::InternalFailure, ERROR_GEN_FAILURE);
            request.nonceHigh = nonce[0]; request.nonceLow = nonce[1];
            mappingName = L"Local\\Lemmylevni.PresentData." + std::to_wstring(request.clientProcessId) + L"." +
                          std::to_wstring(target.processId) + L"." + Win32Transport::Hex(nonce[0]) + Win32Transport::Hex(nonce[1]);
            if (!channel.Create(mappingName, request, failure))
                return Fail(failure == ERROR_ACCESS_DENIED ? ClientStatus::PermissionDenied : ClientStatus::InternalFailure, failure);
            signalEvent.store(channel.StopEvent());
            if (stopRequested.load()) return Fail(ClientStatus::Stopped, ERROR_CANCELLED);
            commandLine = Win32Transport::Quote(absoluteExe) + L" --mapping " + Win32Transport::Quote(mappingName) +
                          L" --nonce-high " + std::to_wstring(nonce[0]) + L" --nonce-low " + std::to_wstring(nonce[1]);
            if (!launchChild) { status.store(ClientStatus::Prepared); return true; }
            auto mutableCommand = commandLine;
            STARTUPINFOW startup {}; startup.cb = sizeof(startup);
            PROCESS_INFORMATION child {};
            const auto directory = executable.parent_path().wstring();
            if (!CreateProcessW(absoluteExe.c_str(), mutableCommand.data(), nullptr, nullptr, FALSE,
                                CREATE_NO_WINDOW, nullptr, directory.c_str(), &startup, &child))
                return Fail(ClientStatus::LaunchFailed, GetLastError());
            Win32Transport::Handle childThread(child.hThread);
            process.Reset(child.hProcess); producerPid = child.dwProcessId;
            if (!Win32Transport::CreationTime(process.Get(), producerCreation))
                return Fail(ClientStatus::ProducerMismatch, GetLastError());
            status.store(ClientStatus::Starting); return true;
        }
        catch (...) { return Fail(ClientStatus::InternalFailure, ERROR_NOT_ENOUGH_MEMORY); }
    }
    bool Poll(Snapshot& out, std::uint64_t nowQpc = 0)
    {
        out = {};
        ReapSignal();
        if (stopRequested.exchange(false)) { FinishStop(); return false; }
        if (!channel.Block()) return false;
        if (!nowQpc) nowQpc = Win32Transport::QpcNow();
        if (!HeaderMatches(*channel.Block(), request)) return Fail(ClientStatus::ProtocolMismatch, ERROR_INVALID_DATA);
        const bool exited = process.Get() && WaitForSingleObject(process.Get(), 0) == WAIT_OBJECT_0;
        Snapshot copy {};
        if (!channel.Read(copy))
        {
            if (exited)
            {
                DWORD code = 0; GetExitCodeProcess(process.Get(), &code);
                error.store(code); status.store(ClientStatus::ObserverExited);
            }
            else if (lastPublication) status.store(ClientStatus::Busy);
            return false;
        }
        if (!producerPid) // An explicitly prepared/manual child still needs a real process identity.
        {
            DWORD failure = 0;
            if (copy.producerProcessId == request.clientProcessId || copy.producerProcessId == request.source.processId ||
                !Win32Transport::OpenVerifiedProcess(copy.producerProcessId, copy.producerCreationTime, process, failure))
                return Fail(ClientStatus::ProducerMismatch, failure ? failure : ERROR_INVALID_DATA);
            producerPid = copy.producerProcessId; producerCreation = copy.producerCreationTime;
        }
        const auto validation = ValidateSnapshot(copy, request, producerPid, producerCreation, lastPublication, nowQpc);
        if (channel.Block()->writerProcessId != producerPid) return Fail(ClientStatus::ProducerMismatch, ERROR_INVALID_DATA);
        if (validation != ReadValidation::Valid && validation != ReadValidation::Stale)
        {
            const auto reason = validation == ReadValidation::InvalidClock ? ClientStatus::InvalidClock :
                validation == ReadValidation::ProducerMismatch ? ClientStatus::ProducerMismatch :
                validation == ReadValidation::SourceMismatch ? ClientStatus::InvalidSource : ClientStatus::ProtocolMismatch;
            return Fail(reason, ERROR_INVALID_DATA);
        }
        lastPublication = copy.publicationSequence;
        out = copy; ApplyFreshness(out, nowQpc);
        error.store(copy.errorCode);
        status.store(Translate(copy.state));
        if (copy.state == ObserverState::Running && (out.flags & Stale)) status.store(ClientStatus::Stale);
        if (exited && (copy.state == ObserverState::Running || copy.state == ObserverState::WaitingForStream ||
                       copy.state == ObserverState::Starting))
        {
            InvalidateValues(out); out.state = ObserverState::Stopped; out.flags |= Stale;
            out.counts = {}; status.store(ClientStatus::ObserverExited);
        }
        return true;
    }
};
} // namespace Lemmylevni::Telemetry::Presentation
#endif // _WIN32
