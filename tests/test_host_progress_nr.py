#!/usr/bin/env python3
"""Run actual NR submit/catch bodies and observe progress at external boundaries.

Breaks caught: recording a phase after its blocking operation; changing SDK
call counts/order; failing to restore the caller phase; silently dropping a
caught NR exception; repeatedly logging a missing-context failure; allowing a
throwing logger to change the render result.
The progress observer is a boundary double, not the journal under test. No GPU
or Windows host runs here; the separate journal suite owns mapping semantics.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from test_lmxxf_own_submit import FIXTURE, function

ROOT = Path(__file__).resolve().parents[1]
OBSERVER = r'''
#include <cstdint>
#include <utility>
#include <stdexcept>
#include "OptiScaler/diagnostics/CoreGuideDetails.h"
#include "OptiScaler/diagnostics/FaultEvidenceOperations.h"
namespace Lemmylevni::Diagnostics::HostProgress {
enum class Phase : std::uint32_t {None, NrSubmitLock, NrEnqueue, NrInfo,
    NrFinishConsumer, NrConsumerExecute, NrRetire, NrException};
inline Phase current=Phase::None, failure=Phase::None;
inline CoreGuideDetail detail=CoreGuideDetail::None;
inline unsigned failures=0;
inline std::uint32_t failureCode=0;
struct Scope {
    Phase previous;
    CoreGuideDetail previousDetail;
    explicit Scope(Phase p,CoreGuideDetail d=CoreGuideDetail::None) noexcept :
        previous(current),previousDetail(detail) {current=p;detail=d;}
    explicit Scope(CoreGuideDetail d) noexcept : Scope(current,d) {}
    ~Scope() {current=previous;detail=previousDetail;}
};
template<class Tag,class F> decltype(auto) Call(Tag p,F&& f)
    noexcept(noexcept(std::forward<F>(f)())) {
    Scope scope(p);return std::forward<F>(f)();
}
template<class F> decltype(auto) Call(Phase phase,CoreGuideDetail d,F&& f)
    noexcept(noexcept(std::forward<F>(f)())) {
    Scope scope(phase,d);return std::forward<F>(f)();
}
inline void MarkFailure(Phase p,std::uint32_t code) noexcept {
    failure=p;failureCode=code;++failures;
}
}
namespace Progress=Lemmylevni::Diagnostics::HostProgress;
void RequirePhase(Progress::Phase expected) {
    if(Progress::current!=expected)
        throw std::runtime_error("progress phase absent before external operation");
}
'''


def submit_unit(backend, header):
    production = function(backend, 'LmxxfBackend::SubmitOwnLists(')
    types = '\n'.join(re.search(pattern, header).group() for pattern in [
        r'using BeforeOwnConsumer = [^;]+;', r'struct OwnSubmission \{[^}]+\};',
        r'using FinishOwnConsumer = [^;]+;'])
    declaration = re.search(r'(?:bool|void) SubmitOwnLists\([^;]+;', header).group()
    unit = FIXTURE.replace('#include "host_progress_boundary_stub.h"', '')
    unit = unit.replace('#include <mutex>', r'''
#include <mutex>
struct ObservedMutex {
    std::mutex actual;
    void lock(){RequirePhase(Progress::Phase::NrSubmitLock);actual.lock();}
    void unlock(){RequirePhase(Progress::Phase::None);actual.unlock();}
};
''')
    unit = unit.replace('std::mutex jobMutex;', 'ObservedMutex jobMutex;')
    unit = unit.replace('++enqueues;events.emplace_back("enqueue");',
                        'RequirePhase(Progress::Phase::NrEnqueue);++enqueues;events.emplace_back("enqueue");')
    unit = unit.replace('++retires;events.emplace_back("retire");',
                        'RequirePhase(Progress::Phase::NrRetire);++retires;events.emplace_back("retire");')
    unit = unit.replace('static int GetInfo(void*,MochizukiNrInfo* p){',
                        'unsigned infoReads=0;static int GetInfo(void*,MochizukiNrInfo* p){'
                        'RequirePhase(Progress::Phase::NrInfo);++infoReads;')
    unit = unit.replace('events.emplace_back(lists[0]->name);',
                        'if(std::string(lists[0]->name)=="consumer"){RequirePhase(Progress::Phase::NrConsumerExecute);}'
                        'events.emplace_back(lists[0]->name);')
    at = '    try{\n        if(name=="game-guide-success"'
    case = r'''
    try{
        if(name=="progress-success"||name=="progress-throw"){
            unsigned finishes=0;bool threw=false;
            try {
                const bool accepted=backend.SubmitOwnLists(q,p,c,nullptr,nullptr,
                    [&](const MochizukiNrInfo* proof){
                        RequirePhase(Progress::Phase::NrFinishConsumer);++finishes;
                        check(Progress::detail==Progress::CoreGuideDetail::ConsumerFinalize,"consumer detail lost");
                        check(proof&&proof->fast_real_passes==1,"proof changed before consumer");
                        if(name=="progress-throw")throw std::runtime_error("injected finish");
                        return true;
                    });
                check(accepted,"successful enqueue rejected");
            } catch(const std::runtime_error& e) {
                if(std::string(e.what())!="injected finish")throw;
                threw=true;
            }
            check(threw==(name=="progress-throw"),"consumer exception behavior changed");
            check(Progress::current==Progress::Phase::None,"caller phase not restored");
            check(enqueues==1&&retires==1&&infoReads==1&&finishes==1&&!cancels,
                  "diagnostics added, omitted or repeated an SDK call");
            check(events==(threw?std::vector<std::string>{"producer","enqueue","retire"}:
                                std::vector<std::string>{"producer","enqueue","consumer","retire"}),
                  "diagnostics changed queue/retire order");
            check(!backend.pendingJobInfo.job&&!backend.pendingList.load(),"pending job not retired");
            std::cout<<"PASS "<<name<<'\n';return 0;
        }
        if(name=="game-guide-success"'''
    if at not in unit:
        raise ValueError('Own-submit fixture main boundary changed')
    unit = unit.replace(at, case, 1)
    unit = unit.replace('// @@TYPES@@', types).replace('// @@DECLARATION@@', declaration)
    unit = unit.replace('// @@PRODUCTION@@', production)
    unit = unit.replace('// @@GAME@@', function(backend, 'LmxxfBackend::SubmitGameLists('))
    return OBSERVER + unit, production


def catch_unit(present):
    catches = []
    for signature in ('inline bool Render(', 'inline bool RenderResource('):
        start = present.index(signature)
        # These signatures contain aggregate default arguments before the body.
        opening = present.index('\n{', start) + 1
        body = function(present[opening:], '{')
        catches.append(function(body, 'catch (const std::exception& e)'))
    unit = OBSERVER + r'''
#include <atomic>
#include <iostream>
#include <string>
using UINT64=std::uint64_t;
constexpr int E_FAIL=-2147467259;
enum class GuideStage {NotRequested, FrameSetup};
struct Source {std::uint64_t identity=7,generation=9;};
struct Context {bool stopped=false;std::uint64_t serial=41;struct {std::uint64_t sequence=31;} frameToken;};
struct Guides {GuideStage stage=GuideStage::FrameSetup;};
Context storage;Context* context=&storage;
Guides guideStorage;Guides* guides=&guideStorage;
Source source;struct {Source source;} attempt;
GuideStage stage=GuideStage::FrameSetup;
std::string status;unsigned logs=0;bool throwLogger=false,payloadValid=true;
void LogError(const char*,std::uint64_t s,std::uint64_t g,std::uint64_t f,
              unsigned st,std::uint64_t serial,const char* error) {
    ++logs;
    payloadValid=payloadValid&&s==7&&g==9&&f==(context?31u:0u)&&
       st==unsigned(GuideStage::FrameSetup)&&serial==(context?41u:0u)&&
       std::string(error)=="injected NR failure";
    if(throwLogger)throw std::runtime_error("injected logger failure");
}
#define LOG_ERROR(...) LogError(__VA_ARGS__)
bool SwapFailure() {try{throw std::runtime_error("injected NR failure");}
// @SWAP_CATCH@
return false;}
bool ResourceFailure() {try{throw std::runtime_error("injected NR failure");}
// @RESOURCE_CATCH@
return false;}
void require(bool b,const char* why){if(!b)throw std::runtime_error(why);}
int main(){try{
    for(auto fail:{SwapFailure,ResourceFailure}){
        context=&storage;storage={};logs=0;throwLogger=false;payloadValid=true;Progress::failures=0;
        require(!fail()&&storage.stopped&&status=="injected NR failure","render failure semantics changed");
        require(logs==1&&payloadValid,"new stopped transition dropped its exception or identity");
        require(Progress::failure==Progress::Phase::NrException&&Progress::failureCode==std::uint32_t(E_FAIL),
                "exception did not mark sticky failure");
        require(!fail()&&logs==1,"already stopped owner repeatedly logged the same transition");
        storage.stopped=false;throwLogger=true;
        require(!fail()&&storage.stopped,"throwing logger escaped render catch");
        context=nullptr;logs=0;throwLogger=false;payloadValid=true;status.clear();
        const auto previousFailures=Progress::failures;
        require(!fail()&&status=="injected NR failure","missing-context failure semantics changed");
        require(logs==1&&payloadValid,"first missing-context failure dropped its exception or identity");
        require(!fail()&&logs==1,"repeated missing-context exceptions flooded the log");
        require(Progress::failures==previousFailures+2&&Progress::failure==Progress::Phase::NrException&&
                Progress::failureCode==std::uint32_t(E_FAIL),"suppressed log dropped its generic exception marker");
        context=&storage;storage={};logs=0;
        require(!fail()&&storage.stopped&&logs==1&&payloadValid,
                "missing-context guard suppressed a new owner stopped transition");
        context=nullptr;logs=0;
        require(!fail()&&logs==0,"missing-context process guard was reset by an owner transition");
    }
    std::cout<<"PASS render exception transitions, independent bounded missing-context logs, sticky marker and throwing logger\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
'''
    return unit.replace('// @SWAP_CATCH@', catches[0]).replace('// @RESOURCE_CATCH@', catches[1]), '\n'.join(catches)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    backend = (ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    header = (ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.h').read_text()
    present = (ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    rows = []
    for name, pair, cases in (
        ('submit', submit_unit(backend, header), ('progress-success', 'progress-throw')),
        ('catch', catch_unit(present), ('',))):
        unit, production = pair
        cpp = a.out/(name+'.cpp'); cpp.write_text(unit); binary = a.out/name
        command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                   '-pthread', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                   '-I'+str(ROOT), str(cpp), '-o', str(binary)]
        built = subprocess.run(command, capture_output=True, text=True)
        (a.out/(name+'-compile.log')).write_text(built.stdout+built.stderr)
        row = dict(unit=name, compile_exit=built.returncode,
                   production_sha256=hashlib.sha256(production.encode()).hexdigest(), cases=[])
        if built.returncode:
            print(built.stderr)
        else:
            for case in cases:
                run = subprocess.run([str(binary), *([case] if case else [])], capture_output=True, text=True)
                (a.out/(name+'-'+(case or 'all')+'.log')).write_text(run.stdout+run.stderr)
                row['cases'].append(dict(case=case or 'all', exit_code=run.returncode))
                print(name, case, run.returncode, (run.stdout+run.stderr).strip())
        rows.append(row)
    passed = all(r['compile_exit']==0 and r['cases'] and all(c['exit_code']==0 for c in r['cases']) for r in rows)
    (a.out/'results.json').write_text(json.dumps(dict(passed=passed, results=rows,
        windows_executed=False, gpu_executed=False, actual_journal_executed=False), indent=2)+'\n')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
