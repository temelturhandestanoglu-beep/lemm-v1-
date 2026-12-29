"""Test real DX12 queue/list bookkeeping with reentrant COM calls and a bounded watchdog."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
amd = parser.parse_args().root / 'OptiScaler/dlssnr/amd'
bridge = (amd / 'AmdBridge.cpp').read_text(encoding='utf-8-sig')
tracker = (amd / 'AwaitingListTracker.h').read_text(encoding='utf-8-sig')
source = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <functional>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

using UINT = unsigned;
#define __uuidof(T) 0
#define SUCCEEDED(hr) ((hr) >= 0)
constexpr int IID_IUnknown = 0;
struct IUnknown {
    std::atomic<int> refs{1};
    IUnknown* identity = nullptr;
    std::function<void()> releasing;
    void AddRef() { assert(refs.fetch_add(1) > 0); }
    void Release() {
        assert(refs.fetch_sub(1) > 0);
        if (releasing) std::exchange(releasing, {})();
    }
    void QueryInterface(int, void** out) {
        auto* id = identity ? identity : this;
        id->AddRef();
        *out = id;
    }
};
using ID3D12CommandQueue = IUnknown;
struct ID3D12CommandList;
namespace DlssNr::Submission {
    struct ILogicalCommandList : IUnknown {
        ID3D12CommandList* native = nullptr;
        ID3D12CommandList* UnsplitNativeList() const { return native; }
    };
}
struct ID3D12CommandList {
    DlssNr::Submission::ILogicalCommandList* logical = nullptr;
    std::function<void()> query;
    int QueryInterface(int, void** out) {
        if (query) std::exchange(query, {})();
        if (!logical) return -1;
        logical->AddRef();
        *out = logical;
        return 0;
    }
};
struct ID3D12GraphicsCommandList : ID3D12CommandList {};
@HOLDER@
@TRACKER@

int main(int argc, char** argv) {
    assert(argc == 2);
    const std::string mode(argv[1]);
    IUnknown a, b, id;
    ConfirmedQueueHolder holder;
    if (mode == "replace" || mode == "clear") {
        holder.Set(&a);
        holder.Set(&a);
        assert(a.refs == 2);
        a.Release();
        bool ran = false;
        a.releasing = [&] {
            auto* current = holder.Get();
            assert(current == (mode == "replace" ? &b : nullptr));
            if (current) current->Release();
            ran = true;
        };
        if (mode == "replace") holder.Set(&b); else holder.Clear();
        holder.Clear();
        assert(ran && a.refs == 0 && b.refs == 1);
    } else if (mode == "identity") {
        assert(holder.Matches(nullptr));
        holder.Set(&a);
        a.releasing = [] { assert(false && "fast identity check took a reference"); };
        assert(holder.Matches(&a) && !holder.Matches(nullptr));
        a.releasing = {};
        assert(!holder.Matches(&b));
        a.identity = b.identity = &id;
        id.releasing = [&] { holder.Clear(); };
        assert(holder.Matches(&b));
        assert(!holder.Get() && a.refs == 1 && b.refs == 1 && id.refs == 1);
    } else if (mode == "threads") {
        auto reader = [&] {
            for (int i = 0; i < 20000; ++i) {
                if (auto* q = holder.Get()) {
                    assert(q == &a || q == &b);
                    q->Release();
                }
            }
        };
        auto writer = [&](IUnknown* q) {
            for (int i = 0; i < 20000; ++i) holder.Set(i % 3 ? q : nullptr);
        };
        std::thread t1(writer, &a), t2(writer, &b), t3(reader), t4(reader);
        t1.join(); t2.join(); t3.join(); t4.join();
        holder.Clear();
        assert(a.refs == 1 && b.refs == 1);
    } else {
        AwaitingListTracker pending;
        ID3D12GraphicsCommandList lists[17];
        auto* goal = &lists[0];
        DlssNr::Submission::ILogicalCommandList logical;
        logical.native = goal;
        ID3D12CommandList wrapper;
        wrapper.logical = &logical;
        ID3D12CommandList* batch[] = {&wrapper};
        pending.Add(goal);
        if (mode == "query" || mode == "release") {
            auto reuse = [&] {
                assert(pending.Contains(goal));
                pending.Clear();
                pending.Add(goal); // Same address, different recording.
            };
            if (mode == "query") wrapper.query = reuse; else logical.releasing = reuse;
            assert(!pending.MatchAndRemove(1, batch));
            assert(pending.Count() == 1 && pending.Contains(goal));
            assert(pending.MatchAndRemove(1, batch) == goal);
            assert(!pending.MatchAndRemove(1, batch) && logical.refs == 1);
        } else {
            assert(mode == "fifo");
            for (auto& list : lists) pending.Add(&list);
            pending.Add(&lists[2]);
            assert(pending.Count() == 16 && !pending.Contains(goal));
            ID3D12CommandList* both[] = {nullptr, &lists[8], &lists[2]};
            assert(pending.MatchAndRemove(3, both) == &lists[8]);
            assert(!pending.Contains(&lists[2]) && pending.Count() == 14);
        }
    }
}
"""
source = source.replace('@HOLDER@', bridge[bridge.index('class ConfirmedQueueHolder'):
                                           bridge.index('static ConfirmedQueueHolder')])
source = source.replace('@TRACKER@', tracker[tracker.index('class AwaitingListTracker'):
                                             tracker.index('} // namespace DlssNr::AmdBridge')])
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'queue'
    subprocess.run(['g++', '-std=c++20', '-O1', '-pthread', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie',
                    '-x', 'c++', '-', '-o', exe], input=source, text=True, check=True)
    failed = []
    for mode in ('replace', 'clear', 'identity', 'query', 'release', 'threads', 'fifo'):
        try:
            subprocess.run([exe, mode], timeout=5, check=True)
        except subprocess.TimeoutExpired:
            failed.append(mode + ' timed out')
        except subprocess.CalledProcessError as exc:
            failed.append(f'{mode} exit {exc.returncode}')
    if failed:
        raise SystemExit(', '.join(failed))
    print('DX12 queue/list reentry, aliasing, concurrent ownership and FIFO passed')
