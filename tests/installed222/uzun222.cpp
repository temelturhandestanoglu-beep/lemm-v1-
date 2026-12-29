// Separate test process. Reuse the unmodified window, Present and fence checks.
// No game or physical GPU. The clean installation may request final-image NR.
// No proof of successful NR or FG from frame counts. Only checkpoints write diagnostics.
#define main ShortRunMain
#include "../acilis217.cpp"
#undef main
#include <psapi.h>
#include <tlhelp32.h>
#pragma comment(lib, "psapi.lib")

static void Snapshot(ULONGLONG start, unsigned frames, unsigned step, unsigned width)
{
    PROCESS_MEMORY_COUNTERS_EX memory {};
    DWORD handles = 0;
    if (!GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&memory), sizeof(memory)) ||
        !GetProcessHandleCount(GetCurrentProcess(), &handles))
        Fail("process sample");
    THREADENTRY32 entry { sizeof(THREADENTRY32) };
    const auto threads = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (threads == INVALID_HANDLE_VALUE || !Thread32First(threads, &entry))
        Fail("thread sample");
    unsigned count = 0;
    do {
        count += entry.th32OwnerProcessID == GetCurrentProcessId();
        entry.dwSize = sizeof(entry);
    } while (Thread32Next(threads, &entry));
    CloseHandle(threads);
    if (!count) Fail("no thread samples");
    std::printf("SAMPLE %llu %u %u %u %llu %lu %u\n", GetTickCount64()-start, frames, step, width,
                static_cast<unsigned long long>(memory.PrivateUsage), handles, count);
    std::fflush(stdout);
}

int main(int argc, char** argv)
{
    if (argc != 3) return 2;
    const bool variable = std::string(argv[1]) == "variable";
    const bool control = std::string(argv[2]) == "off";
    const ULONGLONG duration = variable ? 1800000 : 7200000;
    SetUnhandledExceptionFilter(Crash);
    if (control)
    {
        const auto dxgi = LoadLibraryExW(L"dxgi.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
        makeFactory = reinterpret_cast<MakeFactory>(GetProcAddress(dxgi, "CreateDXGIFactory2"));
        makeDevice12 = reinterpret_cast<PFN_D3D12_CREATE_DEVICE>(GetProcAddress(LoadLibraryW(L"d3d12.dll"), "D3D12CreateDevice"));
        if (!makeFactory || !makeDevice12) Fail("control API");
    }
    else Load();
    const auto start = GetTickCount64();
    unsigned frames = 0, step = 0;
    ULONGLONG elapsed = 0;
    HWND window;
    {
        Play12 test;
        test.width = 1920;
        test.height = 1080;
        test.Begin();
        window = test.window;
        const auto began = GetTickCount64();
        std::printf("READY pid=%lu init_ms=%llu duration=%llu\n", GetCurrentProcessId(), began-start, duration);
        // At a completed boundary compare the same resolution. A/B phases last at least 7.5 s.
        auto previous = began;
        do {
            test.Frame(frames++);
            if (GetTickCount64() - previous < (variable ? 7500u : 10000u)) continue;
            test.Idle();
            Check(test.device->GetDeviceRemovedReason(), "device lost");
            Snapshot(began, frames, step, test.width);
            previous = GetTickCount64();
            if (variable)
            {
                ++step;
                if (step % 2) test.Resize(2560, 1440);
                else test.Resize(1920, 1080);
            }
        } while (GetTickCount64()-began < duration || (variable && (step%2 || step<200)));
        // Always submit and drain a final A frame, also after the last Resize.
        test.Frame(frames++);
        test.Idle();
        Check(test.device->GetDeviceRemovedReason(), "final device");
        elapsed = GetTickCount64()-began;
        Snapshot(began, frames, step, test.width);
    }
    DestroyWindow(window);
    Messages();
    if (elapsed < duration || !frames || (!control && Errors())) return 1;
    std::printf("PASS elapsed_ms=%llu frames=%u ABA=%u\n", elapsed, frames, step/2);
    return 0;
}
