// CPU fixture. @...@ sections are compiled directly from the product by aco_recovery222.py.
#include <map>
#include <vector>
#include <array>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#if __has_include(<vulkan/vulkan_core.h>)
#include <vulkan/vulkan_core.h>
#else
enum VkResult { VK_SUCCESS=0, VK_TIMEOUT=2, VK_ERROR_OUT_OF_HOST_MEMORY=-1, VK_ERROR_OUT_OF_DEVICE_MEMORY=-2,
                VK_ERROR_DEVICE_LOST=-4, VK_ERROR_MEMORY_MAP_FAILED=-5, VK_ERROR_INITIALIZATION_FAILED=-3 };
enum VkFormat { VK_FORMAT_UNDEFINED=0, VK_FORMAT_R8G8B8A8_UNORM=37, VK_FORMAT_R16G16B16A16_SFLOAT=97 };
#endif
// Distinct overloads, no numeric overlap between the HRESULT test doubles and VkResult.
using HRESULT = int32_t;
enum DXGI_FORMAT { DXGI_FORMAT_UNKNOWN, DXGI_FORMAT_R16G16B16A16_FLOAT };
constexpr HRESULT S_OK=0, DXGI_ERROR_DEVICE_REMOVED=-101, DXGI_ERROR_DEVICE_RESET=-102,
                  DXGI_ERROR_DEVICE_HUNG=-103, E_OUTOFMEMORY=-104, E_INVALIDARG=-105;
constexpr int ERROR_TIMEOUT=1460;
constexpr HRESULT HRESULT_FROM_WIN32(int n) { return -n; }
constexpr bool FAILED(HRESULT hr) { return hr < 0; }
static_assert(!std::is_same_v<HRESULT, VkResult>);
namespace nr::binary {
@BINARY@
}
namespace nrvk {
@NRVK@
}
@ERROR@
static std::atomic<bool> g_buildOomInjected {};
struct FakeFence {
    unsigned calls = 0;
    uint64_t last = 0;
    HRESULT Signal(uint64_t value) { ++calls; last = value; return S_OK; }
};
@FIXTURE@
constexpr int32_t MZ_NR_FAILED=5, MZ_NR_UNAVAILABLE=4;
int32_t Fail(int32_t code, const char*) { return code; }
@GUARD@

#define CHECK(x) do { if (!(x)) throw std::runtime_error(#x); } while(false)
using B = nr::binary::VkFailure;
constexpr auto ram=VK_ERROR_OUT_OF_HOST_MEMORY, vram=VK_ERROR_OUT_OF_DEVICE_MEMORY, lost=VK_ERROR_DEVICE_LOST;
constexpr std::array codes {ram,vram,lost};
static NetworkKey silver()
{
    NetworkKey k {2560,1440,VK_FORMAT_R16G16B16A16_SFLOAT};
    k.int4=true;
    return k;
}
static const NetworkKey key=silver();
static const Geometry frame {2560,1440,DXGI_FORMAT_R16G16B16A16_FLOAT,VK_FORMAT_R16G16B16A16_SFLOAT};
struct Trial : Session
{
    std::string why;
    explicit Trial(int queue=2)
    {
        vk.buildQueue=queue;
        vram.usage=2000;
        net=key;
        net.int4=false; // working network while switching to Silver Optimized
        geometry=frame;
    }
    bool ensure(const NetworkKey& k=key, const Geometry& g=frame, bool reserve=false)
    {
        return EnsureNetwork(k,g,nullptr,why,reserve);
    }
    void begin()
    {
        auto before=starts;
        CHECK(ensure()==(vk.buildQueue!=vk.queue));
        CHECK(building && !buildDone && starts==before+1 && buildKey==key);
    }
    int finish(VkResult code, bool grid=false)
    {
        gridBuild=grid;
        Complete(code);
        return Guard(this,[&] { return EnsureFrameNetwork(key,frame,nullptr,why) ? 0 : 1; });
    }
};

static void classify(VkResult code)
{
    Trial s;
    s.begin();
    int rc=s.finish(code);
    const auto& h=s.buildHold;
    std::printf("import binary: %d, kind=%s, retry=%d, delay=%llu ms, lost=%d, releases=%u\n",
                int(code),KindName(s.buildErrorKind),h.again,(unsigned long long)(h.again?h.until-tick:0),
                int(s.deviceLost.load()),s.fence.calls);
    CHECK(std::string(s.buildError).ends_with("import binary: "+std::to_string(int(code))));
    if(code==lost)
    {
        CHECK(s.buildErrorKind==NrError::DeviceLost && rc==MZ_NR_FAILED);
        CHECK(!h.active && !h.again && !h.oomFailures && s.deviceLost && s.failed);
    }
    else
    {
        CHECK(s.buildErrorKind==NrError::OutOfMemory && rc==0);
        CHECK(h.oomFailures==1 && h.again && h.until==tick+5000 && !s.deviceLost && !s.failed);
    }
}

static void sessionLoss()
{
    for(int q:{1,2}) for(bool grid:{false,true})
    {
        Trial s(q);
        s.begin();
        CHECK(s.finish(lost,grid)==MZ_NR_FAILED);
        CHECK(s.deviceLost && s.failed && s.released && s.fence.calls==1 && s.fence.last==UINT64_MAX);
        CHECK(!s.buildHold.active && !s.buildHold.oomFailures);
        tick+=1'000'000;
        for(bool drain:{false,true})
            CHECK(Guard(&s,[&]{ s.ensure(); return 0; },drain)==MZ_NR_UNAVAILABLE);
        CHECK(!s.building && s.starts==1 && s.fence.calls==1);
        s.Lose("duplicate notification");
        CHECK(s.fence.calls==1);
    }
    // A loss during an OOM retry must end the session, not increment its OOM count.
    Trial retry;
    retry.begin();
    CHECK(retry.finish(ram)==0);
    tick+=5000;
    retry.begin();
    CHECK(retry.finish(lost)==MZ_NR_FAILED && retry.buildHold.oomFailures==1);
    CHECK(retry.deviceLost && retry.fence.calls==1 && retry.starts==2);
    Trial direct;
    CHECK(Guard(&direct,[]{ nr::binary::check(lost,"import binary"); return 0; })==MZ_NR_FAILED);
    CHECK(direct.deviceLost && direct.fence.calls==1);
}

static void retries(VkResult code, bool grid)
{
    Trial s;
    auto old=s.runtime.get();
    constexpr unsigned delays[]={5000,30000,120000,0};
    for(unsigned i=0;i<4;++i)
    {
        s.begin();
        CHECK(s.finish(code,grid)==0);
        auto& h=s.buildHold;
        CHECK(h.key==key && h.active && h.oomFailures==i+1 && h.again==(i<3));
        CHECK(h.until==tick+delays[i]);
        if(i<3)
        {
            CHECK(h.Holds(key,h.until-1) && !h.Holds(key,h.until) && !h.Holds(key,h.until+1));
            tick=h.until-1;
        }
        else tick+=86'400'000;
        const auto reads=s.vram.reads;
        for(int j=0;j<64;++j) CHECK(s.ensure());
        CHECK(s.runtime.get()==old && !s.resetPending && s.starts==i+1 && !s.building);
        CHECK(h.Holds(key,tick) && h.oomFailures==i+1 && reads==s.vram.reads);
        ++tick;
    }
    CHECK(!s.buildHold.again && s.starts==4 && !s.released);
}

static void resetAfterInstall()
{
    Trial s;
    s.begin();
    CHECK(s.finish(ram)==0);
    tick+=5000;
    s.begin();
    CHECK(s.finish(VK_SUCCESS)==0 && s.net==key && s.runtime && s.resetPending);
    CHECK(!s.buildHold.active && !s.buildHold.oomFailures && s.buildHold.until==0);
    // A new frame needs the same model after the previous one is released.
    s.runtime.reset();
    CHECK(!s.ensure() && s.starts==3);
    CHECK(s.finish(vram)==1);
    CHECK(s.buildHold.oomFailures==1 && s.buildHold.again && s.buildHold.until==tick+5000);
}
static void differentKey()
{
    for(unsigned diff=0;diff<3;++diff)
    {
        Trial s;
        s.runtime.reset();
        CHECK(!s.ensure() && s.building);
        CHECK(s.finish(vram)==1);
        auto k=key;
        auto g=frame;
        if(diff==0) k.int4=false;
        if(diff==1) k.width=g.width=1920;
        if(diff==2) k.format=g.netFormat=VK_FORMAT_R8G8B8A8_UNORM;
        CHECK(s.buildHold.Holds(key,tick) && !s.buildHold.Holds(k,tick));
        auto reads=s.vram.reads;
        CHECK(!s.ensure(k,g) && s.vram.reads>reads && s.starts==2 && s.buildKey==k);
    }
}
static void compatible()
{
    for(int q:{1,2}) for(bool grid:{false,true}) for(auto e:{ram,vram})
    {
        Trial s(q);
        auto active=s.runtime.get();
        auto prior=s.net;
        s.begin();
        CHECK(s.finish(e,grid)==0 && s.ensure());
        CHECK(s.runtime.get()==active && s.net==prior && s.geometry==frame && !s.resetPending);
        CHECK(!s.drains && !s.waits && s.historyBits==3 && s.historyCount==2 && !s.retired);
        CHECK(!s.ensure(key,frame,true));
        auto other=frame;
        ++other.motionWidth;
        CHECK(!s.ensure(key,other));
        ++s.net.width;
        CHECK(!s.ensure());
        s.net=prior;
        s.net.format=VK_FORMAT_R8G8B8A8_UNORM;
        CHECK(!s.ensure() && s.starts==1);
        s.net=prior;
        CHECK(s.ensure() && !s.building && s.runtime.get()==active);
    }
}
static void legacy()
{
    for(auto code:codes)
    {
        try { nrvk::check(code,"allocate"); CHECK(false); }
        catch(const std::exception& e)
        {
            CHECK(KindOf(e)==(code==lost ? NrError::DeviceLost : NrError::OutOfMemory));
            CHECK((dynamic_cast<const nrvk::HostMemoryError*>(&e)!=nullptr)==(code==ram));
        }
    }
    CHECK(KindOf(nrvk::HostMemoryError("memory map failed"))==NrError::OutOfMemory);
    CHECK(KindOf(std::runtime_error("legacy: VkResult=-2"))==NrError::OutOfMemory);
    Trial s;
    s.begin();
    s.Complete(VK_SUCCESS,true);
    CHECK(!s.built && s.buildErrorKind==NrError::OutOfMemory && s.ensure());
    CHECK(s.buildHold.again && s.buildHold.until==tick+5000);
    tick+=5000;
    s.begin();
    s.Complete(VK_SUCCESS,true);
    CHECK(s.ensure() && s.runtime && s.net==key && !s.buildHold.active);
}
static void controls()
{
    CHECK(KindOf(NrError(NrError::Invalid,"VkResult=-4",lost))==NrError::Invalid);
    CHECK(KindOf(std::bad_alloc())==NrError::OutOfMemory);
    CHECK(KindOf(std::invalid_argument("VkResult=-4"))==NrError::Invalid);
    CHECK(KindOf(std::runtime_error("[unsupported] format"))==NrError::Unsupported);
    CHECK(KindOf(VK_TIMEOUT)==NrError::Timeout);
    CHECK(KindOf(VK_ERROR_INITIALIZATION_FAILED)==NrError::Other);
    CHECK(KindOf(E_OUTOFMEMORY)==NrError::OutOfMemory && KindOf(E_INVALIDARG)==NrError::Invalid);
    CHECK(KindOf(DXGI_ERROR_DEVICE_HUNG)==NrError::DeviceLost && KindOf(S_OK)==NrError::Other);
    CHECK(KindOf(HRESULT_FROM_WIN32(ERROR_TIMEOUT))==NrError::Timeout);
}
static void budget()
{
    nr::binary::check(VK_SUCCESS,"ok");
    nrvk::check(VK_SUCCESS,"ok");
    Trial s;
    s.vram.usage=13000;
    CHECK(s.ensure() && !s.starts && s.buildHold.again && !s.buildHold.oomFailures);
    CHECK(s.buildHold.until==tick+10000);
    s.vram.usage=2000;
    tick+=9999;
    CHECK(s.ensure() && !s.starts);
    ++tick;
    s.begin();
    CHECK(s.finish(VK_SUCCESS)==0 && !s.buildHold.active && s.net==key);
    Hold<NetworkKey> strict,allowed;
    CHECK(strict.Failed(key,NrError::Invalid,"invalid")==0 && !strict.again);
    for(unsigned delay:{1000,2000,5000,10000,30000,60000,0})
    {
        CHECK(allowed.Failed(key,NrError::Invalid,"invalid",true)==delay);
        CHECK(allowed.again==(delay!=0));
        tick+=delay;
    }
}

// A13 uses the actual full-bundle dispatcher and Build retry block.
namespace a13 {
std::vector<VkResult> inputs;
std::vector<int> models;
int driver = 0;
namespace nr {
using ::nr::logf;
inline bool build_cfg(const char*) { return false; }
namespace binary {
using ::nr::binary::Error;
using ::nr::binary::VkFailure;
using ::nr::binary::check;
using VkDevice = int;
using VkPipelineCache = int;
using VkPipeline = int;
struct VkComputePipelineCreateInfo {};
VkResult vkCreateComputePipelines(...) { ++driver; return VK_SUCCESS; }
template<class... T> VkResult create_aco(const T&...) {
    check(inputs.at(models.size() - 1), "import binary");
    return VK_SUCCESS;
}
// Exercise the full network, independent of FP16 bundle paths in the environment.
std::string fallback_bundle(const std::string&) { return {}; }
template<class... T> VkResult create_fallback(const T&...) { throw std::logic_error("unexpected FP16 route"); }
@DISPATCH@
} }
struct Config { int network; };
struct ProductRuntime {
    ProductRuntime(int, Config c, int, int, int) {
        models.push_back(c.network);
        nr::binary::create_or_default(0, 0, {}, "g_test.spv", nullptr, 0, nullptr, 0);
    }
};
void TraceModel(...) {}
void build(int network, std::vector<VkResult> results, bool abandon = false) {
    inputs = results;
    models.clear();
    Config config{network}, made_config = config;
    std::unique_ptr<ProductRuntime> made;
    std::string buildReason;
    int host = 0, temporal = 0, key = 0, vk = 0, previousModel = 0;
    @FALLBACK@
}
bool run() try {
    using namespace nr::binary;
    configure("full", {}, {}, {});
    constexpr auto mismatch = VK_ERROR_INITIALIZATION_FAILED;
    for (auto error : {VK_ERROR_OUT_OF_HOST_MEMORY, VK_ERROR_OUT_OF_DEVICE_MEMORY, VK_ERROR_DEVICE_LOST}) {
        for (bool second : {false, true}) {
            try {
                if (second) build(2, {mismatch, error});
                else build(2, {error});
                return false;
            } catch (const VkFailure& failure) {
                if (failure.result != error || driver || !disabled_why().empty() ||
                    models != (second ? std::vector{2, 1} : std::vector{2})) return false;
            }
        }
    }
    try { build(2, {mismatch}, true); return false; }
    catch (const Error&) { if (models != std::vector{2} || driver || !disabled_why().empty()) return false; }
    build(3, {mismatch, VK_SUCCESS});
    if (models != std::vector{3, 0} || driver || !disabled_why().empty()) return false;
    build(2, {mismatch, mismatch});
    if (models != std::vector{2, 1, 1} || driver != 1 || disabled_why().empty()) return false;
    build(1, {});
    return models == std::vector{1} && driver == 2 && !disabled_why().empty();
} catch (const std::exception&) { return false; }
}

// Exercise both optimized networks across an extent change and a return to the prior size.
static void optimizedResize()
{
    for(bool small:{false,true}) for(auto code:{ram,vram}) for(int queue:{1,2})
    {
        Trial s(queue);
        auto k=key;
        k.int4=!small;
        k.experimental=small;
        s.net=k;
        auto next=k;
        auto g=frame;
        next.width=g.width=1920;
        next.height=g.height=1080;
        CHECK(!s.ensure(next,g) && s.building && s.buildKey==next);
        s.Complete(code);
        CHECK(!s.ensure(next,g) && s.buildHold.Holds(next,tick));
        CHECK(s.buildErrorKind==NrError::OutOfMemory && !s.deviceLost);
        CHECK(!s.ensure(next,g) && s.starts==1);
        tick+=5000;
        CHECK(!s.ensure(next,g) && s.starts==2 && s.buildKey==next);
        s.Complete(VK_SUCCESS);
        CHECK(s.ensure(next,g) && s.runtime && s.net==next && !s.buildHold.active);
        CHECK(s.resetPending && !s.historyBits && !s.historyCount);
        CHECK(!s.ensure(k,frame) && s.starts==3 && s.buildKey==k);
        s.Complete(VK_SUCCESS);
        CHECK(s.ensure(k,frame) && s.runtime && s.net==k && !s.buildHold.active);
    }
}

// Actual routed counter predicate and fitted ACO alias. No SPIR-V or GPU dispatch here.
namespace a16 {
static bool enabled=false;
static bool linux_network() { return enabled; }
@I4BASE@
@TCHAIN@
static std::string alias_of(const std::string& name) { return "custom/"+name; }
static std::string shell(const std::string& name, bool fitted)
{
@ALIAS@
    return alias();
}
static void routes()
{
    for(bool linuxPath:{false,true}) for(std::string base:{"fswin32","fswin32nh"})
    {
        enabled=linuxPath;
        CHECK(tchain_kern(base)==linuxPath);
        for(auto suffix:{"p","rv"})
        {
            auto routed=base+suffix;
            auto name="g_"+routed+".spv";
            CHECK(tchain_kern(routed)==tchain_kern(base));
            CHECK(shell(name,true)=="g_"+base+".spv");
            CHECK(shell(name,false)==alias_of(name));
        }
        CHECK(!tchain_kern(base+"rvx"));
        CHECK(shell("g_"+base+"rvx.spv",true)==alias_of("g_"+base+"rvx.spv"));
    }
}
}

int main()
{
    unsigned errors=0;
    auto test=[&](const char* id,auto run) {
        tick=100000;
        try { run(); CHECK(live==0); std::printf("PASS %s\n",id); }
        catch(const std::exception& e) { ++errors; std::printf("FAIL %s: %s\n",id,e.what()); }
    };
    test("A01 RAM -1",[]{ classify(ram); });
    test("A02 VRAM -2",[]{ classify(vram); });
    test("A03 DEVICE_LOST -4",[]{ classify(lost); sessionLoss(); });
    test("A04 typed result before text",[]{
        CHECK(KindOf(B("VkResult=-1",lost))==NrError::DeviceLost);
        CHECK(KindOf(B("VkResult=-4",ram))==NrError::OutOfMemory);
        CHECK(KindOf(B("",lost))==NrError::DeviceLost);
        CHECK(KindOf(B("",vram))==NrError::OutOfMemory);
        CHECK(KindOf(B("",VK_TIMEOUT))==NrError::Timeout);
        CHECK(KindOf(B("VkResult=-4",VK_ERROR_INITIALIZATION_FAILED))==NrError::Other);
    });
    test("A05 untyped text",[]{
        for(const char* text:{"import binary: -1","allocation -2","driver -4","VkResult=x"})
            CHECK(KindOf(std::runtime_error(text))==NrError::Other);
    });
    test("A06 nrvk and one-shot hook",legacy);
    test("A07 existing error paths",controls);
    test("A08 4 attempts, 3 retries",[]{ for(auto e:{ram,vram}) retries(e,false); });
    test("A09 grid holds at -1/0/+1 ms",[]{ for(auto e:{ram,vram}) retries(e,true); });
    test("A10 install resets retry count",resetAfterInstall);
    test("A11 model, extent and format",differentKey);
    test("A12 queues, buffers, history and reservations",compatible);
    test("A13 ACO fallback",[]{ CHECK(a13::run()); });
    test("A14 VRAM admission and invalidToo",budget);
    test("A15 optimized resize, OOM recovery and return",optimizedResize);
    test("A16 routed counter and fitted ACO shell",a16::routes);
    return errors ? 1 : 0;
}
