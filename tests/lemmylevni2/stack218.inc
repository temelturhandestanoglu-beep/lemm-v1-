// Compile with stack218.py, which embeds the production helper and Dx12 InitInternal call.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <optional>
#include <type_traits>
#include <utility>

#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#else
// Deterministic API model. Native stack sizes and switching are exercised on Windows.
#define WINAPI
using ULONG_PTR = uintptr_t;
using ULONG = unsigned;
using DWORD = unsigned;
constexpr int FALSE = 0, ERROR_SUCCESS = 0, FIBER_FLAG_FLOAT_SWITCH = 1;
static size_t available;
static void* current;
static int root, child, creations;
using BOOLEAN = unsigned char;
#define NTAPI
static BOOLEAN exiting() { return 0; }
int GetModuleHandleW(const wchar_t*) { return 0; }
auto GetProcAddress(int, const char*) { return &exiting; }
struct ResumeRoot {};
static void (*proc)(void*);
static void* data;
static void GetCurrentThreadStackLimits(ULONG_PTR* lo, ULONG_PTR* hi)
{
    *lo = uintptr_t(lo) - available;
    *hi = uintptr_t(lo) + 4096;
}
bool SetThreadStackGuarantee(ULONG* g) { *g = 0; return true; }
DWORD GetLastError() { return 0; }
DWORD GetCurrentThreadId() { return 1; }
bool IsThreadAFiber() { return current != nullptr; }
void* GetCurrentFiber() { return current; }
void* ConvertThreadToFiberEx(void*, DWORD flag)
{
    assert(!current && flag == FIBER_FLAG_FLOAT_SWITCH);
    return current = &root;
}
bool ConvertFiberToThread() { assert(current == &root); current = nullptr; return true; }
void* CreateFiberEx(size_t commit, size_t reserve, DWORD flag, void (*f)(void*), void* p)
{
    assert(current == &root && commit == 65536 && reserve == 2097152 && flag == FIBER_FLAG_FLOAT_SWITCH);
    ++creations;
    proc = f;
    data = p;
    return &child;
}
void SwitchToFiber(void* fiber)
{
    current = fiber;
    if (fiber == &child)
    {
        auto saved = available;
        available = 2097152;
        // A real child suspends until resumed. Unwind only the mock
        // scheduler here, outside StackSwitchProc's callback try block.
        try { proc(data); } catch (ResumeRoot&) {}
        available = saved;
        assert(current == &root);
    }
    else throw ResumeRoot {};
}
void DeleteFiber(void* fiber) { assert(current != &child && fiber == &child); }
#endif

namespace spdlog { template <typename... T> void info(T&&...) {} }
#define LOG_ERROR(...) spdlog::info(__VA_ARGS__)
@HELPER@

static thread_local int marker;
static DWORD owner;
static int calls, mode;
static bool narrow;
static void* original;
static void* activeFiber() { return IsThreadAFiber() ? GetCurrentFiber() : nullptr; }
static bool enough()
{
    ULONG_PTR lo, hi;
    GetCurrentThreadStackLimits(&lo, &hi);
    return uintptr_t(&lo) >= lo + 512 * 1024 && uintptr_t(&lo) < hi;
}

static bool init();
static bool InitInternal(int command, int parameters)
{
    ++calls;
    assert(command == 17 && parameters == 23 && marker == 71 && GetCurrentThreadId() == owner);
    if (!enough())
        return false; // Detect insufficient headroom without overflowing the test process.
    assert(narrow ? activeFiber() && activeFiber() != original : activeFiber() == original);
    if (mode == 1)
        throw 218;
    if (mode == 2)
    {
        auto fiber = activeFiber();
        mode = 0;
        assert(init() && fiber == activeFiber());
    }
    return mode != 3;
}
static bool init()
{
    int InCommandList = 17, InParameters = 23;
    @INIT@
    return result;
}

static DWORD WINAPI probe(void* state)
{
    auto scenario = uintptr_t(state);
    narrow = scenario < 2;
    owner = GetCurrentThreadId();
    marker = 71;
    assert(!IsThreadAFiber() && enough() != narrow);
    if (scenario == 1)
        assert(ConvertThreadToFiberEx(nullptr, FIBER_FLAG_FLOAT_SWITCH));
    original = activeFiber();
    calls = mode = 0;
    if (narrow)
    {
        assert(!InitInternal(17, 23) && calls == 1);
        calls = 0;
    }
    if (!init())
        return 42;
    assert(calls == 1 && activeFiber() == original);
    mode = 1;
    try { init(); return 43; }
    catch (int n) { assert(n == 218 && calls == 2 && activeFiber() == original); }
    mode = 2;
    assert(init() && calls == 4 && activeFiber() == original);
    mode = 3;
    assert(!init() && calls == 5 && activeFiber() == original);
#ifdef FRAME_222
    auto previous = activeFiber();
    mode = 0;
    for (int frame = 0; frame < 90; ++frame)
    {
        assert(Util::RunWithStackHeadroom([] { return InitInternal(17, 23); }, Util::FrameStackHeadroom));
        assert(activeFiber() == previous);
    }
    assert(init() && calls == 96);
#ifndef _WIN32
    assert(creations == 1);
#endif
#endif
    if (scenario == 1)
        assert(ConvertFiberToThread());
    return 0;
}

int main()
{
    for (uintptr_t i = 0; i < 3; ++i)
    {
        size_t stack = (i < 2 ? 192 : 2048) * 1024;
        auto state = reinterpret_cast<void*>(i);
#ifdef _WIN32
        HANDLE thread = CreateThread(nullptr, stack, probe, state, STACK_SIZE_PARAM_IS_A_RESERVATION, nullptr);
        assert(thread && WaitForSingleObject(thread, 10000) == WAIT_OBJECT_0);
        DWORD status = 0;
        assert(GetExitCodeThread(thread, &status));
        CloseHandle(thread);
#else
        available = stack;
        DWORD status = probe(state);
#endif
        std::printf("case %u, %zu KiB, status %lu\n", unsigned(i), stack / 1024, (unsigned long) status);
        if (status)
            return int(status);
    }
}
