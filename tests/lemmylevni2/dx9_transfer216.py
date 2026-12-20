"""DX9 2.1.16 transfer CPU timings. Compile the actual meter and the two measured regions with a deterministic clock."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2] / 'tools/dx9-x86'

CPP = r"""
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

using UINT = unsigned;
using DWORD = unsigned long;
using HMODULE = void*;
using LPCWSTR = const wchar_t*;
using PTP_CALLBACK_INSTANCE = void*;
using BYTE = unsigned char;
constexpr UINT MAX_PATH = 260, FILE_APPEND_DATA = 4, FILE_SHARE_READ = 1, FILE_SHARE_WRITE = 2, FILE_SHARE_DELETE = 4,
               OPEN_ALWAYS = 4, FILE_ATTRIBUTE_NORMAL = 128, GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 4;
constexpr int INVALID_HANDLE_VALUE = -1;
#define CALLBACK
struct LARGE_INTEGER { int64_t QuadPart; };
struct SYSTEMTIME { unsigned short wHour, wMinute, wSecond, wMilliseconds; };
static bool enabled = true, qpc = true, queueOK = true, dllOK = true;
static int64_t ticks = 1, freq = 10000000;
static unsigned stamps = 0, refs = 0, writes = 0;
static std::string report;
static void (*queued)(void*,void*);
void GetLocalTime(SYSTEMTIME* t) { *t = {1,2,3,4}; }
UINT GetPrivateProfileIntW(LPCWSTR section, LPCWSTR name, UINT def, LPCWSTR ini) {
    assert(std::wstring(section) == L"Dx9X86" && std::wstring(name) == L"TransferTiming" && def == 1);
    assert(std::wstring(ini) == L"folder\\OptiScaler.ini"); return enabled;
}
bool QueryPerformanceFrequency(LARGE_INTEGER* f) { f->QuadPart = freq; return freq > 0; }
bool QueryPerformanceCounter(LARGE_INTEGER* q) { ++stamps; q->QuadPart = ticks; return qpc; }
bool GetModuleHandleExW(DWORD flags, LPCWSTR, HMODULE* m) {
    assert(flags == GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS);
    if (!dllOK) return false;
    ++refs; *m = &ticks; return true;
}
void FreeLibrary(HMODULE m) { assert(m == &ticks && refs == 1); --refs; }
void FreeLibraryWhenCallbackReturns(PTP_CALLBACK_INSTANCE, HMODULE m) { FreeLibrary(m); }
int CreateFileW(LPCWSTR path, DWORD access, DWORD, void*, DWORD disp, DWORD, void*) {
    assert(std::wstring(path) == L"folder\\dx9-transfer.log" && access == FILE_APPEND_DATA && disp == OPEN_ALWAYS);
    return 17;
}
void WriteFile(int f, const char* p, DWORD n, DWORD* count, void*) {
    assert(f == 17 && n < 512); ++writes; *count = n; report.assign(p,n);
}
void CloseHandle(int f) { assert(f == 17); }
bool TrySubmitThreadpoolCallback(void (*cb)(void*,void*), void*, void*) {
    assert(!queued); if (!queueOK) return false; queued = cb; return true;
}
void FlushWorker() { assert(queued); queued(nullptr,nullptr); queued = nullptr; }
@HELPER@
@COPY@
using namespace dx9wire;
// GetRenderTargetData, LockRect, packed copy and UnlockRect are intentionally different durations.
constexpr unsigned D3DLOCK_READONLY = 1;
constexpr int D3DERR_INVALIDCALL = -1;
bool FAILED(int h) { return h < 0; }
struct D3DLOCKED_RECT { int Pitch; const void* pBits; };
struct Source {
    int fail = 0;
    BYTE mem[32] {};
    Source* Get() { return this; }
    Source* operator->() { return this; }
    int GetRenderTargetData(Source*,Source*) { ticks += 20000; return fail == 1 ? -1 : 0; }
    int LockRect(D3DLOCKED_RECT* p, void*, UINT) { ticks += 500; *p = {16,mem}; return fail == 2 ? -1 : 0; }
    void UnlockRect() { ticks += 99999; }
    void UpdateSubresource(Source*, UINT, void*, const void*, UINT, UINT) { ticks += 12340; }
};
using IDirect3DDevice9 = Source;
using IDirect3DSurface9 = Source;
struct Stage {
    transfer216::Timing transfer;
    Source surface, readback, back;
    BYTE view[32] {};
    unsigned width = 4, height = 2;
    struct { unsigned pitch = 16; } build;
    bool Capture() {
        return Read9(&readback,surface.Get());
    }
    @REGION9@
    void Upload() {
        auto context = &back;
        @REGION11@
    }
};
int main() {
    Stage s;
    auto& t = s.transfer;
    auto reset = [&](bool host=false) { t.Start(L"folder",123,host,s.width,s.height); };
    enabled = false; reset(); assert(s.Capture()); s.Upload(); assert(!stamps && !t.samples && !queued);
    enabled = true; freq = 0; reset(); assert(s.Capture()); assert(!stamps);
    freq = 10000000; reset();
    for (int failure : {1,2}) {
        s.readback.fail = failure; assert(!s.Capture()); assert(!t.samples && !t.invalid);
    }
    s.readback.fail = 0;
    qpc = false; assert(s.Capture()); qpc = true;
    t.Record(12,10,13,14); t.Record(10,11,10,11); t.Record(10,11,12,11);
    assert(!t.samples && t.invalid == 4);
    s.readback.mem[29] = 42;
    for (unsigned i = 0; i < 600; ++i) { assert(!queued); assert(s.Capture()); }
    assert(queued && !writes && refs == 1 && s.view[29] == 42);
    // No use of stale stage or host pointers by a slow worker. A second report is dropped, never queued.
    reset(true);
    for (unsigned i = 0; i < 600; ++i) s.Upload();
    assert(!writes && t.dropped == 1);
    FlushWorker(); assert(writes == 1 && !refs);
    assert(report.find("proxy game=123 4x2 n=600 invalid=4 dropped=0") != std::string::npos);
    assert(report.find("read_us=2000/2000/600 lock_us=50/50/0 copy_us=300/300/0") != std::string::npos);
    for (unsigned i = 0; i < 600; ++i) s.Upload();
    assert(queued && !refs); FlushWorker();
    assert(report.find("host game=123 4x2 n=600 invalid=0 dropped=1") != std::string::npos);
    assert(report.find("submit_us=1234/1234/600") != std::string::npos);
    reset(); queueOK = false;
    for (unsigned i = 0; i < 600; ++i) assert(s.Capture());
    assert(!queued && !refs && t.dropped == 1);
    dllOK = false; queueOK = true;
    for (unsigned i = 0; i < 600; ++i) assert(s.Capture());
    assert(!queued && !refs && t.dropped == 2);
    dllOK = true;
    for (unsigned i = 0; i < 599; ++i) assert(s.Capture());
    reset(); assert(s.Capture() && !queued && t.samples == 1);
    for (unsigned i = 1; i < 600; ++i) assert(s.Capture());
    FlushWorker(); assert(!refs);
    assert(report.find("early=0 before_lock_us=0/0/0") != std::string::npos);
    t.Record(11,12,15,18,11,true); t.Record(11,12,15,18,16,true);
    assert(!t.samples && t.invalid==2 && !t.earlyReads);
    for (unsigned i=0; i<600; ++i) {
        if (i%2==0) assert(s.Capture());
        else assert(s.FinishRead(ticks-50000,ticks-30000,true));
    }
    FlushWorker();
    assert(report.find("read_us=2000/2000/600 lock_us=50/50/0 copy_us=300/300/0") != std::string::npos);
    assert(report.find("early=300 before_lock_us=3000/3000/300") != std::string::npos);
    assert(!t.earlyReads && !t.beforeLock.sum && !t.beforeLock.peak && !t.beforeLock.over1ms);
    std::puts("PASS DX9 transfer: actual read/lock/copy and host submit regions, invalid clocks, failure, "
              "disabled, dropped, reset and delayed callback");
}
"""

BENCH = r"""
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <vector>
#include <cstdint>
using UINT = unsigned;
using BYTE = unsigned char;
@COPY@
int main() {
    using namespace std::chrono;
    for (const unsigned w : {1920, 2560, 3840}) {
        const unsigned h = w*9/16, bytes = w*h*4;
        std::vector<BYTE> src(bytes, 23), dst(bytes);
        std::vector<double> samples;
        for (int i=-20; i<300; ++i) {
            src[i+20] = BYTE(i);
            auto at = steady_clock::now();
            dx9wire::CopyPackedRows(dst.data(), src.data(), w*4, h, w*4);
            asm volatile("" : : "r"(dst.data()) : "memory");
            double us = duration<double,std::micro>(steady_clock::now() - at).count();
            assert(dst[i+20] == BYTE(i));
            if (i >= 0) samples.push_back(us);
        }
        assert(src == dst);
        std::sort(samples.begin(), samples.end());
        std::printf("Local CPU packed copy only: %ux%u, n=300 p50=%.1f p95=%.1f us\n",w,h,samples[149],samples[284]);
    }
}
"""


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bench', action='store_true')
    args = parser.parse_args()
    helper = (ROOT / 'Transfer216.h').read_text().replace('#pragma once', '')
    copy = (ROOT / 'GpuCopy213.h').read_text()
    copy = '#include <cstring>\n#include <cstddef>\nnamespace dx9wire {\n' + copy[copy.index('inline void CopyPackedRows'):]
    proxy = (ROOT / 'proxy.cpp').read_text()
    host = (ROOT / 'host.cpp').read_text()
    assert 'if (dx9Game && body.build.transport == Transport::SharedMemory)' in host
    assert 'if (shared)\n                return Wait9(game);' in proxy
    a = proxy.index('        bool Read9(')
    b = host.index('const auto begin = transfer.Stamp();')
    dx9 = proxy[a:proxy.index('\n    };', a)]
    dx11 = host[b:host.index('\n            }', b)]
    # The transfer itself is unchanged. Add deterministic time for the real packed copy only in the test.
    dx9 = dx9.replace('from.Pitch);', 'from.Pitch); ticks += 3000;')
    code = CPP.replace('@HELPER@', helper).replace('@COPY@', copy).replace('@REGION9@', dx9).replace('@REGION11@', dx11)
    flags = ['g++', '-x', 'c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-no-pie']
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'transfer'
        subprocess.run(flags + ['-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-', '-o', exe],
                       input=code, text=True, check=True, timeout=120)
        subprocess.run([exe], check=True, timeout=60)
        if args.bench:
            subprocess.run(flags + ['-', '-o', exe], input=BENCH.replace('@COPY@', copy), text=True,
                           check=True, timeout=120)
            subprocess.run([exe], check=True, timeout=60)


if __name__ == '__main__':
    run()
