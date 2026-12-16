// Independent WARP trial, using the same terrain, device and slot implementation.
// This executable does not use the other benchmark's argument parser.
#define main worker_unused_scene_main
#include "scene_warp.cpp"
#undef main
#include "worker.h"
#include "recurrence.h"
#include <bit>
#include <optional>

namespace {
constexpr unsigned Regions=16;
constexpr unsigned Route[]={0,5,10,3,8,2};
constexpr unsigned Requests=6;
enum Arm { Direct, Spawn, Persistent };
constexpr const char* Names[]={"direct","spawn","persistent"};
constexpr unsigned Keys[]={0,5,10,3,8,2,4,1,9,7,11,6};
constexpr unsigned Demand[][Requests]={{0,5,10,3,8,2},{4,1,9,7,11,6},{0,1,11,4,10,5}};
constexpr unsigned Streams[][Regions]={
    {},
    {0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1},
    {1,2,0,1,2,0,1,2,0,1,2,0,1,2,0,1},
    {0,1,2,0,1,2,0,1,2,2,2,2,0,1,2,0},
    {1,0,0,2,1,2,0,1,1,2,1,0,2,0,0,1}};
constexpr const char* StreamNames[]={"same","flip","three","break","irregular"};
constexpr unsigned FirstSet=[]{
    unsigned mask=0;
    for(auto k:Route) mask|=1u<<k;
    return mask;
}();

// Each region gets new bytecode. The data dependent branch preserves expected
// values on this tiny draw/dispatch, but differs off the tested pixel domain.
// Compile before all timed arms. No device or PSO object crosses an arm.
struct Catalog {
    static constexpr unsigned Sources=8;
    Blob blobs[Regions][Sources];
    Catalog() {
        for (unsigned r=0;r<Regions;++r) {
            const auto limit=std::to_string(64+r);
            for (unsigned k=0;k<Sources;++k) {
                Recipe recipe{k<4?k:k+4};
                auto& entry=blobs[r][k];
                if (recipe.compute())
                    entry=compile("RWByteAddressBuffer a:register(u0); [numthreads(1,1,1)]"
                        " void main(uint3 p:SV_DispatchThreadID) {a.Store(0,p.x<"+limit+"u?"+
                        std::to_string(30400+recipe.effect())+"u:0u);}","cs_5_0");
                else
                    entry=compile("float4 main(float4 p:SV_Position):SV_Target {"
                        "return float4("+std::to_string(40+recipe.effect())+",99,201,p.x<"+
                        limit+".0?255.0:0.0)/255.0;}","ps_5_0");
                for (unsigned j=0;j<r;++j) {
                    const auto& previous=blobs[j][k];
                    require(previous->GetBufferSize()!=entry->GetBufferSize() ||
                        std::memcmp(previous->GetBufferPointer(),entry->GetBufferPointer(),
                                    entry->GetBufferSize())!=0,"repeated regional shader");
                }
            }
        }
    }
    void bind(Lab& lab,unsigned r) const {
        for (unsigned k=0;k<Sources;++k) {
            Recipe recipe{k<4?k:k+4};
            (recipe.compute()?lab.cs:lab.ps)[recipe.effect()]=blobs[r][k];
        }
    }
};

// Snapshot the worker's own cycle counter, including startup and semaphore
// acquire/wake overhead, before thread exit. The enclosing process interval
// also includes the thread's teardown, command completion and validation.
struct Totals {
    U64 process=0, worker=0, waiting=0, active=0, submit=0, elapsed=0;
    unsigned threads=0, hits=0, races=0, direct=0, pixels=0, values=0;
    bool counterError=false;
    unsigned extra=0,starts=0;
    void print(unsigned round,Arm mode) const {
        std::printf("WORKER run=%u arm=%s n=%u threads=%u hits=%u races=%u direct=%u "
                    "pixels=%u values=%u pc=%llu wc=%llu active_cycles=%llu wait_cycles=%llu "
                    "submit_ns=%llu elapsed_ns=%llu\n",round,Names[mode],Regions,threads,hits,races,
                    direct,pixels,values,process,worker,active,waiting,submit,elapsed);
    }
};

struct Probe {
    Totals* totals;
    U64 waitStart=0;
    U64 read() noexcept {
        ULONG64 t{};
        if (!QueryThreadCycleTime(GetCurrentThread(),&t)) totals->counterError=true;
        return t;
    }
    void sleeping() noexcept { waitStart=read(); }
    void awake() noexcept { totals->waiting+=read()-waitStart; }
    void stopped() noexcept { totals->worker+=read(); }
};

struct Batch {
    Lab& lab;
    Totals& totals;
    bool start;
    EngineLab::First<State,Count> pending;
    Stats bg;
    unsigned plan=0,issued=0;
    Batch(Lab& state,Totals& record,bool first) : lab(state),totals(record),start(first) {}
    void operator()() {
        if (start) {
            require(SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_BELOW_NORMAL)!=FALSE,"priority");
            ++totals.threads;
        }
        const auto t=cycles(false);
        for (unsigned id:Keys) {
            if (!(plan&(1u<<id))) continue;
            if (!pending.prepare(id,[&](unsigned i) {
                issued|=1u<<i;
                return lab.make(Recipe{i},bg);
            })) break;
        }
        totals.active+=cycles(false)-t;
    }
};

using TestRoute=std::array<std::array<unsigned,Requests>,Regions>;
// Unseen sets generated outside the timing interval. The same sequence is
// replayed for all four strategies and read only after background admission.
TestRoute unseen(unsigned seed,unsigned family) {
    unsigned state=0xa5f16d49u+7919u*seed;
    auto draw=[&] { state=1664525u*state+1013904223u; return state>>8; };
    const unsigned period=2+seed%5;
    TestRoute out{};
    for(unsigned r=0;r<Regions;++r) {
        if(r>=period && family!=2 && (!family || draw()%5)) {
            out[r]=out[r%period];
            continue;
        }
        unsigned g[]={0,1,2,3,4,5,6,7}, c[]={8,9,10,11};
        for(unsigned i=0;i<4;++i) {
            std::swap(g[i],g[i+draw()%(8-i)]);
            out[r][i]=g[i];
        }
        for(unsigned i=0;i<2;++i) {
            std::swap(c[i],c[i+draw()%(4-i)]);
            out[r][4+i]=c[i];
        }
    }
    return out;
}

Totals trial(const Catalog& shaders,Arm mode,unsigned stream=0,bool adaptive=false,
             bool fallback=false,const TestRoute* unseenRoute=nullptr) {
    Lab lab;
    Terrain terrain(1024);
    Totals out;
    EngineLab::Recurrence recent;
    // Batch remains alive until after worker shutdown, also if the test throws.
    std::optional<Batch> batch;
    std::optional<EngineLab::Worker<Batch,Probe>> resident;
    const auto before=cycles(true);
    const auto start=Clock::now();
    for (unsigned r=0;r<Regions;++r) {
        shaders.bind(lab,r);
        check(lab.allocator->Reset());
        check(lab.list->Reset(lab.allocator.Get(),nullptr));
        auto& task=batch.emplace(lab,out,mode==Spawn || !resident);
        Stats front;
        std::array<State,Requests> live;
        std::exception_ptr failed;
        std::jthread once;
        unsigned mask=0, hits=0;
        const auto begin=Clock::now();
        if (mode!=Direct && (!stream || recent.allowed()))
            task.plan=adaptive?recent.predict(FirstSet,fallback):FirstSet;
        if(task.plan) ++out.starts;
        if (task.plan && mode==Spawn) {
            once=std::jthread([&] {
                try { task(); }
                catch (...) { failed=std::current_exception(); }
                Probe{&out}.stopped();
            });
        } else if (task.plan && mode==Persistent) {
            if (!resident) resident.emplace(Probe{&out});
            require(resident->post(task),"busy worker");
        }
        const auto mip=terrain.generate();
        task.pending.close();
        for (unsigned k=0;k<Requests;++k) {
            const auto id=unseenRoute?(*unseenRoute)[r][k]:Demand[Streams[stream][r]][k];
            auto ready=task.pending.take(id);
            if (ready) ++hits;
            else ready=lab.make(Recipe{id},front);
            mask|=1u<<id;
            live[k]=std::move(ready);
            lab.issue(Recipe{id},live[k]);
        }
        lab.submit();
        out.submit+=ns(begin,Clock::now());
        // No blocking retirement until after submission.
        if (once.joinable()) once.join();
        if (failed) std::rethrow_exception(failed);
        if (resident) resident->finish();
        require(mip==32790 && hits+front.creates==Requests && hits<=task.bg.creates &&
                task.bg.creates<=Requests,"work accounting");
        lab.verify(front,mask,true);
        require(front.pixels==4*W*H && front.values==2,"readback");
        out.pixels+=front.pixels;
        out.values+=front.values;
        out.direct+=front.creates;
        out.hits+=hits;
        const auto requested=static_cast<unsigned>(std::popcount(task.issued & mask));
        require(requested>=hits && !(task.issued&~task.plan) &&
                std::popcount(task.issued)==static_cast<int>(task.bg.creates),"plan accounting");
        out.races+=requested-hits;
        out.extra+=task.bg.creates-hits;
        if(stream && mode!=Direct) {
            if(task.plan) recent.end(task.bg.creates,hits,requested-hits);
            recent.observe(mask);
        }
        batch.reset();
    }
    resident.reset();
    out.elapsed=ns(start,Clock::now());
    out.process=cycles(true)-before;
    require(!out.counterError && out.threads==(mode==Spawn?out.starts:mode==Persistent?1u:0u) &&
            (stream || out.extra==out.races) &&
            out.hits+out.direct==Regions*Requests && out.waiting<=out.worker &&
            out.active<=out.worker,"thread accounting");
    return out;
}
} // namespace

int main() try {
    Catalog shaders;
    std::array<Arm,3> order{Direct,Spawn,Persistent};
    unsigned r=0;
    do {
        for (auto mode:order) trial(shaders,mode).print(r,mode);
        ++r;
    } while (std::next_permutation(order.begin(),order.end()));
    require(r==6,"balanced permutation count");
    std::printf("WORKER PASS adapter=WARP game=0 runs=%u regions=%u pso_per_region=%u "
                "pixels=%u values=%u\n",r,Regions,Requests,3*r*Regions*4*W*H,3*r*Regions*2);
    // Same code and input stream for all arms. One native device per arm.
    constexpr unsigned sequence[][4]={{0,1,3,2},{1,2,0,3},{2,3,1,0},{3,0,2,1}};
    constexpr Arm policy[]={Direct,Spawn,Persistent,Persistent};
    constexpr const char* labels[]={"direct","spawn","fixed","cycle"};
    for(unsigned stream=1;stream<=4;++stream) for(unsigned j=0;j<4;++j)
        for(auto a:sequence[j]) {
            auto t=trial(shaders,policy[a],stream,a==3);
            std::printf("MIXED %s run=%u arm=%s starts=%u threads=%u hits=%u extra=%u races=%u "
                        "pc=%llu wc=%llu submit_ns=%llu elapsed_ns=%llu\n",
                        StreamNames[stream],j,labels[a],t.starts,t.threads,t.hits,t.extra,t.races,
                        t.process,t.worker,t.submit,t.elapsed);
        }
    std::puts("MIXED PASS WARP trials=64 regions=1024 requests=6144 game=0");
    constexpr const char* versions[]={"direct","fixed","cycle","hybrid"};
    constexpr const char* families[]={"regular","disrupted","random"};
    // Eight seeds per family, each paired across all four strategies.
    for(unsigned group=0;group<7;++group) {
        const bool fresh=group>=4;
        const unsigned stream=fresh?1:group+1;
        const char* name=fresh?families[group-4]:StreamNames[stream];
        for(unsigned j=0;j<(fresh?8u:4u);++j) {
            const auto input=unseen(800+group*8+j,fresh?group-4:0u);
            for(auto a:sequence[j%4]) {
                const auto t=trial(shaders,a?Persistent:Direct,stream,a>=2,a==3,
                                   fresh?&input:nullptr);
                std::printf("COMPARE %s run=%u arm=%s starts=%u threads=%u hits=%u extra=%u races=%u "
                            "pc=%llu wc=%llu submit_ns=%llu elapsed_ns=%llu\n",
                            name,j,versions[a],t.starts,t.threads,t.hits,t.extra,t.races,
                            t.process,t.worker,t.submit,t.elapsed);
            }
        }
    }
    std::puts("COMPARE PASS WARP trials=160 regions=2560 requests=15360 game=0");
    return 0;
} catch (const std::exception& e) {
    std::printf("WORKER FAIL %s\n", e.what());
    return 1;
}
