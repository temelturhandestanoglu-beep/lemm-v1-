#!/usr/bin/env python3
"""2.1.15 P0: the Present path's D3D12 GPU time goes into the log only from a slot whose list the GPU had finished.

GpuTime_Dx12 (header and Start/End/ReadGpuTime, cut from the source) runs against mock D3D12 objects: a query heap and
a readback buffer that a list writes only when the scripted GPU runs it, a fence the GPU signals after each list, and
lists that run some frames late or are never submitted. The frame loop is the Present path's order: Start (ticket),
End, ReadGpuTime (the slot two frames back), Signal + Covered after submission.

Checked, for each schedule:
- ReadGpuTime returns the same values as 2.1.14's GpuTime_Dx12 on the same events, so AmdBridge::ReportNeuralMs and
  the continuity decision that reads it get the same input (the Present path still reports every value > 0.1 ms);
- a value the log takes (Done or Unknown) is the duration of the frame its ticket names; a slot read before its list
  ran is Pending, a list never submitted is Missing, and neither reaches the log;
- with 2.1.14's rule (every value into the log) the late schedule puts older rounds' stamps under newer tickets (RED).

  python3 gputime215.py [--ref REV]     (REV: where 2.1.14's GpuTime_Dx12 comes from, default 5c1e4b99)
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from run import CXX

ROOT = Path(__file__).resolve().parents[2]
H = 'OptiScaler/gpu_time/GpuTime_Dx12.h'
CPP = 'OptiScaler/gpu_time/GpuTime_Dx12.cpp'
PRESENT = 'OptiScaler/dlssnr/amd/PresentExperimental.h'


def source(ref, path):
    if ref is None:
        return (ROOT / path).read_text(encoding='utf-8')
    return subprocess.run(['git', '-C', str(ROOT), 'show', f'{ref}:{path}'], check=True, capture_output=True,
                          text=True, encoding='utf-8').stdout


def timer(ref, ns):
    h = source(ref, H)
    h = h[h.index('class GpuTime_Dx12'):h.index('class ScopedGpuTime_Dx12')]
    h = h.replace('class GpuTime_Dx12\n{', 'struct GpuTime_Dx12\n{').replace('  private:', '  public:')
    c = source(ref, CPP)
    c = c[c.index('void GpuTime_Dx12::Start'):]
    return (f'namespace {ns}\n{{\n{h}\nGpuTime_Dx12::GpuTime_Dx12(ID3D12Device*) {{}}\n'
            f'GpuTime_Dx12::~GpuTime_Dx12() {{}}\n{c}\n}} // namespace {ns}\n')


HARNESS = r'''
#include <array>
#include <cstdint>
#include <cstdio>
#include <optional>
#include <set>
#include <vector>

typedef uint64_t UINT64;
typedef unsigned UINT;
typedef long HRESULT;
typedef size_t SIZE_T;
#define FAILED(hr) ((hr) < 0)
#define SUCCEEDED(hr) ((hr) >= 0)
struct D3D12_RANGE { SIZE_T Begin, End; };
enum D3D12_QUERY_HEAP_TYPE { D3D12_QUERY_HEAP_TYPE_TIMESTAMP = 1 };
enum D3D12_QUERY_TYPE { D3D12_QUERY_TYPE_TIMESTAMP = 2 };
struct ID3D12Device {};
struct ID3D12QueryHeap {};

// The GPU: queries and readback, written only when a list runs.
struct Gpu
{
    UINT64 queries[6] {};
    UINT64 readback[6] {};
};
static Gpu g_gpu;

struct ID3D12Resource
{
    HRESULT Map(UINT, const D3D12_RANGE*, void** p) { *p = g_gpu.readback; return 0; }
    void Unmap(UINT, const D3D12_RANGE*) {}
};
struct Op { int kind; UINT a, b; };   // 0 timestamp into query a, 1 resolve a..a+b
struct ID3D12GraphicsCommandList
{
    std::vector<Op> ops;
    void EndQuery(ID3D12QueryHeap*, D3D12_QUERY_TYPE, UINT index) { ops.push_back({ 0, index, 0 }); }
    void ResolveQueryData(ID3D12QueryHeap*, D3D12_QUERY_TYPE, UINT start, UINT n, ID3D12Resource*, UINT64)
    {
        ops.push_back({ 1, start, n });
    }
};
struct ID3D12Fence
{
    UINT64 done = 0;
    UINT64 GetCompletedValue() { return done; }
};
struct ID3D12CommandQueue
{
    HRESULT GetTimestampFrequency(UINT64* f) { *f = 1000000; return 0; }   // 1 tick = 1 us
};

@OLD@
@NEW@

static UINT64 Begin(int f) { return 1000000ull + UINT64(f) * 100000ull; }
static UINT64 End(int f) { return Begin(f) + UINT64(2000 + (f * 7 % 5) * 1000); }   // 2..6 ms
static double Ms(int f) { return double(End(f) - Begin(f)) / 1000.0; }

struct Result
{
    std::vector<double> values;   // ReadGpuTime's values > 0.1 ms: what ReportNeuralMs gets
    int logged = 0, loggedWrong = 0, pending = 0, missing = 0, done = 0, unknown = 0;
};

// Frames 0..n-1. A submitted list runs `lag` frames late (0: before the next frame); `never` lists are not submitted.
template <class T> static Result Run(int n, int lag, const std::set<int>& never, bool cover)
{
    g_gpu = {};
    ID3D12QueryHeap heap;
    ID3D12Resource rb;
    ID3D12Fence fence;
    ID3D12CommandQueue queue;
    T t(nullptr);
    t._queryHeap = &heap;
    t._readbackBuffer = &rb;
    t._init = true;
    if constexpr (requires { t.CoversEverySubmission(); })
        if (cover)
            t.CoversEverySubmission();
    struct Pending
    {
        int frame;
        std::vector<Op> ops;
        UINT64 serial;
    };
    std::vector<Pending> queued;
    UINT64 serial = 0;
    Result r;
    for (int f = 0; f < n; ++f)
    {
        // The GPU runs what is due, in order.
        while (!queued.empty() && queued.front().frame + lag < f)
        {
            for (const Op& op : queued.front().ops)
                if (op.kind == 0)
                    g_gpu.queries[op.a] = op.a % 2 ? End(queued.front().frame) : Begin(queued.front().frame);
                else
                    for (UINT i = 0; i < op.b; ++i)
                        g_gpu.readback[op.a + i] = g_gpu.queries[op.a + i];
            fence.done = queued.front().serial;
            queued.erase(queued.begin());
        }
        ID3D12GraphicsCommandList cmd;
        t.StartTagged(&cmd, UINT64(f + 1));
        t.End(&cmd);
        if (auto ms = t.ReadGpuTime(&queue); ms.has_value() && ms.value() > .1)
        {
            r.values.push_back(ms.value());
            bool toLog = true;
            if constexpr (requires { t.LastCompletion(); })
            {
                const auto c = t.LastCompletion();
                r.done += c == T::Completion::Done;
                r.pending += c == T::Completion::Pending;
                r.missing += c == T::Completion::Missing;
                r.unknown += c == T::Completion::Unknown;
                toLog = c == T::Completion::Done || c == T::Completion::Unknown;
            }
            if (toLog)
            {
                ++r.logged;
                const int frame = int(t.ReadTicket()) - 1;
                if (ms.value() != Ms(frame))
                    ++r.loggedWrong;
            }
        }
        if (!never.count(f))
        {
            queued.push_back({ f, cmd.ops, ++serial });
            if constexpr (requires { t.Covered(&fence, serial); })
                if (cover)
                    t.Covered(&fence, serial);
        }
    }
    return r;
}

int main()
{
    struct Case
    {
        const char* name;
        int lag;
        std::set<int> never;
        bool cover;
    } cases[] = {
        { "GPU keeps up (runs before the next frame)", 0, {}, true },
        { "GPU one frame behind", 1, {}, true },
        { "GPU two frames behind (the slot is read before its list runs)", 2, {}, true },
        { "GPU three frames behind", 3, {}, true },
        { "lists 10, 11 and 40 never submitted", 0, { 10, 11, 40 }, true },
        { "a caller that gives no fence (2.1.14's rule)", 2, {}, false },
    };
    bool red = false;
    for (const Case& k : cases)
    {
        const Result before = Run<Old::GpuTime_Dx12>(200, k.lag, k.never, k.cover);
        const Result after = Run<New::GpuTime_Dx12>(200, k.lag, k.never, k.cover);
        if (before.values != after.values)
        {
            std::printf("FAIL %s: ReadGpuTime's values differ from 2.1.14's (ReportNeuralMs would change)\n", k.name);
            return 1;
        }
        if (k.cover && after.loggedWrong)
        {
            std::printf("FAIL %s: %d logged values belong to another frame than their ticket\n", k.name,
                        after.loggedWrong);
            return 1;
        }
        if (k.cover && k.lag >= 2 && !after.pending)
        {
            std::printf("FAIL %s: no slot was found pending\n", k.name);
            return 1;
        }
        if (k.cover && !k.never.empty() && after.missing < 1)
        {
            std::printf("FAIL %s: the unsubmitted lists were not found\n", k.name);
            return 1;
        }
        if (!k.cover && (after.unknown != int(after.values.size()) || after.logged != before.logged))
        {
            std::printf("FAIL %s: a caller without a fence must keep 2.1.14's behaviour\n", k.name);
            return 1;
        }
        red |= k.cover && before.loggedWrong > 0;
        std::printf("PASS %s: %zu values, identical to 2.1.14 (ReportNeuralMs input unchanged); log took %d (done %d, "
                    "unknown %d), kept out %d pending and %d missing; wrong frame in the log: 2.1.14 %d, 2.1.15 %d\n",
                    k.name, after.values.size(), after.logged, after.done, after.unknown, after.pending,
                    after.missing, before.loggedWrong, after.loggedWrong);
    }
    if (!red)
    {
        std::printf("FAIL no schedule showed 2.1.14 logging an older round under a newer ticket: the test shows "
                    "nothing\n");
        return 1;
    }
    return 0;
}
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ref', default='5c1e4b99', help="2.1.14's commit")
    args = ap.parse_args()
    # The Present path still reports every value above 0.1 ms to the continuity decision, as 2.1.14 did.
    present = source(None, PRESENT)
    block = present[present.index('if (auto ms = neuralTimer->ReadGpuTime(queue.Get());'):]
    block = block[:block.index('const auto dumpDir')]
    # The outer `if` body is indented 16 spaces; the log's inner `if` body 20.
    if not re.search(r'ms\.has_value\(\) && ms\.value\(\) > \.1\)\s*\{', block) or \
            block.count('ReportNeuralMs') != 1 or \
            not re.search(r'\n {16}DlssNr::AmdBridge::ReportNeuralMs\(static_cast<float>\(ms\.value\(\)\)\);', block):
        print('FAIL gputime215: ReportNeuralMs is no longer reported for every value above 0.1 ms')
        return 1
    if 'neuralTimer->Covered(fence.Get(), serial);' not in present:
        print('FAIL gputime215: the Present path does not cover its submission with the fence')
        return 1
    code = HARNESS.replace('@OLD@', timer(args.ref, 'Old')).replace('@NEW@', timer(None, 'New'))
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / 'gputime215.cpp', Path(tmp) / 'gputime215'
        src.write_text(code, encoding='utf-8')
        subprocess.run(CXX + [str(src), '-o', str(exe)], check=True)
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
    if r.returncode:
        return 1
    print('PASS gputime215: D3D12 GPU samples reach the log only from finished lists; the continuity input is '
          "2.1.14's")
    return 0


if __name__ == '__main__':
    sys.exit(main())
