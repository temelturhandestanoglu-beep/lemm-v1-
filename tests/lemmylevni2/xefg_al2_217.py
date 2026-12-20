"""CPU-only XeFG presenter replay. Classifications are observed, not display ground truth."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler/low_latency'
common = (root / 'input/input_common.cpp').read_text(encoding='utf-8-sig')
al2 = (root / 'low_latency_tech/ll_antilag2.cpp').read_text(encoding='utf-8-sig')
header = (root / 'low_latency_tech/ll_antilag2.h').read_text(encoding='utf-8-sig')


def between(src, start, end):
    first = src.index(start)
    return src[first:src.index(end, first)]


def function(src, name):
    return between(src, 'void ' + name + '(', '\n}') + '\n}\n'


cpp = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <mutex>
#include <optional>
#include <string>

#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_TRACE_LOWLATENCY(...) ((void)0)
struct IUnknown {};
struct ID3D12CommandQueue : IUnknown {
    int refs = 0;
    void AddRef() { ++refs; }
    void Release() { assert(refs > 0); --refs; }
};
enum class FGOutput { XeFG };
enum class MarkerType { OUT_OF_BAND_RENDERSUBMIT_START, OUT_OF_BAND_RENDERSUBMIT_END,
                        OUT_OF_BAND_PRESENT_START, OUT_OF_BAND_PRESENT_END };
struct MarkerParams { uint64_t frame_id; MarkerType marker_type; std::optional<bool> interpolated {}; };
struct FakeFG {
    bool paused = false;
    unsigned requested = 0;
    bool IsActive() const { return true; }
    bool IsPaused() const { return paused; }
    unsigned GetInterpolatedFrameCount() const { return requested - 1; }
} fg;
struct State {
    FGOutput activeFgOutput = FGOutput::XeFG;
    FakeFG* currentFG = &fg;
    bool fgOnlyGenerated = false;
    uint64_t frameCount = 1;
    static State& Instance() { static State s; return s; }
};
namespace OpenFG {
int PacerOwnFrames() { return 0; }
bool PacerOwnRecently() { return false; }
bool MultiplierChangedRecently() { return false; }
bool PacerDynamic() { return false; }
}
namespace ReflexHooks { int dlssgFrameCountToGenerate() { return 0; } }
struct AntiLag2 {
    @AL2_FIELDS@
    std::string types;
    unsigned explicitReal = 0;
    uint64_t batch = 0;
    void set_fg_type(bool generated, uint64_t id) {
        assert(id == batch);
        types += generated ? 'G' : 'R';
    }
    void set_async_marker(IUnknown*, const MarkerParams&);
};
@AL2@
struct Context { void* get_tech_context() { return this; } } context;
AntiLag2 tech;
std::atomic<AntiLag2*> currently_active_tech{&tech};
std::atomic<Context*> xefg_xell{&context};
std::atomic<ID3D12CommandQueue*> xefg_present_queue{};
std::atomic_uint64_t xefg_frame_id{};
@BATCH@
namespace InputCommon {
@MARKERS@
void fg_output_present(ID3D12CommandQueue* presentQueue, bool presented) {
    @XE@
}
}
using namespace InputCommon;
ID3D12CommandQueue q1, q2;
uint32_t id = 0;
unsigned calls = 0;
void enqueue(unsigned requested) {
    fg.requested = requested;
    xefg_marker(&context, ++id, 80860000);
    xefg_marker(&context, id, 80860001);
}
std::string run(unsigned requested, unsigned actual, unsigned statusAt, bool oncePerGame) {
    auto before = xefg_frame_id.load();
    enqueue(requested);
    tech.batch = id;
    tech.types.clear();
    auto& frames = State::Instance().frameCount;
    auto* q = (id & 1) ? &q1 : &q2;
    tech.last_present_marker_framecount = frames;
    for (unsigned i = 0; i <= actual; ++i) {
        if (i == statusAt) xefg_present_status(before, actual);
        if (i == actual) break;
        if (!oncePerGame) tech.last_present_marker_framecount = frames;
        auto explicitBefore = tech.explicitReal;
        fg_output_present(q, false);
        ++frames;
        fg_output_present(q, true);
        const bool knownSingle = i == 0 && actual == 1 && statusAt == 0 && !State::Instance().fgOnlyGenerated;
        assert(tech.explicitReal == explicitBefore + (knownSingle ? 1u : 0u));
        if (knownSingle) assert(tech.types == "R");
        ++calls;
        assert(tech.types.size() == i+1);
        assert(q->refs == 1 && q1.refs+q2.refs == 1);
    }
    assert(xefg_batch.frames == actual && xefg_batch.presented == actual);
    assert(xefg_batches.empty());
    return tech.types;
}
int main() {
    auto startup = run(5,1,0,true);
    assert(startup == "R");
    State::Instance().fgOnlyGenerated = true;
    run(5,1,0,true); // No inference while using the generated-only diagnostic.
    State::Instance().fgOnlyGenerated = false;
    auto early = run(5,1,0,true);
    auto late = run(5,1,1,true);
    std::printf("5x -> 1 start/early/late: %s/%s/%s\n", startup.c_str(), early.c_str(), late.c_str());
    unsigned ambiguous = 0;
    for (unsigned n = 2; n <= 8; ++n) {
        auto a = run(n,n,0,false), b = run(n,n,n,true);
        std::printf("%ux markers every present/every real: %s/%s\n",n,a.c_str(),b.c_str());
        for (unsigned j = 0; j != 1000; ++j) {
            auto t = run(n,n,j%(n+1),false);
            assert(t == a);
        }
        for (unsigned actual = 1; actual < n; ++actual) {
            for (unsigned when = 0; when <= actual; ++when) {
                run(n,actual,when,true);
                if (when == actual) ++ambiguous;
            }
        }
    }
    // Queued status updates must not modify an already presenting batch.
    auto before = xefg_frame_id.load();
    enqueue(5); tech.batch = id;
    fg_output_present(&q1, false); fg_output_present(&q1,true);
    xefg_present_status(before, 2);
    assert(xefg_batch.frames == 2 && xefg_batch.presented == 1);
    before = id; enqueue(4);
    xefg_present_status(before, 1);
    xefg_present_status(id, 8); xefg_present_status(before, 0);
    assert(xefg_batch.frames == 2 && xefg_batches.back().frames == 1);
    fg_output_present(&q1,false); fg_output_present(&q1,true);
    tech.batch = id;
    fg_output_present(&q2,false); fg_output_present(&q2,true);
    assert(xefg_batch.frame_id == id && xefg_batch.frames == 1 && xefg_batches.empty());
    for (int i = 0; i < 20; ++i) enqueue(4);
    assert(xefg_batches.size() == xefg_max_batches && xefg_batches.back().frame_id == id);
    fg.paused = true; enqueue(4);
    assert(xefg_batches.empty() && xefg_batch.frame_id == 0);
    xefg_present_queue.exchange(nullptr)->Release();
    assert(q1.refs == 0 && q2.refs == 0);
    std::printf("%u simulated presents + 3 queued, %u shortened batches with late status. "
                "Frame order unknown. No driver, no latency measurement.\n", calls, ambiguous);
}
"""
cpp = (cpp.replace('@AL2_FIELDS@', between(header, 'std::atomic<uint64_t> last_present_marker_framecount',
                                          'HRESULT al2_sleep'))
       .replace('@AL2@', function(al2, 'AntiLag2::set_async_marker').replace(
           'static uint64_t previous_frame_id', 'if (marker_params.interpolated == false) ++explicitReal; static uint64_t previous_frame_id'))
       .replace('@BATCH@', between(common, 'struct XeFGBatch', '} // namespace'))
       .replace('@MARKERS@', function(common, 'InputCommon::xefg_marker').replace('InputCommon::', '')
                + function(common, 'InputCommon::xefg_present_status').replace('InputCommon::', ''))
       .replace('@XE@', between(common[common.index('void InputCommon::fg_output_present('):],
                                'if (State::Instance().activeFgOutput == FGOutput::XeFG)', '\n    }') + '\n    }'))
with tempfile.TemporaryDirectory() as work:
    exe = str(Path(work) / 'xefg_al2')
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O2', '-pthread', '-x', 'c++',
                    '-', '-o', exe], input=cpp, text=True, check=True)
    subprocess.run([exe], check=True)
