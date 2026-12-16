"""Exercise the production Streamline inventory probe without a GPU.

Default: replay bind/clear cycles with rotating pointers, then test changes and
resets. With an optional local OptiScaler log, replay only its inventory fields.
No resource addresses or game paths are printed or persisted.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = (ROOT / "OptiScaler/hooks/Streamline_Hooks.cpp").read_text(encoding="utf-8-sig")


def extract(start, end):
    first = SOURCE.index(start)
    return SOURCE[first:SOURCE.index(end, first)]


STUBS = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <iterator>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace sl {
using BufferType = uint32_t;
struct ResourceTag;
}
enum class RRTagSource : uint32_t { SetTag, SetTagForFrame, EvaluateFeature };
enum class BufferType : uint64_t { ScalingOutputAlpha=67 };
struct RRTaggedResourceDiagnostic {
    bool observed=false, present=false, usesExtent=false;
    std::string debugName;
    void* resourceAddress=nullptr;
    uint64_t nativeWidth=0;
    uint32_t nativeHeight=0, effectiveWidth=0, effectiveHeight=0, extentLeft=0, extentTop=0;
    uint32_t format=0, dimension=0, resourceFlags=0, mipLevels=0, arraySize=0, sampleCount=0;
    uint32_t state=UINT32_MAX, lifecycle=0, frameIndex=UINT32_MAX, viewport=UINT32_MAX;
    RRTagSource source=RRTagSource::SetTag;
    uint64_t updateCount=0;
    bool operator==(const RRTaggedResourceDiagnostic&) const = default;
};
struct sl::ResourceTag { sl::BufferType type; RRTaggedResourceDiagnostic value; };
struct SLTaggedResourceInventoryEntry { sl::BufferType type; RRTaggedResourceDiagnostic resource; };
struct SLTagInventoryDiagnostics {
    std::vector<SLTaggedResourceInventoryEntry> resources;
    uint64_t generation=0;
};
static std::mutex rrSignalTagMutex;
static SLTagInventoryDiagnostics slTagInventoryDiagnostics;
static std::atomic_uint64_t writes;
struct StreamlineHooks {
    static void probeSLResourceTag(const sl::ResourceTag&, uint32_t, uint32_t, RRTagSource);
};
static RRTaggedResourceDiagnostic CaptureSLResourceTag(const sl::ResourceTag& tag, uint32_t frame,
                                                        uint32_t viewport, RRTagSource source) {
    auto value=tag.value;
    value.observed=true;
    value.frameIndex=frame;
    value.viewport=viewport;
    value.source=source;
    return value;
}
namespace magic_enum {
constexpr const char* enum_name(uint32_t) { return "format"; }
}
#define LOG_INFO(...) do { ++writes; } while(false)
"""

MAIN = r"""
static void reset() {
    slTagInventoryDiagnostics={};
    writes=0;
}
static bool send(uint32_t type, const RRTaggedResourceDiagnostic& v, uint32_t frame,
                 uint32_t viewport=1, RRTagSource source=RRTagSource::SetTagForFrame) {
    const auto before=writes.load();
    const auto gen=slTagInventoryDiagnostics.generation;
    auto& inventory=slTagInventoryDiagnostics.resources;
    auto lookup=[&]{ return std::find_if(inventory.begin(), inventory.end(),
                                   [=](const auto& entry){ return entry.type==type; }); };
    auto prior=lookup();
    auto expected=CaptureSLResourceTag({type,v},frame,viewport,source);
    expected.updateCount=(prior==inventory.end()?0:prior->resource.updateCount)+1;
    StreamlineHooks::probeSLResourceTag({type,v},frame,viewport,source);
    // Every real clear, bind, pointer and counter must remain visible in the snapshot.
    assert(slTagInventoryDiagnostics.generation==gen+1);
    auto now=lookup();
    assert(now!=inventory.end() && now->resource==expected);
    for (size_t i=1;i<inventory.size();++i) assert(inventory[i-1].type<inventory[i].type);
    return writes!=before;
}
static RRTaggedResourceDiagnostic live(unsigned i) {
    RRTaggedResourceDiagnostic v;
    v.present=true;
    static int handles[4];
    v.resourceAddress=&handles[i%4];
    v.nativeWidth=v.effectiveWidth=2128;
    v.nativeHeight=v.effectiveHeight=1200;
    v.format=41;
    v.dimension=3;
    v.mipLevels=v.arraySize=v.sampleCount=v.resourceFlags=1;
    v.state=0xac3;
    return v;
}
static void output(const char* mode) {
    auto count=slTagInventoryDiagnostics.generation;
    std::cout<<mode<<" updates="<<count<<" log calls="<<writes.load()<<std::endl;
    // A short capture may have a genuinely new tag on every line.
    assert(count && writes>0 && writes<=count);
}
int main(int argc, char**) {
    if (argc==2) {
        unsigned frame,type,present,w,h,ew,eh,format,flags,state,handle;
        while(std::cin>>frame>>type>>present>>w>>h>>ew>>eh>>format>>flags>>state>>handle) {
            auto v=RRTaggedResourceDiagnostic{};
            if (present) {
                v=live(handle); v.nativeWidth=w; v.nativeHeight=h;
                v.effectiveWidth=ew; v.effectiveHeight=eh; v.format=format;
                v.resourceFlags=flags; v.state=state;
            } else if (type==53) {
                // Lifecycle isn't included in a clear line; stress the alternating case.
                v.lifecycle=slTagInventoryDiagnostics.generation%8>=4;
            }
            send(type,v,frame);
        }
        output("capture");
        reset();
    }
    for (unsigned t=0;t<6;++t) assert(send(t,live(t),1));
    assert(slTagInventoryDiagnostics.generation==6 && writes==6);
    reset();
    for (unsigned f=1;f<=7614;++f) {
        auto v=live(f);
        send(0,v,f);
        v.format=34; v.resourceFlags=4; send(1,v,f);
        send(53,{},f);
        v.nativeWidth=v.effectiveWidth=2560; v.nativeHeight=v.effectiveHeight=1440;
        v.format=28; v.resourceFlags=5; send(2,v,f);
        send(0,{},f); send(1,{},f);
        v={}; v.lifecycle=1; send(53,v,f);
        send(2,{},f);
    }
    output("7614 synthetic frames");
    assert(writes*20 <= slTagInventoryDiagnostics.generation);
    assert(slTagInventoryDiagnostics.generation==60912 && writes==7);
    reset();
    auto v=live(1);
    assert(send(0,v,1));
    assert(send(0,{},1));
    assert(!send(0,live(2),2));
    assert(!send(0,{},2));
    assert(send(0,{},3)); // a later frame clears without a live tag
    assert(!send(0,{},4));
    assert(send(0,v,5));
    assert(send(0,{},5));
    unsigned f=6;
    auto changed=[&] {
        assert(send(0,v,f));
        send(0,{},f++);
    };
    ++v.effectiveWidth; changed();
    ++v.nativeHeight; changed();
    ++v.format; changed();
    ++v.dimension; changed();
    ++v.resourceFlags; changed();
    ++v.mipLevels; changed();
    ++v.arraySize; changed();
    ++v.sampleCount; changed();
    ++v.extentTop; changed();
    v.usesExtent=true; changed();
    ++v.state; changed();
    ++v.lifecycle; changed();
    v.debugName="long-lived, nonempty resource label"; changed();
    assert(!send(0,v,f));
    assert(send(0,v,f,2));
    assert(send(0,{},f,2));
    assert(send(0,v,f,2,RRTagSource::EvaluateFeature));
    assert(send(0,{},f,2,RRTagSource::EvaluateFeature));
    assert(send(0,v,UINT32_MAX,2,RRTagSource::SetTag));
    assert(send(0,{},UINT32_MAX,2,RRTagSource::SetTag));
    assert(send(UINT32_MAX,v,10));
    assert(send(UINT32_MAX,{},10));
    assert(send(UINT32_MAX,v,11));
    reset();
    assert(send(0,v,1) && send(0,{},1) && !send(0,v,2));
    assert(!send(0,v,3));
    assert(send(0,{},3));
    reset();
    std::array<std::thread,4> threads;
    for(unsigned i=0;i<4;++i) threads[i]=std::thread([i]{
        for (unsigned n=0;n<10000;++n) {
            StreamlineHooks::probeSLResourceTag({i,live(n)},n,i,RRTagSource::SetTagForFrame);
            StreamlineHooks::probeSLResourceTag({i,{}},n,i,RRTagSource::SetTagForFrame);
        }
    });
    for(auto& t:threads) t.join();
    assert(slTagInventoryDiagnostics.generation==80000 && writes==8);
    std::cout<<"Metadata, resets, expiry and concurrent updates passed\n";
}
"""


def replay(path):
    tag = re.compile(r"slSetTagForFrame type=(\d+) \([^)]+\) frame=(\d+) (.+)")
    metadata = re.compile(r"ptr=(0x\w+).*native=(\d+)x(\d+), effective=(\d+)x(\d+).*"
                          r"format=\w+\((\d+)\).*resourceFlags=(0x\w+), state=(0x\w+)")
    handles = {}
    for line in path.read_text(errors="replace").splitlines():
        if "probeSLResourceTag [SL_TAG_INVENTORY]" not in line:
            continue
        match = tag.search(line)
        if not match:
            raise ValueError("Unsupported tag source")
        kind, frame, value = match.groups()
        if value == "cleared":
            yield f"{frame} {kind} 0 0 0 0 0 0 0 0 0\n"
        else:
            handle, w, h, ew, eh, fmt, flags, state = metadata.search(value).groups()
            idx = handles.setdefault(handle, len(handles))
            yield f"{frame} {kind} 1 {w} {h} {ew} {eh} {fmt} {int(flags,16)} {int(state,16)} {idx}\n"


source = "\n".join((STUBS,
                    extract("static bool HasResourceMetadataChanged(", "static std::string GetD3D12DebugObjectName("),
                    extract("void StreamlineHooks::probeSLResourceTag(", "void StreamlineHooks::logSLTagInventoryDiagnostics("),
                    MAIN))
with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / "inventory"
    args = [os.getenv("CXX", "g++"), "-std=c++20", "-pthread", "-O2", "-Wall", "-Wextra", "-Werror",
            "-Wno-unused-variable", "-x", "c++", "-", "-o", str(target)]
    if os.getenv("SANITIZE") == "1":
        args.extend(["-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
    subprocess.run(args, input=source.encode(), check=True)
    data = "".join(replay(Path(sys.argv[1]))) if len(sys.argv)>1 else ""
    if len(sys.argv)>1 and not data:
        print("No inventory tags in capture; running synthetic checks only", flush=True)
    subprocess.run([str(target)] + (["replay"] if data else []), input=data.encode(), check=True)
