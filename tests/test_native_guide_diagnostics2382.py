#!/usr/bin/env python3
"""Run the production native guide diagnostic block on controlled CPU evidence.

No SDK/GPU calls. Catch unbounded transition logging, wrong provider labels,
and stale/foreign safety samples presented as the current input's evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = args.repo.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    path = root / 'OptiScaler/menu/menu_overlay_dx.cpp'
    native = path.read_text()
    start = native.index('    // Native guide diagnostics') if '    // Native guide diagnostics' in native else native.index('    static bool wasReady = true;')
    stop = native.index('    Microsoft::WRL::ComPtr<ID3D12Device> device;', start)
    block = native[start:stop]
    label = re.search(r'    const char\* providerName = [\s\S]+?;', native)
    unit = r'''
#include <cstdio>
#include <cstdint>
#include <format>
#include <string>
#include <string_view>
#include <vector>
#include "dlssnr/amd/LegacyGuideSafety.h"
#include "telemetry/GuideStage.h"
#if __has_include("telemetry/NativeGuideDiagnostics.h")
#include "telemetry/NativeGuideDiagnostics.h"
#endif
using ULONGLONG=std::uint64_t;
enum class FGNvngxReplacement {Custom,Daniel,None};
struct State { FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Custom;std::string activeFgNvngxCustom="Apex Neural Rendering FG";};
namespace AmdPresentExperimental {
using GuideSafetySnapshot=LegacyGuideSafety::Snapshot;
GuideSafetySnapshot sample;
GuideSafetySnapshot GuideSafetyStatus(){return sample;}
std::string Status(){return "F5 motion, synthetic depth";}
}
namespace LG=AmdPresentExperimental::LegacyGuideSafety;
namespace magic_enum {std::string_view enum_name(LG::Reason r){
 static constexpr std::string_view names[]={"Unknown","InvalidSource","UnprovenCompletion","WarmingUp","InvalidStatistics","InvalidMotion","SceneCut","LowConfidence","SourceChanged","FutureSample","Stale","Recovering","Ready"};
 return names[static_cast<unsigned>(r)];}}
struct Guides {
 LG::FrameStamp submittedFrame{};DlssNr::LegacyFrame::SourceStamp attemptedSource{};
 struct {std::uintptr_t owner=0;}provenance;
 Lemmylevni::Telemetry::GuideStage stage=Lemmylevni::Telemetry::GuideStage::Ready;
 bool preparedMotion=true,preparedDepth=true,reset=false,lowConfidence=false,bridgeReset=false;
};
ULONGLONG now=0;auto GetTickCount64(){return now;}
std::vector<std::string> lines;
#define LOG_WARN(...) lines.push_back(std::format(__VA_ARGS__))
#define LOG_INFO(...) lines.push_back(std::format(__VA_ARGS__))
void Feed(std::uintptr_t provider,State state,bool dlssg,bool ready,Guides guides,bool fgEnabled=true){
 auto* fg=reinterpret_cast<void*>(provider);
 // @LABEL@
 // @DIAGNOSTICS@
}
unsigned checks=0,failures=0;
void check(bool value,const char* why){++checks;if(!value){++failures;std::fprintf(stderr,"FAIL native guide diagnostics: %s\n",why);}}
Guides Frame(unsigned serial=1){
 Guides g;g.submittedFrame={{7,2},3,serial,100,100};g.attemptedSource={7,2};g.provenance.owner=11;return g;
}
void Sample(const Guides& g,LG::Reason reason){
 auto& s=AmdPresentExperimental::sample;s={};s.frame=g.submittedFrame;s.context=g.provenance.owner;s.usingF5=true;s.observedTick=now;
 s.safety.reason=reason;s.safety.sampleSerial=g.submittedFrame.serial;s.safety.currentFrame=true;s.safety.counters.pixels=10000;
 s.safety.counters.weakEvidence=s.safety.counters.rejected=s.safety.counters.unreliable=2000;
}
int main(){
 State anr;Guides g;
 for(unsigned i=0;i<5000;++i){now=1000+i;g=Frame(i+1);const bool ready=(i%2)==0;g.lowConfidence=!ready;g.reset=!ready;
  Sample(g,ready?LG::Reason::Ready:LG::Reason::LowConfidence);Feed(21,anr,true,ready,g);}
 check(lines.size()>=2&&lines.size()<=3,"repeated ready/rejected transitions must emit at most once per two seconds per source");
 bool window=false;
 for(const auto& line:lines){check(line.starts_with("ANR "),"ANR evidence must not be labelled XeFG");window|=line.find("lowConfidence=1000")!=std::string::npos;}
 check(window,"the bounded report must retain exact quality-rejection counts across its window");
 lines.clear();now=7000;g=Frame(6000);Sample(g,LG::Reason::InvalidMotion);++AmdPresentExperimental::sample.frame.source.identity;
 Feed(22,anr,true,false,g);
 check(lines.size()==1&&lines[0].find("matched=false")!=std::string::npos&&lines[0].find("reason=Unknown")!=std::string::npos,
       "foreign sample cannot be reported as current invalid motion");
 check(lines.size()==1&&lines[0].find("invalidMotion=0")!=std::string::npos,"unmatched evidence must not increment a diagnosed rejection reason");
 lines.clear();now=8000;Sample(g,LG::Reason::LowConfidence);++AmdPresentExperimental::sample.frame.serial;Feed(23,anr,true,false,g);
 check(lines.size()==1&&lines[0].find("matched=false")!=std::string::npos,"future sample is unknown evidence");
 lines.clear();now=9000;Sample(g,LG::Reason::LowConfidence);++AmdPresentExperimental::sample.context;Feed(24,anr,true,false,g);
 check(lines.size()==1&&lines[0].find("matched=false")!=std::string::npos,"another NR context cannot lend its confidence result");
 for(unsigned mismatch=0;mismatch<4;++mismatch){lines.clear();now+=3000;Sample(g,LG::Reason::InvalidMotion);
  auto& sample=AmdPresentExperimental::sample;
  if(mismatch==0)++sample.frame.epoch;
  if(mismatch==1)++sample.frame.width;
  if(mismatch==2)sample.observedTick=now+1;
  if(mismatch==3)sample.observedTick=0;
  Feed(30+mismatch,anr,true,false,g);
  check(lines.size()==1&&lines[0].find("matched=false")!=std::string::npos&&lines[0].find("invalidMotion=0")!=std::string::npos,
        "different epochs, extents and unobserved/future snapshots remain unknown evidence");}
 lines.clear();now+=3000;
 for(unsigned i=0;i<100;++i){++now;g=Frame(7000+i);++g.submittedFrame.source.identity;
  g.provenance.owner=100+i;Sample(g,LG::Reason::LowConfidence);Feed(40,anr,true,false,g);}
 check(lines.size()==1,"changing or missing guide context cannot bypass the same provider's report budget");
 lines.clear();now+=3000;g=Frame(8000);Sample(g,LG::Reason::Stale);
 AmdPresentExperimental::sample.safety.currentFrame=false;
 AmdPresentExperimental::sample.safety.sampleSerial=7998;
 AmdPresentExperimental::sample.safety.ageFrames=2;
 Feed(41,anr,true,false,g);
 check(lines.size()==1&&lines[0].find("matched=true")!=std::string::npos&&lines[0].find("reason=Stale")!=std::string::npos&&
       lines[0].find("sampleCurrent=false")!=std::string::npos&&lines[0].find("sampleSerial=7998 ageFrames=2")!=std::string::npos,
       "a matching current observation must still identify evidence from an earlier completed sample");
 for(bool daniel:{false,true}){lines.clear();now+=3000;Sample(g,LG::Reason::LowConfidence);State state;
  if(daniel)state.activeFgNvngx=FGNvngxReplacement::Daniel;
  Feed(daniel?26:25,state,daniel,false,g);
  check(lines.size()==1&&lines[0].starts_with(daniel?"Daniel MFG ":"XeFG "),"provider label follows the actual selected FG provider");}
 lines.clear();now+=3000;Sample(g,LG::Reason::LowConfidence);Feed(27,anr,true,false,g,false);
 check(lines.empty(),"disabled frame generation must not report guide rejection as an active failure");
 std::printf("Native guide diagnostics: %u checks, %u failures; CPU observations only\n",checks,failures);
 return failures?1:0;
}
'''
    unit = unit.replace('// @LABEL@', label[0] if label else '')
    unit = unit.replace('// @DIAGNOSTICS@', block)
    source = out / 'native_guide_diagnostics.cpp'
    source.write_text(unit)
    binary = source.with_suffix('')
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-variable', '-Wno-unused-parameter',
               '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(root / 'OptiScaler'), str(source), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    run = subprocess.run([str(binary)], capture_output=True, text=True) if build.returncode == 0 else None
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    (out / 'run.log').write_text(run.stdout + run.stderr if run else 'Compilation failed.\n')
    result = build.returncode or (run.returncode if run else 1)
    output = build.stdout + build.stderr + (run.stdout + run.stderr if run else '')
    print(output[-6000:], end='')
    names = ['OptiScaler/menu/menu_overlay_dx.cpp', 'OptiScaler/telemetry/NativeGuideDiagnostics.h']
    (out / 'results.json').write_text(json.dumps(dict(passed=result == 0, command=command,
        compile_exit=build.returncode, run_exit=run.returncode if run else None, gpu_executed=False,
        production_sha256={name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names if (root / name).exists()},
        extracted_sha256=hashlib.sha256(block.encode()).hexdigest()), indent=2) + '\n')
    return result


if __name__ == '__main__':
    raise SystemExit(main())
