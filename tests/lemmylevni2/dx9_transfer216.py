"""DX9 2.1.16 transfer CPU timings. Compile the actual meter and the two measured regions with a deterministic clock."""
import argparse
from pathlib import Path
import runpy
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
static bool detailed = false;
static int64_t ticks = 1, freq = 10000000;
static unsigned stamps = 0, refs = 0, writes = 0;
static std::string report;
static std::vector<std::string> rows;
static void (*queued)(void*,void*);
void GetLocalTime(SYSTEMTIME* t) { *t = {1,2,3,4}; }
UINT GetPrivateProfileIntW(LPCWSTR section, LPCWSTR name, UINT def, LPCWSTR ini) {
    assert(std::wstring(section) == L"Dx9X86" && std::wstring(name) == L"TransferTiming" && def == 1);
    assert(std::wstring(ini) == L"folder\\OptiScaler.ini"); return detailed ? 2 : enabled;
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
    rows.push_back(report);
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
using LONG = int;
struct RECT { LONG left,top,right,bottom; };
struct Source {
    int fail = 0, pitch=16, locks=0;
    BYTE mem[32] {};
    Source* Get() { return this; }
    Source* operator->() { return this; }
    int GetRenderTargetData(Source*,Source*) { ticks += 20000; return fail == 1 ? -1 : 0; }
    int LockRect(D3DLOCKED_RECT* p, void*, UINT) { ticks += 500; *p = {pitch,mem}; if(fail==2) return -1; ++locks; return 0; }
    void UnlockRect() { --locks; ticks += 99999; }
    void UpdateSubresource(Source*, UINT, void*, const void*, UINT, UINT) { ticks += 12340; }
};
using IDirect3DDevice9 = Source;
using IDirect3DSurface9 = Source;
struct Stage {
    transfer216::Timing transfer;
    Source surface, readback, back;
    BYTE view[32] {};
    unsigned width = 4, height = 2;
    bool packedValid = false;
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
    // A successful lock on a malformed replacement surface may report a short/zero pitch.
    for (int bad : {0, 12, -12}) {
        s.readback.pitch=bad;
        assert(!s.Capture() && !s.readback.locks && !t.samples);
    }
    // Run the real readback after a new, narrower generation then restore the old size.
    s.width=3; s.readback.pitch=16;
    for (BYTE i=0;i<32;i++) s.readback.mem[i]=i;
    reset();
    assert(s.Capture() && !s.readback.locks && t.samples==1);
    for (unsigned i=0;i<24;i++) assert(s.view[i]==i+(i>=12?4:0));
    s.width=4; reset();
    assert(s.Capture() && !s.readback.locks && t.samples==1);
    for (unsigned i=0;i<32;i++) assert(s.view[i]==i);
    reset();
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
    // Both clocks refer to the same frame, even when the next private StretchRect
    // has already started. Never charge the overlapping spans twice.
    ticks=1000;
    for(bool host:{false,true}) for(bool full:{false,true}) {
        detailed=full;
        rows.clear();reset(host);
        for(unsigned id=1; id<=600; ++id) {
            int64_t start=100000*int64_t(id);
            t.capture=start;
            if(host) {
                t.Submit(start+400,start+523);
                t.HostFrame(42,id,start+900,start+1000,start+1800+id*10);
            } else {
                t.Record(start,start+5,start+20,start+200);
                ticks=start+300;
                t.ProxyEvent(42,id,true);
                t.capture=start+400;
                ticks=start+2000+id*10;
                t.ProxyEvent(42,id,false);
            }
        }
        reset(!host);
        FlushWorker();
        assert(rows.size()==(full?601:3));
        assert(rows[1].find("gen=42 n=599 invalid=0 ids=1-599 p95/p99/max_us=")!=std::string::npos);
        assert(rows[1].find(host?"710/734/739":"770/794/799")!=std::string::npos);
        assert(rows[2].find("gen=42 id=1 hz=10000000 qpc=")!=std::string::npos);
        assert(rows[2].find(host?"100400/100900/101000/101810":"100000/100300/100300/102010")!=std::string::npos);
        if(full) {
            assert(rows.back().find("gen=42 id=599 ")!=std::string::npos);
            for(unsigned i=2; i<rows.size(); ++i) std::fputs(rows[i].c_str(),stdout);
        }
    }
    reset();
    t.capture=10; ticks=50; t.ProxyEvent(4,6,true); t.ProxyEvent(5,6,false);
    t.ProxyEvent(4,7,true); t.ProxyEvent(4,8,false);
    t.ProxyEvent(4,9,true); ticks=49; t.ProxyEvent(4,9,false);
    t.HostFrame(4,10,12,11,12);
    assert(!t.trace.count && t.trace.rejected==4);
    std::puts("PASS DX9Frame217: shared id, independent phases, exact p95/p99, bounded snapshot, ACK overlap, invalid timestamps and generation");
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
        result = subprocess.run([exe], check=True, timeout=60, stdout=subprocess.PIPE, text=True)
        trace = [line for line in result.stdout.splitlines() if line.startswith('DX9Frame217 ')]
        for line in result.stdout.splitlines():
            if line.startswith('PASS'):
                print(line)
        read = runpy.run_path(str(ROOT.parent / 'trace217.py'))['frames']
        paired, skipped = read(reversed(trace))
        assert len(paired) == 599 and not skipped
        for (game, gen, serial), row in paired.items():
            assert (game, gen) == (123, 42)
            assert row == (30, 10, 50, 10, 80+serial, 20, 180+serial, 200+serial)
        assert read([trace[0], *trace])[1] == 1
        assert read([trace[0].replace('gen=42', 'gen=43'), *trace[1:]])[1] == 2
        assert read([trace[0].replace('hz=10000000', 'hz=2345'), *trace[1:]])[1] == 1
        assert read([trace[0].replace('102010', '101005'), *trace[1:]])[1] == 1
        if args.bench:
            subprocess.run(flags + ['-', '-o', exe], input=BENCH.replace('@COPY@', copy), text=True,
                           check=True, timeout=120)
            subprocess.run([exe], check=True, timeout=60)


if __name__ == '__main__':
    run()
