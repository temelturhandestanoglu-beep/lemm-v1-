"""Run the production XeLL marker gate, including fallback and async paths, on a CPU SDK stub."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler/low_latency/low_latency_tech'
header = (root / 'll_xell.h').read_text(encoding='utf-8-sig')
source = (root / 'll_xell.cpp').read_text(encoding='utf-8-sig')


def method(name):
    start = source.index('void XeLL::' + name + '(')
    return source[start:source.index('\n}', start) + 2]


members = header.split('class XeLL : public LowLatencyTech\n{', 1)[1].split('    xell_context_handle_t', 1)[0]
cpp = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <optional>
#define LOG_TRACE_LOWLATENCY(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
using IUnknown = int;
using xell_latency_marker_type_t = int;
enum { XELL_SIMULATION_START, XELL_SIMULATION_END, XELL_RENDERSUBMIT_START,
       XELL_RENDERSUBMIT_END, XELL_PRESENT_START, XELL_PRESENT_END, XELL_RESULT_SUCCESS = 0 };
enum class MarkerType { SIMULATION_START, SIMULATION_END, RENDERSUBMIT_START, RENDERSUBMIT_END,
                        PRESENT_START, PRESENT_END, OUT_OF_BAND_RENDERSUBMIT_START, OUT_OF_BAND_RENDERSUBMIT_END };
struct MarkerParams { uint64_t frame_id; MarkerType marker_type; };
using Id = uint32_t;
struct XeLL {
    @members@
    bool forced_mode = false, markers_only = false, enabled = true;
    int xell_context = 1, result = 0, last_type = -1;
    Id sleeps = 0, markers = 0, slept = 0, marked = 0;
    bool is_enabled() { return enabled; }
    int o_xellSleep(int, Id id) { ++sleeps; slept = id; return result; }
    void o_xellAddMarkerData(int, Id id, int type) { ++markers; marked = id; last_type = type; }
    void o_xellDestroyContext(int) {}
    void xell_sleep(Id);
    void add_marker(Id, int);
    void set_marker(IUnknown*, const MarkerParams&);
    void set_async_marker(IUnknown*, const MarkerParams&);
    void sleep(std::optional<Id>);
    void deinit();
};
@methods@
int main() {
    int device = 1;
    auto send = [&](XeLL& x, Id id, bool expected) {
        Id before = x.markers;
        for(int type = 0; type < 8; ++type) {
            MarkerParams p{id, MarkerType(type)};
            if(type < 6) x.set_marker(&device, p);
            else x.set_async_marker(nullptr, p);
            if(x.markers != before + (expected ? type + 1 : 0)) {
                std::fprintf(stderr, "XeLL gate: id=%u marker=%d expected=%d, sleeps=%u, last sleep=%u\n",
                             id, type, int(expected), x.sleeps, x.slept);
                std::abort();
            }
            if(expected) {
                assert(x.marked == id);
                assert(x.last_type == (type < 6 ? type : 80860000 + type - 6));
            }
        }
    };
    XeLL normal;
    for(Id i = 1; i <= 100000; ++i) {
        normal.sleep(i);
        send(normal, i, true);
        assert(normal.sleeps == i && normal.slept == i);
    }
    XeLL gap;
    for(Id i = 1; i <= 64; ++i) gap.sleep(i);
    send(gap, 65, false); // #1 has the same slot but is not #65.
    assert(gap.sleeps == 64);
    gap.sleep(65);
    send(gap, 65, true);
    send(gap, 1, false); // Delayed marker after the slot has been reused.
    send(gap, 2, true);
    for(Id i = 66; i <= 100000; ++i) {
        if(i % 5) gap.sleep(i);
        send(gap, i, i % 5 != 0);
    }
    assert(gap.sleeps == 80013);
    XeLL edge;
    send(edge, 0, false);
    edge.sleep(0);
    send(edge, 0, true);
    edge.sleep(UINT32_MAX);
    send(edge, UINT32_MAX, true);
    edge.sleep(0);
    send(edge, 0, true);
    edge.result = -1;
    edge.sleep(0);
    send(edge, 0, false);
    edge.sleep(2);
    send(edge, 2, false);
    assert(edge.sleeps == 5);
    XeLL forced;
    forced.forced_mode = true;
    forced.enabled = false;
    forced.sleep(4);
    forced.enabled = true;
    send(forced, 4, false);
    assert(forced.sleeps == 0);
    forced.sleep(4);
    send(forced, 4, true);
    assert(forced.sleeps == 1);
    forced.deinit();
    send(forced, 4, false); // Reusing this object must not reuse the old context's slots.
    XeLL fallback;
    send(fallback, 10, false);
    send(fallback, 11, true);
    assert(fallback.sleeps == 1 && fallback.slept == 11);
    fallback.sleep(std::nullopt);
    send(fallback, 12, true);
    assert(fallback.sleeps == 2 && fallback.slept == 12);
    XeLL own;
    own.markers_only = own.forced_mode = true;
    own.enabled = false;
    for(Id i = 1; i <= 4096; ++i) send(own, i, true);
    assert(own.sleeps == 0 && own.markers == 32768);
    std::puts("XeLL CPU stub: 100000 sequential IDs, gaps, rollover, failed/disabled sleep, "
              "context reset, fallback and markers-only passed");
}
"""
names = ('xell_sleep', 'add_marker', 'set_marker', 'set_async_marker', 'sleep', 'deinit')
cpp = cpp.replace('@members@', members).replace('@methods@', '\n'.join(map(method, names)))
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp) / 'test'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O2', '-x', 'c++', '-', '-o', test],
                   input=cpp, text=True, check=True)
    subprocess.run([test], check=True)
