// Compile one translation unit per API. The stock bridge and its wire format are untouched.
#include "Channel.h"
#include <atomic>
namespace latency
{
inline SRWLOCK rw = SRWLOCK_INIT;
struct Exclusive
{
    Exclusive() { AcquireSRWLockExclusive(&rw); }
    ~Exclusive() { ReleaseSRWLockExclusive(&rw); }
};
struct PollGuard
{
    bool ok = TryAcquireSRWLockShared(&rw) != 0;
    ~PollGuard() { if (ok) ReleaseSRWLockShared(&rw); }
};
inline DWORD peerId;
inline Row row{};
inline Gate gate;
inline U start, end, frequency;
inline LONG revision;
inline std::atomic<DWORD> owner{0};
inline std::atomic<bool> foreign{false};
inline thread_local bool armed = false;
inline thread_local U armedAt = 0;
inline thread_local double allowance = 0;
inline void beforePoll(bool menu)
{
    const DWORD tid = GetCurrentThreadId();
    if (tid != owner.load(std::memory_order_relaxed))
    {
        if (owner.load(std::memory_order_relaxed)) foreign.store(true);
        return;
    }
    if (!armed) return;
    armed = false;
    PollGuard guard;
    if (!guard.ok || owner.load() != tid) return;
    const U t = tick();
    if (menu || !channel || armedAt != end || t - end > frequency / 250) return;
    row.stamp[3] = t;
    // Never wait inside a Present, a pipe call or an input poll from another thread.
    if (row.data[0] == 3 && !foreign.load() && read(channel->mode) == 3 &&
        read(channel->serial) == revision)
    {
        DWORD pid = 0;
        GetWindowThreadProcessId(GetForegroundWindow(), &pid);
        row.data[10] = pid == GetCurrentProcessId();
        // The poll owner alone can enter here. The shared lock excludes post/collect.
        // Do not learn a spare-time history while the game is in the background.
        if (!row.data[10])
            gate.reset();
        else if (allowance > 0 && read(channel->allowed) && read(channel->mode) == 3 &&
                 read(channel->serial) == revision && !foreign.load())
        {
            const U limit = t + U(allowance * double(frequency) / 1000.);
            if (tick() < limit)
            {
                InterlockedIncrement(&channel->applied);
                row.data[9] = 1;
                while (tick() < limit) YieldProcessor();
            }
        }
    }
    row.stamp[4] = tick();
}
inline bool post(HANDLE pipe, HANDLE peer, dx9wire::Kind kind, const void* bytes, uint32_t n, bool pipelined)
{
    Exclusive guard;
    DWORD pid = GetProcessId(peer);
    if (pid != peerId)
    {
        owner.store(0);
        if (channel) UnmapViewOfFile(channel);
        channel = connect(pid, false);
        peerId = pid;
        frequency = freq();
        gate.reset();
        start = end = 0;
    }
    const LONG mode = channel ? read(channel->mode) : 0;
    if (!mode)
    {
        armed = false;
        owner.store(0);
        end = start = 0;
        gate.reset();
        return dx9wire::Post(pipe, peer, kind, bytes, n);
    }
    const auto& f = *static_cast<const dx9wire::Frame*>(bytes);
    const U now = tick();
    bool ok = dx9wire::Post(pipe, peer, kind, bytes, n);
    U returned = tick();
    const DWORD tid = GetCurrentThreadId();
    // A capture, blocked write or pause after the previous acknowledgement is
    // outside the interval measured by collect(). Never carry its budget across
    // a gap longer than the existing four millisecond input observation window.
    const bool stale = !start || returned - start > frequency / 250;
    if (!ok || stale || revision != read(channel->serial) || owner.load() != tid ||
        f.generation != row.generation || f.id != row.id + 1 || mode != 3 || !pipelined)
        gate.reset();
    revision = read(channel->serial);
    row = {};
    row.generation = f.generation;
    row.id = f.id;
    row.stamp[0] = start;
    row.stamp[1] = now;
    row.stamp[2] = returned;
    row.data[0] = mode;
    row.data[1] = tid;
    row.data[2] = f.syncInterval;
    row.data[8] = pipelined;
    row.data[11] = stale;
    start = 0;
    end = returned;
    owner.store(tid);
    allowance = gate.budget;
    armedAt = returned;
    armed = ok && pipelined;
    return ok;
}
inline bool collect(HANDLE pipe, HANDLE peer, dx9wire::Kind kind, dx9wire::Ack& ack, DWORD timeout)
{
    Exclusive guard;
    armed = false;
    if (!channel || !end || !read(channel->mode))
        return dx9wire::Collect(pipe, peer, kind, ack, timeout);
    const U t = tick();
    bool ok = dx9wire::Collect(pipe, peer, kind, ack, timeout);
    start = tick();
    const bool match = ok && ack.result == dx9wire::Result::Presented &&
        ack.generation == row.generation && ack.frame == row.id;
    const double scale = 1000. / double(frequency);
    const double spent = row.data[9] ? double(row.stamp[4] - row.stamp[3]) * scale : 0.;
    const bool other = foreign.exchange(false);
    const LONG outputs = read(channel->outputs);
    const bool valid = match && !other && row.stamp[3] && row.data[10] && !row.data[11] &&
        owner.load() == GetCurrentThreadId() &&
        read(channel->mode) == 3 && read(channel->serial) == revision && read(channel->allowed) &&
        !(ack.state & dx9wire::StateMenu) && (ack.state & dx9wire::StateFrameGen);
    gate.observe(valid, outputs, double(start - end) * scale, double(start - t) * scale, spent);
    InterlockedExchange(&channel->delay, LONG(std::min(1e6, spent*1000.)));
    row.stamp[5] = t;
    row.stamp[6] = start;
    row.data[3] = match;
    row.data[4] = valid;
    row.data[5] = U(gate.budget*1000.);
    row.data[6] = other;
    row.data[7] = U(outputs);
    channel->proxy.put(row);
    return ok;
}
}
// Wrap only the existing calls, not the original declarations in dx9_wire.h.
#define Post(...) latency::post(__VA_ARGS__, pipelined)
#define Collect(...) latency::collect(__VA_ARGS__)
#define realGetAsyncKeyState(v) (latency::beforePoll(menuOpen.load()), realGetAsyncKeyState(v))
#define realGetKeyboardState(v) (latency::beforePoll(menuOpen.load()), realGetKeyboardState(v))
#if defined(LEM_GL)
#include "../dx9-x86/proxy_gl.cpp"
#elif defined(LEM_DXGI)
#include "../dx9-x86/proxy_dxgi.cpp"
#else
#include "../dx9-x86/proxy.cpp"
#endif
