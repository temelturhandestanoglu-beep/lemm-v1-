"""Compile the actual Mochizuki bridge receipt and loss teardown against CPU D3D12/Vulkan stubs."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
core = root / 'third_party/mochizuki/windows/src/core'
src = (root / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
binary = (core / 'nr_pipeline_binary.hpp').read_text()

def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]

cpp = r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <set>
#include <cstdio>
#include <cstdlib>
#include <new>
#include "nr_gpu_completion.hpp"
static int fail=-1;
void* operator new(size_t size) {
    if(fail>0 && --fail==0) throw std::bad_alloc();
    if(void* p=std::malloc(size ? size : 1)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept {std::free(p);}
void operator delete(void* p,size_t) noexcept {std::free(p);}
using UINT64 = uint64_t;
using VkDevice = unsigned;
using VkSemaphore = unsigned;
using HANDLE = unsigned;
struct ID3D12Fence {
    unsigned refs = 1, probes = 0;
    uint64_t at = 0;
    void AddRef() { assert(refs); ++refs; }
    void Release() { assert(refs); --refs; }
    uint64_t GetCompletedValue() { assert(refs); ++probes; return at; }
};
void CloseHandle(HANDLE) {}
void vkDestroySemaphore(VkDevice,VkSemaphore,void*) {}
namespace nr::binary {
@registry@
}
@fence@
struct Session {
    SharedFence fromVk, toVk;
    struct Queue {
        unsigned follows=0, signals=0;
        int Signal(ID3D12Fence*, UINT64) { ++signals; return 0; }
    } q;
    int Follow(Queue* producer) { ++producer->follows; return 0; }
    void Check(int result, const char*) { assert(!result); }
    UINT64 producedValue=0,finishedValue=0,lastSignalled=0;
    struct { VkDevice device=9; } vk;
    struct { UINT64 produced,finished; bool followed,signalled; } sub{};
    struct Hold { void release() { ++count; } int count=0; } runtime, built, reuseSlots;
    struct Retired { Hold network; };
    std::vector<Retired> retired{2};
    bool gpuUsed=true, deviceLost=true, rereleased=false, queuesReleased=false;
    void Rerelease() { rereleased=true; }
    void ReleaseGameQueues() { queuesReleased=true; }
    void OnLoss() {
@teardown@
    }
    void submit(nr::gpu::Ticket ticket, UINT64 serial) {
        auto producer=&q;
        sub={};
        producedValue=finishedValue=serial-1;
@submit@
    }
};
int main() {
    using namespace nr::gpu;
    using namespace nr::binary;
    // Fail each allocation on the path to Signal, including control block and copied receipt.
    int injected=0;
    for(int nth=1;nth<=64;++nth) {
        Session s;
        ID3D12Fence fence;
        s.fromVk.fence=&fence;
        auto ticket=std::make_shared<Recording>();
        ticket->children.push_back(std::make_shared<Recording>());
        fail=nth;
        bool success=false;
        try {s.submit(ticket,7);success=true;}
        catch (const std::bad_alloc&) {++injected;}
        fail=-1;
        assert(s.q.follows==unsigned(success) && s.q.signals==unsigned(success));
        assert(s.sub.followed==success && s.sub.signalled==success);
        s.fromVk.Release(9);
        assert(!fence.refs);
        if(success)break;
    }
    assert(injected>0 && injected<64);
    std::printf("PASS %d allocation failures before queue signal\n",injected);
    // Recreate the observer on the same SharedFence object. An old callback cannot bind to the new fence.
    {
        Session s;
        ID3D12Fence old,current;
        s.fromVk.fence=&old;
        auto stale=std::make_shared<Recording>();
        s.submit(stale,3);
        s.fromVk.Release(9);
        assert(!old.refs);
        s.fromVk.fence=&current;
        auto fresh=std::make_shared<Recording>();
        s.submit(fresh,1);
        current.at=9;
        assert(!stale->ready() && !current.probes);
        assert(fresh->ready() && current.probes);
        s.fromVk.Release(9);
        assert(!current.refs);
    }
    for (unsigned run=0;run<1000;++run) {
        ID3D12Fence fence;
        auto t=std::make_shared<Recording>();
        {
            Session s;
            s.fromVk.fence=&fence;
            assert(!enabled(9) && !device_codes.count(9));
            mark(9); device_codes[9].mach=42;
            mark(10); device_codes[10].mach=43;
            s.submit(t,7);
            t->touched-=std::chrono::seconds(3);
            submissions+=kFallbackSubmissions;
            assert(!t->ready() && !t->strict_ready());
            fence.at=UINT64_MAX;
            assert(!t->ready() && !t->capture_ready());
            // A forced signal can fall back to a normal value. It must never revive a lost recording.
            fence.at=8;
            assert(!t->ran_ready() && !t->ready() && !t->quiet_ready() && !t->strict_ready());
            auto pending=std::make_shared<Recording>();
            s.submit(pending,10);
            t=pending;
            s.OnLoss();
            assert(s.rereleased && s.queuesReleased);
            assert(!enabled(9) && !device_codes.count(9));
            assert(enabled(10) && device_codes.at(10).mach==43);
            forget(10);
        }
        // The abandoned Vulkan network may still hold its receipts. Never touch a dead session's fence.
        assert(fence.refs==1);
        const auto before=fence.probes;
        fence.at=11;
        assert(!t->ready() && !t->strict_ready() && before==fence.probes);
        fence.Release();
        assert(!fence.refs);
        ID3D12Fence normal;
        Session clean;
        clean.fromVk.fence=&normal;
        auto a=std::make_shared<Recording>(), b=std::make_shared<Recording>();
        clean.submit(a,1);clean.submit(b,2);
        normal.at=1;
        assert(a->ready() && !b->ready());
        normal.at=2;
        assert(b->ready());
        clean.fromVk.Release(9);
        assert(!normal.refs);
    }
    puts("PASS 1000 lost and 1000 clean sessions, sticky removal, stale receipts, device-handle reuse");
}
"""
cpp = cpp.replace('@registry@',cut(binary,'inline std::mutex devices_mutex;', '// A failure of ACO'))
fence = cut(src,'struct SharedFence\n', '// A COM object')
cpp = cpp.replace('@fence@',fence.replace(cut(fence,'    void Create(', '\n    }') + '\n    }', ''))
cpp = cpp.replace('@teardown@',cut(src, '        if (gpuUsed && deviceLost)', '        if (vk.device)\n            vkDeviceWaitIdle'))
cpp = cpp.replace('@submit@',cut(src[src.index('        // The producer half is already on the game queue: after Follow'):], '        sub.produced = ++producedValue;', '        if (call == hooks.dropSubmitAt)'))
with tempfile.TemporaryDirectory() as temp:
    opts = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-no-pie'] if os.environ.get('SANITIZE') else []
    for name, code in [('bridge',cpp), ('completion',(Path(__file__).parent/'mochizuki011_gpu_completion.cpp').read_text())]:
        exe = Path(temp) / name
        subprocess.run(['g++','-std=c++20','-O1','-pthread',*opts,'-I',core,'-I',Path(__file__).parent,'-x','c++','-','-o',exe],
                       input=code, text=True, check=True)
        subprocess.run([exe],check=True)
