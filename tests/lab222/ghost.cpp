// Test-only extension of Janblade's GPL-3.0 #503 WARP harness. Same harness and extra scenes for both blobs.
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <cstdint>
#include <cstdio>
extern "C"
{
    __declspec(dllexport) extern const UINT D3D12SDKVersion = 615;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

static DWORD WaitGhost222(HANDLE event, DWORD limit, ID3D12Fence* fence, UINT64 serial, ID3D12Device* device)
{
    if (serial == 1)
    {
        wchar_t path[MAX_PATH] {};
        HMODULE warp = GetModuleHandleW(L"d3d10warp.dll");
        if (!warp || !GetModuleFileNameW(warp, path, MAX_PATH))
            return WAIT_FAILED;
        std::printf("WARP loaded %ls, first submission\n", path);
    }
    ULONGLONG start = GetTickCount64();
    for (;;)
    {
        const auto result = WaitForSingleObject(event, 10000);
        const auto completed = fence->GetCompletedValue();
        if (result == WAIT_OBJECT_0 && completed != UINT64_MAX && completed >= serial)
            return result;
        const auto elapsed = GetTickCount64() - start;
        const HRESULT reason = device->GetDeviceRemovedReason();
        std::printf("Fence requested=%llu completed=%llu waited=%llu status=%lu removed=%08lx\n",
                    serial, completed, elapsed, result, static_cast<unsigned long>(reason));
        if (result != WAIT_TIMEOUT || FAILED(reason) || completed == UINT64_MAX || elapsed >= limit)
            return WAIT_FAILED;
    }
}

#define main upstream_main
#include "tests/superior_ghost_field.cpp"
#undef main

int main(int argc, char** argv)
{
    // Never leave a Windows error dialog waiting for the unattended runner.
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    if (argc != 2)
        return 3;
    if (std::strcmp(argv[1], "upstream") == 0)
        return upstream_main(); // untouched pinned harness, one WARP device per process
    if (std::strcmp(argv[1], "road") != 0)
        return 3;
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    std::puts("Initializing WARP for road scenes");
    Gpu g;
    g.Init();
    Size(640,360);
    for (bool reverse : {false,true})
        for (float depth : {.01f, .02f, .03f})
            for (int speed : {4, 16})
            {
                // Fixed subject. Ground moves right. Truth is a strip exactly 'speed' pixels wide.
                Scene road = [=](int, int x, int y) {
                    Pixel p;
                    p.box = x >= 160 && x < 320 && y >= 100 && y < 260;
                    p.inverseDepth = p.box ? .02f : depth;
                    p.mx = p.box ? 0.f : float(-speed);
                    return p;
                };
                std::printf("Start reverse=%d z=%.3f step=%d, 22 frames\n", reverse, depth, speed);
                const auto r = Run(g, road, 22, reverse);
                int marked = 0, truth = 0, stray = 0, persistence = 0;
                for (int y = 0; y < QH; ++y)
                    for (int x = 0; x < QW; ++x)
                    {
                        const int i = y * QW + x;
                        const bool row = y >= 25 && y < 65;
                        if (row && x >= 80 && x < 80 + speed/4)
                        {
                            ++truth;
                            marked += r.field[i] > 0;
                        }
                        if ((!row || x < 40) && r.age[i] == kFullAge)
                            ++stray;
                        // Sample the centre of the wake at integer frame distances.
                        if (y == 45 && x >= 80 && (x-80) % (speed/4) == 0 && r.age[i] > 0)
                            ++persistence;
                    }
                std::printf("ROAD reverse=%d z=%.3f step=%d truth=%d marked=%d stray=%d age_samples=%d\n",
                            reverse, depth, speed, truth, marked, stray, persistence);
            }
    return g.Errors() || g_fail ? 3 : 0;
}
