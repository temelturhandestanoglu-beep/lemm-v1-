#pragma once
// The pipe between the 32-bit d3d9.dll (proxy.cpp) and the 64-bit host (host.cpp). The game
// process owns the pipe and starts the host; every request gets one Ack. Handle and Transfer are
// the bounded, peer-aware pipe I/O of the AMD NR ReShade add-on's x86 bridge
// (reshade/core/x86bridge/bridge_io.h), copied here so this pair builds from this repository.
#include <windows.h>
#include "../../OptiScaler/framegen/lifecycle/FrameBundle.h"
#include <cstddef>
#include <cstdint>
#include <type_traits>
#include <array>
#include <atomic>
#include <cstring>
#include <memory>
#include <new>

namespace dx9wire
{
constexpr uint32_t Magic = 0x39445850, Version = 2;
constexpr DWORD IpcTimeoutMs = 5000, StartupTimeoutMs = 60000;
// How long the game side waits for the answer to a build or a frame: the host's first frames load the
// NR runtime and frame generation, and a runtime job can hold the GPU for seconds. Each side waits for
// its own GPU copies for less than that, so the host answers before the game side gives up on it.
constexpr DWORD AnswerTimeoutMs = 30000, GpuWaitMs = 20000;
// Initial model/presenter startup has its own budget. Once the first frame is
// acknowledged, the entire frame post + ACK uses one monotonic deadline.
constexpr DWORD GameplaySoftMs = 75, GameplayAnswerTimeoutMs = 200;
// A late answer does not revoke ownership of shared inputs. Keep the original
// request alive for this additional bounded interval; never renew it on a poll.
constexpr DWORD LateRetirementMs = 5000, StartupFrameAnswerTimeoutMs = 2000;
constexpr uint64_t StartupFrameCount = 120, LateWindowFrames = 600;
constexpr unsigned MaxLateRequests = 10;

enum class Kind : uint32_t
{
    Hello = 1,
    Build = 2,
    Frame = 3,
    Drop = 4,
    Quit = 5,
    // The game's scene depth for the stage just built (Depth below); sent only to a host whose Hello answer
    // carries HostDepth.
    Depth = 6,
    // Negotiated extensions; Version 2 layouts and old message kinds stay intact.
    Session = 7,
    IdentifiedFrame = 8,
    LifecycleFrame = 9,
    LifecycleSession = 10,
    GameFence = 11
};
enum class Result : uint32_t
{
    Ready = 1,
    Presented = 2,
    Failed = 3,
    DeviceLost = 4,
    // The swap chain was made, but OptiScaler did not wrap it: no NR, frame generation or menu.
    Unhooked = 5,
    // Shared input consumed safely, but no visible frame presented. Negotiated
    // through HostDeferred and requested by FrameDeferredAck; never Presented.
    Deferred = 6,
    // Extended session only. Shared inputs drained; present the original game frame.
    NativeFallback = 7
};
// How a frame crosses: a D3D9 shared texture the host opens by its handle, or a section of
// memory the game side fills from a system-memory copy of the back buffer.
enum class Transport : uint32_t
{
    SharedTexture = 1,
    SharedMemory = 2
};
// Ack::state, OptiScaler's own state read by the host after each Present. StateHooked: OptiScaler
// wrapped a swap chain.
constexpr uint32_t StateMenu = 1, StateFrameGen = 2, StateHooked = 4;
// The host's Present-based timing producer is running. This is diagnostic
// feedback; it does not override the proxy's configured pipeline or imply
// access to the game's input/simulation loop.
constexpr uint32_t StateSourcePacing = 8;
// Ack::reserved of the host's answer to Hello: what this host takes beyond Version 2. A host that predates a
// capability answers 0, and the game side never sends it what it cannot read, so the D3D9 and OpenGL proxies of
// the same Version keep working with a newer host.
constexpr uint32_t HostDepth = 1;
// Lemmylevni 1.3.1: this host also takes a Depth in DXGI_FORMAT_B8G8R8A8_UNORM, 24-bit depth packed into red (high
// byte), green and blue (the D3D9 proxy's, from a D3D9 A8R8G8B8 render target), and decodes it.
constexpr uint32_t HostPackedDepth = 2;
constexpr uint32_t HostDeferred = 4;
constexpr uint32_t HostIdentity = 8, HostLifecycleFrame = 16;
// 1.1.5 E5: the host waits for a game-side D3D11 shared fence before it reads a frame marked FrameGameFence.
constexpr uint32_t HostGameFence = 32;
// Frame::syncInterval carries the interval in its low byte; FrameDepth marks a frame whose depth (Kind::Depth)
// holds this frame's scene depth. Set only for a host that answered HostDepth and took the Depth of the stage.
constexpr uint32_t FrameIntervalMask = 0xFF, FrameDepth = 0x100, FrameDeferredAck = 0x200, FrameGameFence = 0x400;
// FrameGameFence taşıyan karede textCount <= 12 olur ve text[12..15] (8 bayt)
// oyunun sinyal verdiği 64 bit fence değeridir.

#pragma pack(push, 1)
struct Header
{
    uint32_t magic = Magic, version = Version;
    Kind kind = Kind::Hello;
    uint32_t bytes = 0;
};
// window: the game's HWND. A window handle is the same 32-bit value in both processes.
struct Hello
{
    uint32_t pid = 0, window = 0, luidLow = 0;
    int32_t luidHigh = 0;
};
// handle: a D3D9 shared handle (sign-extended on the host) or the section handle duplicated
// into the host. pitch is the row pitch of the section. window: the game side's child window the
// host presents into.
struct Build
{
    uint64_t generation = 0, handle = 0;
    uint32_t width = 0, height = 0, format = 0, pitch = 0;
    Transport transport = Transport::SharedTexture;
    uint32_t window = 0;
};
// handle: a D3D10/11 shared handle (sign-extended on the host) of an R32_FLOAT texture of the stage's size (or, to a
// host that answered HostPackedDepth, a D3D9 shared handle of a B8G8R8A8_UNORM one holding the depth packed),
// written before each frame marked FrameDepth: depth in [0, 1], 1 nearest, as OptiScaler's [XeFG] DepthInverted (on
// by default) reads it (a standard-Z game's depth is turned around on the game side). flags: none yet.
struct Depth
{
    uint64_t generation = 0, handle = 0;
    uint32_t width = 0, height = 0, format = 0, flags = 0;
};
// handle: an NT handle of a D3D11 shared fence, duplicated into the host process; the host closes it.
struct GameFence
{
    uint64_t generation = 0, handle = 0;
};
// text: characters typed into the game's window while the menu is open, for OptiScaler's text fields.
struct Frame
{
    uint64_t generation = 0, id = 0;
    uint32_t syncInterval = 0, textCount = 0;
    wchar_t text[16] {};
};
struct Ack
{
    Header header;
    Result result = Result::Failed;
    uint32_t error = 0;
    uint64_t generation = 0, frame = 0;
    uint32_t state = 0, reserved = 0;
};
struct Session
{
    uint64_t id = 0;
};
struct IdentifiedFrame
{
    Frame frame;
    uint64_t session = 0;
};
struct IdentifiedAck
{
    Ack ack;
    uint64_t session = 0;
    // GetTickCount64 is the same system-uptime clock in both processes.
    // Recorded only after the host finishes shared-input use and its boundary.
    uint64_t completedAt = 0;
};
// Negotiated independently of legacy version-2 packets. One child viewport per stage.
// The request id is an IPC sequence; render and Present identities can advance on native frames.
struct FrameKey
{
    uint64_t session = 0, render = 0, present = 0, generation = 0;
    uint32_t viewport = 0;
    bool operator==(const FrameKey&) const = default;
    FrameLifecycle::FrameIdentity Identity() const { return {session, render, present, generation, viewport}; }
    static FrameKey From(const FrameLifecycle::FrameIdentity& identity)
    {
        return {identity.sessionGeneration, identity.renderFrameId, identity.presentId,
                identity.swapchainGeneration, identity.viewportId};
    }
};
struct LifecycleFrame
{
    Frame frame;
    FrameKey key;
    uint64_t softDeadline = 0;
};
struct LifecycleAck
{
    Ack ack;
    FrameKey key;
    uint64_t completedAt = 0;
};
#pragma pack(pop)
static_assert(sizeof(Header) == 16 && sizeof(Hello) == 16 && sizeof(Build) == 40 && sizeof(Frame) == 56);
static_assert(sizeof(Depth) == 32 && std::is_trivially_copyable_v<Depth>);
static_assert(sizeof(GameFence) == 16 && std::is_trivially_copyable_v<GameFence>);
static_assert(sizeof(wchar_t) == 2 && sizeof(Frame::text) == 32);
static_assert(sizeof(Ack) == 48 && offsetof(Ack, state) == 40);
static_assert(std::is_trivially_copyable_v<Build> && std::is_trivially_copyable_v<Ack>);
static_assert(sizeof(FrameKey) == 36 && sizeof(LifecycleFrame) == 100 && sizeof(LifecycleAck) == 92);
static_assert(sizeof(Session) == 8 && sizeof(IdentifiedFrame) == 64 && sizeof(IdentifiedAck) == 64);

// The game side's counters, read by tests\dx9_x86_smoke.cpp through the proxy's
// OptiScalerX86Status export. transport is a Transport value; state is the last Ack::state; typed
// counts the characters passed to the host; unhooked counts hosts ended because OptiScaler did not
// wrap their swap chain.
struct ProxyStatus
{
    uint32_t hostStarts, faults, bridged, native, menuFrames, blockedInput, state, transport, disabled, width, height,
        typed, unhooked;
};

inline uint32_t BodyBytes(Kind kind)
{
    switch (kind)
    {
    case Kind::Hello:
        return sizeof(Hello);
    case Kind::Build:
        return sizeof(Build);
    case Kind::Frame:
        return sizeof(Frame);
    case Kind::Depth:
        return sizeof(Depth);
    case Kind::GameFence: return sizeof(GameFence);
    case Kind::LifecycleSession:
    case Kind::Session:
        return sizeof(Session);
    case Kind::IdentifiedFrame:
        return sizeof(IdentifiedFrame);
    case Kind::LifecycleFrame:
        return sizeof(LifecycleFrame);
    case Kind::Drop:
    case Kind::Quit:
        return 0;
    }
    return UINT32_MAX;
}
inline bool ValidHeader(const Header& h)
{
    return h.magic == Magic && h.version == Version && BodyBytes(h.kind) != UINT32_MAX && h.bytes == BodyBytes(h.kind);
}

struct Handle
{
    HANDLE value = nullptr;
    Handle() = default;
    explicit Handle(HANDLE h) : value(h) {}
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    ~Handle() { reset(); }
    void reset(HANDLE h = nullptr)
    {
        if (value && value != INVALID_HANDLE_VALUE)
            CloseHandle(value);
        value = h;
    }
    explicit operator bool() const { return value && value != INVALID_HANDLE_VALUE; }
};

inline uint64_t Deadline(DWORD timeoutMs)
{
    return timeoutMs == INFINITE ? UINT64_MAX : GetTickCount64() + timeoutMs;
}
inline DWORD Remaining(uint64_t deadline)
{
    if (deadline == UINT64_MAX) return INFINITE;
    const auto now = GetTickCount64();
    return now < deadline ? static_cast<DWORD>(deadline - now) : 0;
}

// Small, heap-owned pipe operation: a delayed CancelIoEx completion must never
// reference a returned stack frame. The faulted bridge stops using the pipe;
// at most that final incomplete operation is retained until process teardown.
// No blocking GetOverlappedResult is allowed on the game presentation thread.
struct TransferFailure
{
    enum class Point : uint32_t { None, Header, Size, Allocation, Event, BeforeIo, Io, Wait, Completion, ByteCount, AfterIo };
    Point point = Point::None;
    DWORD error = 0, waitResult = 0;
    uint32_t transferred = 0;
};
inline bool TransferUntil(HANDLE pipe, HANDLE peer, void* data, uint32_t size, bool write, uint64_t deadline,
                          bool allowReadyCompletion = false, bool* issued = nullptr, TransferFailure* failure = nullptr,
                          std::atomic_bool* writeAttempted = nullptr, uint64_t admissionDeadline = UINT64_MAX)
{
    if (failure) *failure = {};
    const auto failed = [&](TransferFailure::Point point, DWORD error, uint32_t transferred = 0, DWORD waitResult = 0)
    {
        // Preserve the failing API's error before cancellation and handle cleanup
        // can change last-error. This report never controls the wire operation.
        if (failure) *failure = {point, error, waitResult, transferred};
        return false;
    };
    struct Operation
    {
        OVERLAPPED overlap {};
        Handle event;
        std::array<unsigned char, sizeof(Header) + sizeof(LifecycleFrame)> bytes {};
    };
    if (size > sizeof(Operation::bytes))
    {
        SetLastError(ERROR_INVALID_DATA);
        return failed(TransferFailure::Point::Size, ERROR_INVALID_DATA);
    }
    if (!size) return true;
    auto operation = std::unique_ptr<Operation>(new (std::nothrow) Operation);
    if (!operation)
    {
        SetLastError(ERROR_NOT_ENOUGH_MEMORY);
        return failed(TransferFailure::Point::Allocation, ERROR_NOT_ENOUGH_MEMORY);
    }
    operation->event.reset(CreateEventW(nullptr, TRUE, FALSE, nullptr));
    if (!operation->event) return failed(TransferFailure::Point::Event, GetLastError());
    if (write) std::memcpy(operation->bytes.data(), data, size);
    uint32_t transferred = 0;
    while (transferred < size)
    {
        const DWORD remaining = Remaining(deadline);
        // A worker can be descheduled during allocation. Check admission at the
        // actual first WriteFile boundary, while allowing an already-started
        // header/body to finish without cancelling or duplicating bytes.
        const bool admissionExpired = write && writeAttempted &&
            !writeAttempted->load(std::memory_order_acquire) && !Remaining(admissionDeadline);
        if (admissionExpired || (!remaining && !allowReadyCompletion))
        {
            SetLastError(ERROR_TIMEOUT);
            return failed(TransferFailure::Point::BeforeIo, ERROR_TIMEOUT, transferred);
        }
        auto& ov = operation->overlap;
        ov = {};
        ov.hEvent = operation->event.value;
        ResetEvent(ov.hEvent);
        DWORD n = 0;
        auto* at = operation->bytes.data() + transferred;
        if (issued) *issued = true;
        if (write && writeAttempted) writeAttempted->store(true, std::memory_order_release);
        BOOL ok = write ? WriteFile(pipe, at, size - transferred, &n, &ov)
                        : ReadFile(pipe, at, size - transferred, &n, &ov);
        if (!ok)
        {
            const DWORD ioError = GetLastError();
            if (ioError != ERROR_IO_PENDING)
                return failed(TransferFailure::Point::Io, ioError, transferred);
            HANDLE waits[] { ov.hEvent, peer };
            const DWORD rc = WaitForMultipleObjects(2, waits, FALSE, Remaining(deadline));
            if (rc != WAIT_OBJECT_0)
            {
                const DWORD waitError = rc == WAIT_FAILED ? GetLastError() :
                    (rc == WAIT_TIMEOUT ? ERROR_TIMEOUT : ERROR_BROKEN_PIPE);
                CancelIoEx(pipe, &ov);
                if (!GetOverlappedResult(pipe, &ov, &n, FALSE) && GetLastError() == ERROR_IO_INCOMPLETE)
                    (void)operation.release(); // kernel still owns overlap/buffer/event
                SetLastError(rc == WAIT_TIMEOUT ? ERROR_TIMEOUT : ERROR_BROKEN_PIPE);
                return failed(TransferFailure::Point::Wait, waitError, transferred, rc);
            }
            if (!GetOverlappedResult(pipe, &ov, &n, FALSE))
            {
                const DWORD completionError = GetLastError();
                if (completionError == ERROR_IO_INCOMPLETE)
                {
                    CancelIoEx(pipe, &ov);
                    (void)operation.release();
                }
                return failed(TransferFailure::Point::Completion, completionError, transferred);
            }
        }
        if (!n || n > size - transferred)
        {
            SetLastError(ERROR_INVALID_DATA);
            return failed(TransferFailure::Point::ByteCount, ERROR_INVALID_DATA, transferred);
        }
        transferred += n;
    }
    if (!allowReadyCompletion && deadline != UINT64_MAX && GetTickCount64() > deadline)
    {
        SetLastError(ERROR_TIMEOUT);
        return failed(TransferFailure::Point::AfterIo, ERROR_TIMEOUT, transferred);
    }
    if (!write) std::memcpy(data, operation->bytes.data(), size);
    return true;
}
inline bool Transfer(HANDLE pipe, HANDLE peer, void* data, uint32_t size, bool write, DWORD timeoutMs = IpcTimeoutMs)
{
    return TransferUntil(pipe, peer, data, size, write, Deadline(timeoutMs));
}
inline bool Send(HANDLE p, HANDLE peer, const void* b, uint32_t n, DWORD t = IpcTimeoutMs)
{
    return Transfer(p, peer, const_cast<void*>(b), n, true, t);
}
inline bool Receive(HANDLE p, HANDLE peer, void* b, uint32_t n, DWORD t = IpcTimeoutMs)
{
    return Transfer(p, peer, b, n, false, t);
}
// A request is a post and the collection of its answer. The game side may post a frame, let the game
// run, and collect the answer at its next Present; it collects before anything else uses the pipe.
inline bool PostUntil(HANDLE p, HANDLE peer, Kind kind, const void* body, uint32_t bytes, uint64_t deadline,
                      bool* issued = nullptr, TransferFailure* failure = nullptr, std::atomic_bool* writeAttempted = nullptr,
                      uint64_t admissionDeadline = UINT64_MAX)
{
    Header h;
    h.kind = kind;
    h.bytes = bytes;
    if (!ValidHeader(h))
    {
        if (failure) *failure = {TransferFailure::Point::Header, ERROR_INVALID_DATA};
        return false;
    }
    return TransferUntil(p, peer, &h, sizeof(h), true, deadline, false, issued, failure, writeAttempted, admissionDeadline) &&
           (!bytes || TransferUntil(p, peer, const_cast<void*>(body), bytes, true, deadline, false,
                                    issued, failure, writeAttempted, admissionDeadline));
}
inline bool Post(HANDLE p, HANDLE peer, Kind kind, const void* body, uint32_t bytes, DWORD timeoutMs = IpcTimeoutMs)
{
    return PostUntil(p, peer, kind, body, bytes, Deadline(timeoutMs));
}
inline bool CollectUntil(HANDLE p, HANDLE peer, Kind kind, Ack& ack, uint64_t deadline)
{
    return TransferUntil(p, peer, &ack, sizeof(ack), false, deadline) && ack.header.magic == Magic &&
           ack.header.version == Version && ack.header.kind == kind && ack.header.bytes == sizeof(Ack) - sizeof(Header);
}
inline bool Collect(HANDLE p, HANDLE peer, Kind kind, Ack& ack, DWORD timeoutMs = IpcTimeoutMs)
{
    return CollectUntil(p, peer, kind, ack, Deadline(timeoutMs));
}
inline bool RequestUntil(HANDLE p, HANDLE peer, Kind kind, const void* body, uint32_t bytes, Ack& ack,
                         uint64_t deadline, bool* issued = nullptr)
{
    return PostUntil(p, peer, kind, body, bytes, deadline, issued) && CollectUntil(p, peer, kind, ack, deadline);
}
inline bool Request(HANDLE p, HANDLE peer, Kind kind, const void* body, uint32_t bytes, Ack& ack,
                    DWORD timeoutMs = IpcTimeoutMs)
{
    return RequestUntil(p, peer, kind, body, bytes, ack, Deadline(timeoutMs));
}
inline bool PostFrame(HANDLE p, HANDLE peer, uint64_t session, const Frame& frame, uint64_t deadline,
                      bool* issued = nullptr)
{
    if (!session || !frame.generation || !frame.id) return false;
    const IdentifiedFrame request {frame, session};
    return PostUntil(p, peer, Kind::IdentifiedFrame, &request, sizeof(request), deadline, issued);
}
inline bool CollectFrame(HANDLE p, HANDLE peer, uint64_t session, uint64_t generation, uint64_t frame,
                         Ack& ack, uint64_t deadline, uint64_t startedAt)
{
    IdentifiedAck response;
    // A paused game can consume an already-ready ACK on its next Present.
    // Expiry permits no additional wait; the host's completion stamp must still
    // prove this exact frame finished within its original request deadline.
    // Also tolerate caller preemption after a successful read. Waiting remains
    // bounded by Remaining(); after expiry, only ready bytes can complete.
    if (!TransferUntil(p, peer, &response, sizeof(response), false, deadline, true)) return false;
    const auto& header = response.ack.header;
    if (!session || !generation || !frame || header.magic != Magic || header.version != Version ||
        header.kind != Kind::IdentifiedFrame || header.bytes != sizeof(response) - sizeof(Header) ||
        response.session != session || response.ack.generation != generation || response.ack.frame != frame ||
        !response.completedAt || response.completedAt < startedAt || response.completedAt > deadline ||
        response.completedAt > GetTickCount64())
    {
        SetLastError(ERROR_INVALID_DATA);
        return false;
    }
    ack = response.ack;
    return true;
}
} // namespace dx9wire
