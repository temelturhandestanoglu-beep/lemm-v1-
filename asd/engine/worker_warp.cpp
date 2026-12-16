// Independent WARP trial, using the same terrain, device and slot implementation.
// This executable does not use the other benchmark's argument parser.
#define main worker_unused_scene_main
#include "scene_warp.cpp"
#undef main
#include "worker.h"
#include <optional>

namespace {
constexpr unsigned Regions=16;
constexpr unsigned Route[]={0,5,10,3,8,2};
constexpr unsigned Requests=6;
enum Arm { Direct, Spawn, Persistent };
constexpr const char* Names[]={"direct","spawn","persistent"};

// Each region gets new bytecode. The data dependent branch preserves expected
// values on this tiny draw/dispatch, but differs off the tested pixel domain.
// Compile before all timed arms. No device or PSO object crosses an arm.
struct Catalog {
    Blob blobs[Regions][Requests];
    Catalog() {
        for (unsigned r=0;r<Regions;++r) {
            const auto limit=std::to_string(64+r);
            for (unsigned k=0;k<Requests;++k) {
                Recipe recipe{Route[k]};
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
        for (unsigned k=0;k<Requests;++k) {
            Recipe recipe{Route[k]};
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
    Batch(Lab& state,Totals& record,bool first) : lab(state),totals(record),start(first) {}
    void operator()() {
        if (start) {
            require(SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_BELOW_NORMAL)!=FALSE,"priority");
            ++totals.threads;
        }
        const auto t=cycles(false);
        for (unsigned id:Route) {
            if (!pending.prepare(id,[&](unsigned i) { return lab.make(Recipe{i},bg); })) break;
        }
        totals.active+=cycles(false)-t;
    }
};

Totals trial(const Catalog& shaders,Arm mode) {
    Lab lab;
    Terrain terrain(1024);
    Totals out;
    // Batch remains alive until after worker shutdown, also if the test throws.
    std::optional<Batch> batch;
    std::optional<EngineLab::Worker<Batch,Probe>> resident;
    const auto before=cycles(true);
    const auto start=Clock::now();
    for (unsigned r=0;r<Regions;++r) {
        shaders.bind(lab,r);
        check(lab.allocator->Reset());
        check(lab.list->Reset(lab.allocator.Get(),nullptr));
        auto& task=batch.emplace(lab,out,mode==Spawn || !r);
        Stats front;
        std::array<State,Requests> live;
        std::exception_ptr failed;
        std::jthread once;
        unsigned mask=0, hits=0;
        const auto begin=Clock::now();
        if (mode==Spawn) {
            once=std::jthread([&] {
                try { task(); }
                catch (...) { failed=std::current_exception(); }
                Probe{&out}.stopped();
            });
        } else if (mode==Persistent) {
            if (!resident) resident.emplace(Probe{&out});
            require(resident->post(task),"busy worker");
        }
        const auto mip=terrain.generate();
        task.pending.close();
        for (unsigned k=0;k<Requests;++k) {
            const auto id=Route[k];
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
        out.races+=task.bg.creates-hits; // every scheduled ID was requested exactly once
        batch.reset();
    }
    resident.reset();
    out.elapsed=ns(start,Clock::now());
    out.process=cycles(true)-before;
    require(!out.counterError && out.threads==(mode==Spawn?Regions:mode==Persistent?1u:0u) &&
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
    return 0;
} catch (const std::exception& e) {
    std::printf("WORKER FAIL %s\n", e.what());
    return 1;
}
