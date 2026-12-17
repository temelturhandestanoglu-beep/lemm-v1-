#!/usr/bin/env python3
"""2.1.15 P0: each Vulkan timestamp pair is counted once.

The production code is cut out of nr_runtime.cpp (read_timing, record_all's timing bookkeeping, the counters) and
MochizukiNrRuntime.cpp (RunNetwork's push into the window, NetworkMs) and run against a scripted
vkGetQueryPoolResults. The main sequence, one record_all per job, reads in turn: a valid 4 ms pair, VK_NOT_READY
twice, a new 4 ms pair with other stamps, an invalid pair (end before begin), a valid 7 ms pair, the first pair's
stamps again in another slot, and the fourth pair's stamps again in its own slot (a recording that never ran). The
window must hold [4, 4, 7]: median 4 ms, p95 7 ms. Two different samples of the same value both count.

  python3 timing215.py                       the working tree, every case
  python3 timing215.py --ref 5c1e4b99 --expect-red
                                             2.1.14 must fail the main sequence (and say why)
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from run import CXX, cut

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = 'third_party/mochizuki/windows/src/core/nr_runtime.cpp'
RUNTIME_H = 'third_party/mochizuki/windows/src/core/nr_runtime.hpp'
SESSION = 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'


def source(ref, path):
    if ref is None:
        return (ROOT / path).read_text(encoding='utf-8')
    return subprocess.run(['git', '-C', str(ROOT), 'show', f'{ref}:{path}'], check=True, capture_output=True,
                          text=True, encoding='utf-8').stdout


def need(text, what):
    if text is None:
        sys.exit(f'FAIL timing215: could not cut {what} out of the source')
    return text


HARNESS = r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <map>
#include <mutex>
#include <string>
#include <vector>

typedef int VkResult;
enum { VK_SUCCESS = 0, VK_NOT_READY = 1, VK_ERROR_DEVICE_LOST = -4 };
typedef uint32_t VkQueryResultFlags;
enum { VK_QUERY_RESULT_64_BIT = 1 };
typedef uint64_t VkDeviceSize;
typedef struct VkDevice_T* VkDevice;
typedef struct VkQueryPool_T* VkQueryPool;
typedef struct VkCommandBuffer_T* VkCommandBuffer;
enum VkPipelineStageFlagBits { VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT = 1, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT = 0x2000 };

struct Answer
{
    VkResult result;
    std::vector<uint64_t> stamps;
};
static std::deque<Answer> g_answers;
static unsigned g_reads = 0;
VkResult vkGetQueryPoolResults(VkDevice, VkQueryPool, uint32_t, uint32_t count, size_t, void* data, VkDeviceSize,
                               VkQueryResultFlags)
{
    ++g_reads;
    if (g_answers.empty())
    {
        std::printf("FAIL the code read a slot the script did not expect\n");
        std::exit(2);
    }
    Answer a = g_answers.front();
    g_answers.pop_front();
    if (a.result == VK_SUCCESS)
        for (uint32_t i = 0; i < count; ++i)
            static_cast<uint64_t*>(data)[i] = i < a.stamps.size() ? a.stamps[i] : 0;
    return a.result;
}
void vkCmdWriteTimestamp(VkCommandBuffer, VkPipelineStageFlagBits, VkQueryPool, uint32_t) {}
void vkCmdResetQueryPool(VkCommandBuffer, VkQueryPool, uint32_t, uint32_t) {}

namespace nr
{
inline void logf(const char*, ...) {}
struct Runtime
{
@COUNTERS@
};
} // namespace nr

struct Ctx
{
    VkDevice device {};
};
struct SessionCtx
{
    Ctx ctx;
};

struct Impl
{
    static constexpr uint32_t kTimingSlots = 4;
    SessionCtx session;
    VkQueryPool timing {};
    bool timing_ok {};
    double timestamp_ns { 1.0 };
    uint32_t timing_slot {};
    uint64_t timings_recorded {};
    float gpu_ms {}, gpu_ms_avg {};
    bool split_timing {};
    uint32_t timing_stride { 2 };
    uint32_t slot_passes[kTimingSlots] {};
    float net_ms {}, net_ms_avg {};
@EXTRA@
@READ@
};

// What record_all does around the timed work, cut from the source.
struct RuntimeMock
{
    Impl* impl_;
    void Record(bool splitRecording, uint32_t passes)
    {
        VkCommandBuffer cmd {};
        const void* split = splitRecording ? this : nullptr;
@RECORD_A@
@RECORD_B@
        (void) passes;
    }
    float last_gpu_ms() const { return impl_->gpu_ms; }
    float average_gpu_ms() const { return impl_->gpu_ms_avg; }
    template <class I> static uint64_t Id(const I* p)
    {
        if constexpr (requires { p->sample_id; })
            return p->sample_id;
        else
            return 0;
    }
    uint64_t timing_sample_id() const { return Id(impl_); }
};

constexpr uint32_t kGpuSamples = 120;
constexpr uint32_t kHistorySamples = 64;

// The session's window and its push, cut from the source.
struct Session
{
    RuntimeMock* runtime {};
    std::mutex statsMutex;
    float gpuMs[kGpuSamples] {};
    uint32_t gpuMsCount = 0, gpuMsNext = 0;
    uint64_t gpuMsSample = 0, gpuMsJobs = 0;
    std::atomic<float> infoPrepEv { 0 };
    std::atomic<uint64_t> historyBits { 0 };
    std::atomic<uint32_t> historyCount { 0 };
    bool consumed = true;
@NETWORKMS@
    void Push()
    {
@PUSH@
    }
};

static std::vector<float> Window(Session& s)
{
    std::vector<float> w;
    const uint32_t first = s.gpuMsCount < kGpuSamples ? 0 : s.gpuMsNext;
    for (uint32_t i = 0; i < s.gpuMsCount; ++i)
        w.push_back(s.gpuMs[(first + i) % kGpuSamples]);
    return w;
}

static uint64_t Ms(double ms) { return static_cast<uint64_t>(ms * 1e6 + .5); }   // timestamp_ns = 1

// One job: record_all once (the read happens in it), then RunNetwork's push.
static void Job(RuntimeMock& rt, Session& s, bool split = false, uint32_t passes = 1)
{
    rt.Record(split, passes);
    s.Push();
}

static bool Same(const std::vector<float>& a, const std::vector<float>& b)
{
    if (a.size() != b.size())
        return false;
    for (size_t i = 0; i < a.size(); ++i)
        if (std::fabs(a[i] - b[i]) > 1e-4f)
            return false;
    return true;
}

static std::string Text(const std::vector<float>& v)
{
    std::string t = "[";
    for (size_t i = 0; i < v.size(); ++i)
        t += (i ? ", " : "") + std::to_string(v[i]).substr(0, 5);
    return t + "]";
}

template <class I> static bool Counters(const I& impl)
{
    if constexpr (requires { impl.counters; })
    {
        {
            const auto& c = impl.counters;
            std::printf("  counters: %llu records, %llu timed, %llu counted, %llu late, %llu invalid, %llu never ran, "
                        "%llu unmatched\n",
                        (unsigned long long) c.records, (unsigned long long) c.timed,
                        (unsigned long long) c.accepted, (unsigned long long) c.late,
                        (unsigned long long) c.invalid, (unsigned long long) c.stale,
                        (unsigned long long) c.unmatched);
            if (c.records != 12 || c.timed != 12 || c.accepted != 3 || c.late != 2 || c.invalid != 1 ||
                c.stale != 1 || c.unmatched != 1)
            {
                std::printf("FAIL the counters do not add up\n");
                return false;
            }
        }
    }
    return true;
}

template <class I> static int Extra()
{
    if constexpr (requires(I i) { i.counters; })
    {
        // The ring wraps 250 times; every pair is new: all counted, the window keeps the last 120.
        {
            I impl;
            impl.timing_ok = true;
            RuntimeMock rt { &impl };
            Session s;
            s.runtime = &rt;
            for (int i = 0; i < 4; ++i)
                Job(rt, s);
            std::vector<float> all;
            for (int i = 0; i < 1000; ++i)
            {
                const double ms = 3 + (i * 37 % 101) / 10.0;
                const uint64_t b = 5000000000ull + uint64_t(i) * 20000000ull;
                g_answers = { { VK_SUCCESS, { b, b + Ms(ms) } } };
                Job(rt, s);
                all.push_back(float(ms));
            }
            const std::vector<float> last(all.end() - 120, all.end());
            float median = 0, p95 = 0, m2 = 0, p2 = 0;
            s.NetworkMs(median, p95);
            s.NetworkMs(m2, p2);   // asking again changes nothing
            std::vector<float> sorted = last;
            std::sort(sorted.begin(), sorted.end());
            const float wantMedian = (sorted[59] + sorted[60]) / 2, wantP95 = sorted[(120 * 95 + 99) / 100 - 1];
            if (impl.counters.accepted != 1000 || !Same(Window(s), last) || median != wantMedian || p95 != wantP95 ||
                m2 != median || p2 != p95)
            {
                std::printf("FAIL ring wrap / 120-sample window\n");
                return 1;
            }
            std::printf("PASS 1000 recordings, the ring wrapped 250 times: 1000 counted once, the window keeps the "
                        "last 120 (median %.2f, p95 %.2f); asking twice changes nothing\n",
                        median, p95);
        }
        // A 36-bit timestamp counter wraps between two pairs: still newer.
        {
            I impl;
            impl.timing_ok = true;
            impl.timestamp_bits = 36;
            RuntimeMock rt { &impl };
            Session s;
            s.runtime = &rt;
            for (int i = 0; i < 4; ++i)
                Job(rt, s);
            const uint64_t top = (uint64_t(1) << 36) - Ms(10);
            g_answers = { { VK_SUCCESS, { top, top + Ms(4) } }, { VK_SUCCESS, { Ms(20), Ms(25) } } };
            Job(rt, s);
            Job(rt, s);
            if (!Same(Window(s), { 4, 5 }))
            {
                std::printf("FAIL 36-bit wrap: %s\n", Text(Window(s)).c_str());
                return 1;
            }
            std::printf("PASS a 36-bit timestamp counter wrapping between pairs: both counted\n");
        }
        // A queue family with no timestamp bits: nothing is read, nothing counted.
        {
            I impl;
            impl.timing_ok = false;
            RuntimeMock rt { &impl };
            Session s;
            s.runtime = &rt;
            const unsigned before = g_reads;
            for (int i = 0; i < 10; ++i)
                Job(rt, s);
            if (g_reads != before || impl.counters.records != 10 || impl.counters.timed || !Window(s).empty())
            {
                std::printf("FAIL no timestamp support\n");
                return 1;
            }
            std::printf("PASS a queue family without timestamps: 10 records, none timed, empty window\n");
        }
        // Split recordings are not timed; a failed read counts as invalid; the passes' network time is kept apart.
        {
            I impl;
            impl.timing_ok = true;
            impl.split_timing = true;
            impl.timing_stride = 2 + 2 * 3;
            RuntimeMock rt { &impl };
            Session s;
            s.runtime = &rt;
            for (int i = 0; i < 4; ++i)
                Job(rt, s, false, 3);
            Job(rt, s, true, 3);   // split: no pair, no read
            const uint64_t b = 9000000000ull;
            g_answers = {
                { VK_SUCCESS, { b, b + Ms(10), b + Ms(1), b + Ms(3), b + Ms(4), b + Ms(6), b + Ms(7), b + Ms(9) } },
                { VK_ERROR_DEVICE_LOST, {} },
            };
            Job(rt, s, false, 3);
            Job(rt, s, false, 3);
            const auto& c = impl.counters;
            if (c.records != 7 || c.timed != 6 || c.accepted != 1 || c.invalid != 1 || !Same(Window(s), { 10 }) ||
                std::fabs(impl.net_ms - 6) > 1e-4f)
            {
                std::printf("FAIL split / failed read / passes\n");
                return 1;
            }
            std::printf("PASS a split recording is not timed, a failed read is invalid, three passes' network time "
                        "6 ms apart from the 10 ms recording\n");
        }
        // A new runtime (new session, model or resolution): its first sample is never mistaken for the last one.
        {
            I a, b2;
            a.timing_ok = b2.timing_ok = true;
            RuntimeMock ra { &a }, rb { &b2 };
            Session s;
            s.runtime = &ra;
            for (int i = 0; i < 4; ++i)
                Job(ra, s);
            g_answers = { { VK_SUCCESS, { 100, 100 + Ms(4) } } };
            Job(ra, s);
            const uint64_t lastA = ra.timing_sample_id();
            s.runtime = &rb;
            for (int i = 0; i < 4; ++i)
                Job(rb, s);
            g_answers = { { VK_SUCCESS, { 50, 50 + Ms(6) } } };
            Job(rb, s);
            if (rb.timing_sample_id() == lastA || !Same(Window(s), { 4, 6 }))
            {
                std::printf("FAIL a new runtime's sample\n");
                return 1;
            }
            std::printf("PASS a new runtime's first sample has a new id and is counted\n");
        }
    }
    return 0;
}

int main(int argc, char** argv)
{
    const bool all = argc > 1 && std::strcmp(argv[1], "all") == 0;
    // The main sequence.
    {
        Impl impl;
        impl.timing_ok = true;
        RuntimeMock rt { &impl };
        Session s;
        s.runtime = &rt;
        for (int i = 0; i < 4; ++i)   // the ring fills; nothing is read yet
            Job(rt, s);
        const uint64_t b = 1000000000ull;
        g_answers = {
            { VK_SUCCESS, { b, b + Ms(4) } },                       // slot 0: 4 ms
            { VK_NOT_READY, {} },                                   // slot 1
            { VK_NOT_READY, {} },                                   // slot 2
            { VK_SUCCESS, { b + Ms(50), b + Ms(54) } },             // slot 3: another 4 ms
            { VK_SUCCESS, { b + Ms(70), b + Ms(69) } },             // slot 0: invalid pair
            { VK_SUCCESS, { b + Ms(90), b + Ms(97) } },             // slot 1: 7 ms
            { VK_SUCCESS, { b, b + Ms(4) } },                       // slot 2: the first pair again
            { VK_SUCCESS, { b + Ms(50), b + Ms(54) } },             // slot 3: its own pair again (never ran)
        };
        for (int i = 0; i < 8; ++i)
            Job(rt, s);
        const auto w = Window(s);
        float median = 0, p95 = 0;
        s.NetworkMs(median, p95);
        const std::vector<float> want { 4, 4, 7 };
        if (!Same(w, want) || std::fabs(median - 4) > 1e-4f || std::fabs(p95 - 7) > 1e-4f)
        {
            std::printf("FAIL main sequence: the window holds %s (median %.3f, p95 %.3f), expected [4, 4, 7] "
                        "(median 4, p95 7)\n",
                        Text(w).c_str(), median, p95);
            if (w.size() > want.size())
                std::printf("  why: a read that brought no new pair (VK_NOT_READY, an invalid pair, a slot whose "
                            "recording never ran or an old pair) left the previous gpu_ms standing, and RunNetwork "
                            "pushed every positive last_gpu_ms() again\n");
            return 1;
        }
        std::printf("PASS main sequence: window %s, median %.0f ms, p95 %.0f ms\n", Text(w).c_str(), median, p95);
        if (!Counters(impl))
            return 1;
    }
    if (!all)
        return 0;
    return Extra<Impl>();
}

'''


def build(ref):
    rt = source(ref, RUNTIME)
    rh = source(ref, RUNTIME_H)
    se = source(ref, SESSION)
    read = need(cut(rt, '    void read_timing() {', '    // ---- one temporal state per feature'), 'read_timing')
    extra = cut(rt, "    // 2.1.15: each slot's pair as last read", '    // Each pass\'s network is timed too')
    counters = cut(rh, '    struct TimingCounters {', '    TimingCounters timing_counters() const;')
    record_a = need(cut(rt, '    const bool split_recording = split != nullptr;', '    auto& s = impl_->session;'),
                    'the start of record_all\'s timing')
    record_b = need(cut(rt, '    if (timing) {\n        vkCmdWriteTimestamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT',
                        '    return result;\n}\n\nvoid set_input_check'), 'the end of record_all\'s timing')
    netms = need(cut(se, '    void NetworkMs(float& median, float& p95)', '    // The last error, for GetInfo'),
                 'NetworkMs')
    if '    // 2.1.15: the network\'s time window' in netms:
        netms = netms[:netms.index('    // 2.1.15: the network\'s time window')]
    push = need(cut(se, '        historyBits.store((historyBits.load', '        if (netImage.image)'), 'the push')
    return (HARNESS.replace('@COUNTERS@', counters or '')
            .replace('@EXTRA@', extra or '')
            .replace('@READ@', read)
            .replace('@RECORD_A@', record_a)
            .replace('@RECORD_B@', record_b)
            .replace('@NETWORKMS@', netms)
            .replace('@PUSH@', push))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ref', help='a commit to read the sources from (default: the working tree)')
    ap.add_argument('--expect-red', action='store_true', help='the main sequence must fail')
    args = ap.parse_args()
    code = build(args.ref)
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / 'timing215.cpp', Path(tmp) / 'timing215'
        src.write_text(code, encoding='utf-8')
        subprocess.run(CXX + [str(src), '-o', str(exe)], check=True)
        r = subprocess.run([str(exe), 'all'], capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
    label = args.ref or 'working tree'
    if args.expect_red:
        if r.returncode == 1 and 'FAIL main sequence' in r.stdout:
            print(f'PASS timing215 RED: {label} fails the main sequence as expected')
            return 0
        print(f'FAIL timing215 RED: {label} did not fail the main sequence')
        return 1
    if r.returncode:
        return 1
    print(f'PASS timing215: {label} counts each Vulkan timestamp pair once')
    return 0


if __name__ == '__main__':
    sys.exit(main())
