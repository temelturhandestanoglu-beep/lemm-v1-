// Standalone D3D12 WARP application. The controller reads this process and
// the aggregate system counters. No timing or affinity settings are changed.
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#define main unused_cpu_scene_main
#include "scene_warp.cpp"
#undef main
#include "cpu.h"
#include "worker.h"
#include <optional>

namespace {
using namespace EngineLab::Cpu;
Tick millis() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(
        Clock::now().time_since_epoch()).count();
}
Tick ticks(FILETIME x) { return (Tick{x.dwHighDateTime}<<32)|x.dwLowDateTime; }

Reading readSystem(Tick now) {
    // GetSystemTimes measures the calling group on larger machines. Never
    // compare a partial system count with a whole-process counter.
    FILETIME idle{},kernel{},user{},created{},exitTime{},appKernel{},appUser{};
    DWORD_PTR processMask{},systemMask{};
    const auto p=GetCurrentProcess();
    const auto cores=GetActiveProcessorCount(ALL_PROCESSOR_GROUPS);
    if(GetActiveProcessorGroupCount()!=1 || !GetProcessAffinityMask(p,&processMask,&systemMask) ||
       !processMask || processMask!=systemMask || !GetSystemTimes(&idle,&kernel,&user) ||
       !GetProcessTimes(p,&created,&exitTime,&appKernel,&appUser))
        return Reading{now};
    return Reading{now,ticks(idle),ticks(kernel),ticks(user),
                   ticks(appKernel)+ticks(appUser),static_cast<unsigned>(cores)};
}

constexpr unsigned Route[]={0,5,10,3,8,2,7};
constexpr unsigned Owned=1u<<0;
constexpr unsigned Approved=[] {
    unsigned result=0;
    for(auto k:Route) result|=1u<<k;
    return result;
}();
constexpr unsigned Eligible=remaining(Approved,Owned,0);
static_assert(eligible(Approved,Owned,0)==6);

struct Job {
    Lab& lab;
    EngineLab::First<State,Count> slots;
    Clock::time_point origin;
    unsigned limit,issued=0;
    Tick window,cost;
    U64 work=0,cpu=0;
    Stats bg;
    Job(Lab& l,Clock::time_point t,unsigned n,const Window& w)
        :lab(l),origin(t),limit(n),window(w.budget()),cost(w.worst()) {}
    void operator()() {
        const auto startCycles=cycles(false);
        for(unsigned id:Route) {
            if(!(Eligible&(1u<<id))) continue;
            const auto elapsed=ns(origin,Clock::now());
            if(bg.creates>=limit || elapsed>=window || cost>window-elapsed) break;
            if(!slots.prepare(id,[&](unsigned i){
                const auto t=Clock::now();
                auto result=lab.make(Recipe{i},bg);
                work+=ns(t,Clock::now());
                issued|=1u<<i;
                return result;
            })) break;
        }
        cpu=cycles(false)-startCycles;
    }
};

// Set priority on the worker only, on its first actual job.
struct Service {
    Job* job=nullptr;
    bool first=true;
    void operator()() {
        if(first) {
            require(SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_BELOW_NORMAL)!=FALSE,"priority");
            first=false;
        }
        (*job)();
    }
};

enum Arm { Direct, Fixed, Script, Live };
constexpr unsigned Visits=144;
constexpr const char* Names[]={"direct","fixed","script","live"};
constexpr unsigned Pressure[]={20,20,50,70,85,95,40,40,74,40,40,65};
static_assert(Visits%std::size(Pressure)==0);

void trial(Arm mode) {
    Lab lab;
    Terrain terrain(1024);
    // Positive evidence in this process: state 0 was already built here.
    Stats startup;
    auto existing=lab.make(Recipe{0},startup);
    require(existing && startup.creates==1,"owned state");
    Governor gate;
    Window history;
    Reading sample{0,0,0,0,0,4};
    if(mode==Script) gate.update(sample);
    std::optional<Job> job;
    Service service;
    std::optional<EngineLab::Worker<Service>> worker;
    unsigned attempts=0,valid=0,high=0,planned=0,created=0,hits=0,late=0,fronts=0;
    unsigned quotaCounts[7]{};
    unsigned pixels=0,values=0,ownedUses=0;
    U64 submit=0,wc=0,readCost=0;
    const auto before=cycles(true);
    const auto start=Clock::now();
    for(unsigned i=0;i<Visits;++i) {
        check(lab.allocator->Reset());
        check(lab.list->Reset(lab.allocator.Get(),nullptr));
        Stats front;
        std::array<State,std::size(Route)> live{};
        const auto begin=Clock::now();
        auto now=millis();
        if(mode==Script) {
            const unsigned busy=Pressure[i%std::size(Pressure)];
            sample.ms+=100;
            sample.idle+=(100-busy)*40000ull;
            sample.kernel=sample.idle;
            sample.user+=busy*40000ull;
            sample.process+=10*40000ull;
            gate.update(sample);
            now=sample.ms;
            require(gate.busy()==busy,"script load");
        }
        if(mode==Live && gate.due(now)) {
            const auto read=Clock::now();
            sample=readSystem(now);
            gate.update(sample);
            readCost+=ns(read,Clock::now());
            ++attempts;
            valid+=gate.busy()<=100;
        }
        const unsigned quota=mode==Direct?0:mode==Fixed?6:gate.quota(now);
        ++quotaCounts[quota];
        const auto count=history.plan(quota,Approved,Owned,0,true,ns(begin,Clock::now()));
        if(mode==Script || mode==Live) {
            if(gate.busy()>=85 || gate.process()>=75) {
                require(!count,"work during pressure or unknown load");
                high+=gate.busy()<=100;
            }
        }
        planned+=count;
        auto& task=job.emplace(lab,begin,count,history);
        if(count) {
            if(!worker) worker.emplace();
            service.job=&task;
            require(worker->post(service),"outstanding service");
        }
        const auto loadStart=Clock::now();
        const auto mip=terrain.generate();
        task.slots.close();
        const auto load=ns(loadStart,Clock::now());
        U64 demand=0;
        unsigned ready=0;
        for(unsigned k=0;k<std::size(Route);++k) {
            const auto id=Route[k];
            if(!id) {
                live[k]=existing;
                ++ownedUses;
            } else {
                live[k]=task.slots.take(id);
                if(live[k]) ++ready;
                else {
                    const auto t=Clock::now();
                    live[k]=lab.make(Recipe{id},front);
                    demand+=ns(t,Clock::now());
                }
            }
            lab.issue(Recipe{id},live[k]);
        }
        lab.submit();
        submit+=ns(begin,Clock::now());
        // Only the harness waits, after submission, before object retirement.
        if(count) worker->finish();
        require(mip==32790 && task.bg.creates<=count && ready<=task.bg.creates &&
                ready+front.creates==6 && !(task.issued&~Eligible) &&
                static_cast<unsigned>(std::popcount(task.issued))==task.bg.creates,"work accounting");
        wc+=task.cpu;
        created+=task.bg.creates;
        hits+=ready;
        late+=task.bg.creates-ready;
        fronts+=front.creates;
        history.observe(load,(task.work+demand)/(task.bg.creates+front.creates));
        lab.verify(front,Approved,true);
        require(front.pixels==5*W*H && front.values==2,"readback");
        pixels+=front.pixels;
        values+=front.values;
        job.reset();
    }
    worker.reset();
    const auto elapsed=ns(start,Clock::now());
    const auto pc=cycles(true)-before;
    require(ownedUses==Visits && hits+fronts==Visits*6 && created==hits+late &&
            created<=planned && planned<=6*Visits,"totals");
    if(mode==Live) require(attempts>0,"sampler not called");
    if(mode==Script) require(high==Visits/6 && quotaCounts[0] && quotaCounts[1] &&
                             quotaCounts[3] && quotaCounts[6],"load transitions");
    std::printf("CPU_LOAD mode=%s n=%u samples=%u valid=%u high=%u quota0=%u quota1=%u quota3=%u quota6=%u "
                "last_system=%u last_process=%u sample_ns=%llu\n",
                Names[mode],Visits,attempts,valid,high,quotaCounts[0],quotaCounts[1],quotaCounts[3],quotaCounts[6],
                gate.busy(),gate.process(),readCost);
    std::printf("CPU mode=%s planned=%u created=%u hits=%u late=%u front=%u owned=%u pixels=%u values=%u "
                "worker_job_cycles=%llu process_cycles=%llu submit_ns=%llu elapsed_ns=%llu\n",
                Names[mode],planned,created,hits,late,fronts,ownedUses,pixels,values,wc,pc,submit,elapsed);
}
} // namespace

int main() try {
    for(auto mode:{Direct,Fixed,Script,Live}) trial(mode);
    std::printf("CPU PASS WARP visits=%u requests=%u game=0 hardware=0\n",Visits*4,Visits*4*7);
    return 0;
} catch(const std::exception& e) {
    std::printf("CPU FAIL %s\n",e.what());
    return 1;
}
