#!/usr/bin/env python3
"""Exercise the real rate meter with the packaged SDK's per-Present count contract.

The callback replaces only the external Windows SDK. The production meter runs
with both a last-group snapshot and a since-query counter, including lost/reset
epochs. This does not execute Streamline or measure physical display FPS.
"""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
code = r'''
#include <framegen/dlssg/PresentedRate.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <string>

void Require(bool ok,const char* why){if(!ok){std::fprintf(stderr,"FAIL %s\n",why);std::exit(1);}}
void Rate(PresentedRate& meter,double now,double expected,const char* why){
    auto got=meter.Fps(now);
    if(!got||std::abs(*got-expected)>1e-8){
        std::fprintf(stderr,"FAIL %s: expected %.3f, got %.3f\n",why,expected,got.value_or(-1));std::exit(1);
    }
}
struct Harness {
    PresentedRate meter;double now=100.;unsigned queries=0,pending=0;bool ok=true,consumptive=false;
    void Present(double ms,unsigned frames){
        now+=ms;pending=consumptive?pending+frames:frames;
        meter.Observe(now,[&]()->std::optional<std::uint32_t>{
            ++queries;if(!ok)return std::nullopt;const auto count=pending;
            if(consumptive)pending=0;return count;
        });
    }
    void Window(unsigned frames){for(int i=0;i<20;++i)Present(10,frames);}
};
int main(int argc,char** argv){
    Require(argc==2,"case required");std::string name=argv[1];Harness h;
    if(name=="snapshot"){
        h.Present(0,2);Require(!h.meter.Fps(h.now),"first group has no timed interval");h.Window(2);
        Rate(h.meter,h.now,200,"last-Present packets must be accumulated across the window");
        Require(h.queries==21,"one SDK query for every successful owned Present");
        for(int i=0;i<20;++i)h.Present(10,i%2?1:2);
        Rate(h.meter,h.now,150,"mixed generated and single groups");
        h.Window(1);Rate(h.meter,h.now,100,"actual single groups remain base rate");
        const auto calls=h.queries;for(int i=0;i<100;++i)h.meter.Sample(h.now);
        Require(h.queries==calls,"UI/cache reads must never query SDK");
    }else if(name=="consumptive"){
        h.consumptive=true;h.Present(0,700);h.Window(2);
        Rate(h.meter,h.now,200,"per-Present reads also support since-query SDK counters");
    }else if(name=="cadence"){
        h.Present(0,1);for(int i=0;i<10;++i)h.Present(20,2);
        Rate(h.meter,h.now,100,"50 source groups/s with two outputs each");
        for(int i=0;i<4;++i){h.Present(10,2);h.Present(40,1);}
        Rate(h.meter,h.now,60,"12 actual outputs over variable 200 ms interval");
    }else if(name=="invalid-count"){
        h.Present(0,1);h.Window(2);h.Present(10,0);
        Require(!h.meter.Fps(h.now),"zero output is unknown");h.Window(1);Rate(h.meter,h.now,100,"recover after zero");
        h.Present(10,UINT32_MAX);Require(!h.meter.Fps(h.now),"corrupt count cannot inflate rate");
        h.Window(1);Rate(h.meter,h.now,100,"recover after corrupt count without old backlog");
    }else if(name=="gap"){
        h.Present(0,1);h.Window(2);Require(!h.meter.Fps(h.now+501),"old output sample expires");
        h.Present(501,900);Require(!h.meter.Fps(h.now),"gap count cannot be attributed to current time window");
        h.Window(1);Rate(h.meter,h.now,100,"fresh interval after gap");
    }else if(name=="api-error"){
        h.Present(0,1);h.Window(2);h.ok=false;h.Present(10,2);
        Require(!h.meter.Fps(h.now),"SDK error clears output evidence");auto calls=h.queries;
        for(int i=0;i<10;++i)h.Present(10,2);
        Require(h.queries==calls,"failed API retry is bounded to 200 ms");
        h.ok=true;h.Present(100,800);Require(!h.meter.Fps(h.now),"first successful query drains unknown interval");
        h.Window(2);Rate(h.meter,h.now,200,"error recovery starts a new measured window");
    }else if(name=="reset-inflight"){
        h.meter.Observe(100,[&]()->std::optional<std::uint32_t>{h.meter.Reset();return 2;});
        Require(!h.meter.Fps(100),"reset during query discards old-epoch result");
        h.Present(10,2);h.Window(2);Rate(h.meter,h.now,200,"post-reset owner can recover");
    }else if(name=="overlap"){
        h.Present(0,1);h.Window(2);
        h.meter.Observe(h.now+10,[&]()->std::optional<std::uint32_t>{
            h.meter.Observe(h.now+20,[]()->std::optional<std::uint32_t>{return 2;});return 2;
        });
        Require(!h.meter.Fps(h.now+20),"overlap loses packet identity and must invalidate the window");
        h.Present(30,2);h.Window(2);Rate(h.meter,h.now,200,"recover after concurrent observation");
    }else if(name=="clock"){
        h.Present(0,1);h.Window(2);h.Present(-100,2);
        Require(!h.meter.Fps(h.now),"clock regression invalidates rate");
        h.Window(1);Rate(h.meter,h.now,100,"new monotonic interval");
        h.meter.Observe(std::numeric_limits<double>::quiet_NaN(),[]()->std::optional<std::uint32_t>{return 2;});
        Require(!h.meter.Fps(h.now),"NaN clock clears cached rate even with fast math");
    }else Require(false,"unknown case");
    std::printf("PASS %s\n",name.c_str());
}
'''
unit, binary = out/'present-packets.cpp', out/'present-packets'
unit.write_text(code)
command = ['c++','-std=c++20','-O1','-ffast-math','-pthread','-fsanitize=undefined',
           '-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(unit),'-o',str(binary)]
build = subprocess.run(command,capture_output=True,text=True)
(out/'compile.log').write_text(build.stdout+build.stderr)
records = []
if build.returncode == 0:
    for case in ['snapshot','consumptive','cadence','invalid-count','gap','api-error','reset-inflight','overlap','clock']:
        result = subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15)
        records.append({'case':case,'exit_code':result.returncode,'output':result.stdout+result.stderr})
        print(records[-1]['output'].strip())
report = {'compile_exit_code':build.returncode,'compile_command':command,'cases':records,
          'passed':build.returncode==0 and len(records)==9 and all(r['exit_code']==0 for r in records),
          'scope':'Production CPU rate meter; SDK callback boundary simulated; no Windows or physical GPU execution'}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
if build.returncode: print(build.stderr)
raise SystemExit(0 if report['passed'] else 1)
