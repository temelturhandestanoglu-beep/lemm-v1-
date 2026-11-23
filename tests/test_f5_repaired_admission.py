#!/usr/bin/env python3
"""Run the real F5 Gate header against complete-repair admission boundaries.

Samples model completed producer statistics, not rendered pixels. The unchanged
production shader's separate FP16/Vulkan evidence establishes its repair contract.
This fixture proves classification/recovery only; no SDK, Windows or FPS claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


CASES = (
    'repaired_sequence', 'repaired_joins_clean', 'clean_joins_repaired',
    'repaired_keeps_ready', 'quality_below_limits', 'quality_unreliable_limit',
    'quality_rejected_limit', 'weak_but_trusted', 'diagnostics_retained',
    'partial_repair', 'failed_repair', 'other_invalid_evidence',
    'invalid_statistics', 'scene_cut', 'recovery_after_cut', 'current_flow_invalid',
    'identity_guards', 'gap_and_fence_change', 'completion_guards',
    'duplicate_and_old', 'age_guards', 'reset_guard',
)

SOURCE = r'''
#include "dlssnr/amd/LegacyGuideSafety.h"
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

namespace S=AmdPresentExperimental::LegacyGuideSafety;
static unsigned checks=0;
void Need(bool value,const char* message){++checks;if(!value)throw std::runtime_error(message);}
S::FrameStamp Frame(std::uint64_t serial){return {{71,3},9,serial,10,10};}
S::Sample Sample(std::uint64_t serial,bool repaired=true){
    S::Sample out;out.frame=Frame(serial);out.flowValid=true;out.counters.pixels=100;
    if(repaired){out.counters.invalid=out.counters.invalidTargetMotion=2;out.recovery.repairedOnly=2;}
    return out;
}
bool Publish(S::Gate& gate,const S::Sample& s,std::uintptr_t fence=17){
    return gate.Publish(s,{fence,s.frame.serial},{fence,s.frame.serial});
}
S::Decision Push(S::Gate& gate,const S::Sample& s,std::uintptr_t fence=17){
    Need(Publish(gate,s,fence),"valid completed sample rejected before classification");
    const auto d=gate.Evaluate(s.frame);
    std::cout<<"serial="<<s.frame.serial<<" reason="<<static_cast<int>(d.reason)
        <<" eligible="<<d.eligible<<" clean="<<d.cleanSamples<<" reset="<<d.resetHistory
        <<" continuityReset="<<d.continuityReset<<" invalid="<<d.counters.invalid
        <<" repaired="<<d.recovery.repairedOnly<<" failed="<<d.recovery.failedRepair<<'\n';
    return d;
}
void Prime(S::Gate& gate,bool repaired=true){for(std::uint64_t i=1;i<=3;++i)Push(gate,Sample(i,repaired));}
void Evidence(const S::Decision& d){
    Need(d.counters.pixels==100&&d.counters.invalid==2&&d.counters.invalidTargetMotion==2,
         "original target-invalid diagnostics were erased");
    Need(d.recovery.repairedOnly==2&&d.recovery.failedRepair==0,
         "repair accounting was changed by classification");
}
int main(int argc,char** argv){
 try{
    Need(argc==2,"one case name required");const std::string name=argv[1];S::Gate gate;
    if(name=="repaired_sequence"){
        const auto first=Push(gate,Sample(1)),second=Push(gate,Sample(2)),third=Push(gate,Sample(3));
        Need(!first.eligible&&first.cleanSamples==1&&first.reason==S::Reason::Recovering,
             "complete repair must enter, but cannot skip, two-sample recovery");
        Need(second.eligible&&second.reason==S::Reason::Ready&&second.resetHistory,
             "two complete repaired samples never admitted");
        Need(third.eligible&&!third.resetHistory&&!third.continuityReset,
             "steady repaired output did not retain clean continuity");
        Evidence(first);Evidence(second);Evidence(third);
    }else if(name=="repaired_joins_clean"||name=="clean_joins_repaired"){
        Push(gate,Sample(1,name=="clean_joins_repaired"));
        const auto d=Push(gate,Sample(2,name=="repaired_joins_clean"));
        Need(d.eligible&&d.cleanSamples==2&&d.resetHistory,
             "clean and fully repaired samples did not share the same quality recovery");
    }else if(name=="repaired_keeps_ready"){
        Prime(gate,false);const auto d=Push(gate,Sample(4));
        Need(d.eligible&&!d.resetHistory&&!d.continuityReset,
             "fully repaired output interrupted already-ready history");Evidence(d);
    }else if(name=="quality_below_limits"||name=="quality_unreliable_limit"||
             name=="quality_rejected_limit"||name=="weak_but_trusted"){
        S::Decision d;
        for(std::uint64_t i=1;i<=3;++i){auto s=Sample(i);
            if(name=="quality_below_limits"){
                s.counters.unreliable=s.counters.weakEvidence=14;s.counters.rejected=97;
            }else if(name=="quality_unreliable_limit"){
                s.counters.unreliable=s.counters.weakEvidence=s.counters.rejected=15;
            }else if(name=="quality_rejected_limit")s.counters.rejected=98;
            else s.counters.lowStructure=s.counters.weakEvidence=100;
            d=Push(gate,s);
        }
        const bool rejected=name=="quality_unreliable_limit"||name=="quality_rejected_limit";
        Need(d.eligible==!rejected,"repair bypassed or never reached unchanged quality thresholds");
        Need(d.reason==(rejected?S::Reason::LowConfidence:S::Reason::Ready),
             "complete repair did not reach normal quality classification");
        if(name=="quality_rejected_limit")Need(d.continuityReset,"near-total rejection lost hard continuity reset");
        Evidence(d);
    }else if(name=="diagnostics_retained"){
        Prime(gate);const auto d=gate.Evaluate(Frame(3));Evidence(d);
        Need(d.sampleSerial==3&&d.currentFrame&&d.ageFrames==0,"original sample identity was lost");
    }else if(name=="partial_repair"||name=="failed_repair"){
        S::Decision d;
        for(std::uint64_t i=1;i<=3;++i){auto s=Sample(i);s.recovery.repairedOnly=1;
            s.recovery.failedRepair=name=="failed_repair"?1:0;d=Push(gate,s);}
        Need(!d.eligible&&d.reason==S::Reason::InvalidMotion&&d.continuityReset,
             "partial reconstruction or sanitized failed repair was admitted");
    }else if(name=="other_invalid_evidence"){
        for(int kind=0;kind<3;++kind){S::Gate local;S::Decision d;
            for(std::uint64_t i=1;i<=3;++i){auto s=Sample(i);
                if(kind==0)s.counters.invalidRawMotion=1;
                else if(kind==1)s.counters.invalidConfidence=1;
                else s.counters.invalidMask=1;
                d=Push(local,s);}
            Need(!d.eligible&&d.reason==S::Reason::InvalidMotion&&d.continuityReset,
                 "a non-target defect borrowed complete target-repair admission");
        }
    }else if(name=="invalid_statistics"){
        for(int kind=0;kind<5;++kind){auto s=Sample(1);S::Gate local;
            if(kind==0)s.counters.pixels=99;
            else if(kind==1)s.recovery.repairedOnly=3;
            else if(kind==2)s.counters.invalidTargetMotion=3;
            else if(kind==3)s.recovery.failedRepair=1;
            else{s.counters.unreliable=15;s.counters.weakEvidence=14;s.counters.rejected=15;}
            const auto d=Push(local,s);
            Need(!d.eligible&&d.reason==S::Reason::InvalidStatistics,
                 "inconsistent counters were accepted as a repair proof");
        }
    }else if(name=="scene_cut"||name=="recovery_after_cut"){
        Prime(gate);auto cut=Sample(4);cut.sceneCut=true;const auto d=Push(gate,cut);
        Need(!d.eligible&&d.reason==S::Reason::SceneCut&&d.continuityReset,"repair overruled current scene cut");
        if(name=="recovery_after_cut"){
            const auto first=Push(gate,Sample(5)),second=Push(gate,Sample(6));
            Need(!first.eligible&&second.eligible&&second.resetHistory,
                 "post-cut repaired output did not use the original two-sample recovery");
        }
    }else if(name=="current_flow_invalid"){
        Prime(gate);const auto d=gate.Evaluate(Frame(3),false);
        Need(!d.eligible&&d.reason==S::Reason::WarmingUp,"completed repair overruled failed current flow");
    }else if(name=="identity_guards"){
        Prime(gate);
        for(int kind=0;kind<8;++kind){auto f=Frame(3);
            if(kind==0)f.source.identity++;else if(kind==1)f.source.generation++;
            else if(kind==2)f.epoch++;else if(kind==3)f.width++;
            else if(kind==4)f.source.identity=0;else if(kind==5)f.source.generation=0;
            else if(kind==6)f.epoch=0;else f.height=0;
            Need(!gate.Evaluate(f).eligible,"repaired evidence crossed source/epoch/dimension ownership");
        }
        auto next=Sample(4);next.frame.epoch++;
        Need(!Push(gate,next).eligible,"new epoch inherited clean repair history");
    }else if(name=="gap_and_fence_change"){
        for(bool fenceChange:{false,true}){S::Gate local;Prime(local);
            const auto d=Push(local,Sample(fenceChange?4:7),fenceChange?18:17);
            Need(!d.eligible&&d.continuityReset,"gap or new fence retained prior repair admission");}
    }else if(name=="completion_guards"){
        for(int kind=0;kind<6;++kind){S::Gate local;Prime(local);const auto s=Sample(4);
            S::Submission submitted{17,4};S::Completion completed{17,4};
            if(kind==0)completed.value=3;else if(kind==1)completed.fence=18;
            else if(kind==2)submitted.fence=completed.fence=0;
            else if(kind==3)submitted.value=3;else if(kind==4)submitted.value=0;
            else completed.value=std::numeric_limits<std::uint64_t>::max();
            Need(!local.Publish(s,submitted,completed),"repair accepted missing/foreign/incomplete GPU proof");
            const auto d=local.Evaluate(s.frame);
            Need(!d.eligible&&d.reason==S::Reason::UnprovenCompletion,"bad completion retained prior permission");
        }
    }else if(name=="duplicate_and_old"){
        Push(gate,Sample(1));Need(!Publish(gate,Sample(1)),"duplicate counted as a second clean sample");
        Need(!gate.Evaluate(Frame(1)).eligible,"duplicate advanced repair recovery");
        Push(gate,Sample(2));Need(!Publish(gate,Sample(1)),"old sample replaced newer repair evidence");
        Need(gate.Evaluate(Frame(2)).sampleSerial==2,"old sample changed latest serial");
    }else if(name=="age_guards"){
        Prime(gate);
        const auto future=gate.Evaluate(Frame(2)),stale=gate.Evaluate(Frame(5));
        Need(!future.eligible&&future.reason==S::Reason::FutureSample,"future repair evidence admitted");
        Need(!stale.eligible&&stale.reason==S::Reason::Stale,"repair evidence older than one frame admitted");
    }else if(name=="reset_guard"){
        Prime(gate);gate.Reset();Need(!gate.Evaluate(Frame(4)).eligible,"Reset retained repair permission");
    }else throw std::runtime_error("unknown case");
    std::cout<<"PASS "<<name<<" checks="<<checks<<" real_header=true gpu=false\n";return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    header = root / 'OptiScaler/dlssnr/amd/LegacyGuideSafety.h'
    original = header.read_bytes()
    unit, binary = out / 'repaired-admission.cpp', out / 'repaired-admission'
    unit.write_text(SOURCE)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I' + str(root / 'OptiScaler'), str(unit), '-o', str(binary)]
    build = subprocess.run(command, text=True, capture_output=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    records = []
    if build.returncode == 0:
        for case in CASES:
            run = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10)
            output = run.stdout + run.stderr
            (out / (case + '.log')).write_text(output)
            records.append({'case': case, 'exit_code': run.returncode, 'output': output})
            print(case, 'exit=' + str(run.returncode), output.splitlines()[-1])
    else:
        print(build.stderr)
    unchanged = header.read_bytes() == original
    report = {
        'passed': build.returncode == 0 and len(records) == len(CASES) and unchanged
                  and all(r['exit_code'] == 0 for r in records),
        'compile_exit_code': build.returncode, 'compile_command': command,
        'source_sha256': hashlib.sha256(original).hexdigest(), 'source_unchanged': unchanged,
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'cases': records, 'gpu_executed': False, 'windows_executed': False,
        'sdk_executed': False, 'scope': __doc__.strip(),
    }
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
