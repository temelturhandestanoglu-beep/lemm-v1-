#!/usr/bin/env python3
"""Run production native SetReset and metric logging blocks on different flags.

The guide safety flag can differ from the reset queued to a provider. Neither
proves that the SDK consumed a reset or that a wrapper Present reached scanout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def body(source, start):
    begin = source.index('{', start) + 1
    end, depth = begin, 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[begin:end - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    path = root / 'OptiScaler/menu/menu_overlay_dx.cpp'
    native = path.read_text()
    native = body(native, native.index('void MenuOverlayDx::FinalImageFrameGen('))
    reset = body(native, native.index('}else {', native.index('std::optional<xefg::FrameKey> cutKey;')))
    metrics = native[native.index('    // Every 5 s while'):]
    unit = r'''
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <format>
#include <string>
#include <string_view>
#include <vector>
#include "dlssnr/backend/LegacyFrameHistory.h"
using ULONGLONG=std::uint64_t;using UINT=unsigned;using UINT64=std::uint64_t;
ULONGLONG now=1000;auto GetTickCount64(){return now;}
UINT64 _fgOutputPresents=0;std::atomic<double> _fgLongestGapMs=0;
std::vector<std::string> lines;
#define LOG_INFO(...) lines.push_back(std::format(__VA_ARGS__))
namespace AmdPresentExperimental {bool LastFrameModified(){return true;}}
struct Guides {bool reset=true;bool ResetForNativeFg()const{return false;}};
struct FG {
 struct History {bool reset=false;bool Prepare(unsigned,unsigned){return reset;}} history;
 bool storedReset=false;unsigned requests=0;
 auto& FinalImageHistory(){return history;}unsigned FrameCount(){return 1;}unsigned GetIndex(){return 0;}
 void SetReset(bool value){storedReset=value;requests+=value;}
};
using IFGFeature=FG;
void Feed(FG* fg,const char* providerName,DlssNr::LegacyFrame::SourceStamp cutSource){
 Guides guides;const bool neural=true;bool providerResetRequested=false;
 // @RESET@
 // @METRICS@
}
unsigned checks=0,failures=0;
void check(bool value,const char* why){++checks;if(!value){++failures;std::fprintf(stderr,"FAIL native guide metrics: %s\n",why);}}
int main(){
 FG anr,daniel;
 for(unsigned i=0;i<=50;++i){now=1000+i*100;_fgOutputPresents+=2;anr.history.reset=(i%2)==0;Feed(&anr,"ANR",{7,2});}
 check(lines.size()==1,"one complete five-second native metric window");
 if(lines.size()==1){
  const auto& line=lines[0];
  check(line.find("ANR")!=std::string::npos&&line.find("XeFG")==std::string::npos,"native metric provider must be ANR");
  check(line.find("guideResetRequests=50")!=std::string::npos,"count the guide flags independently of the provider's reset requests");
  check(line.find("providerResetRequests=25")!=std::string::npos,"count actual SetReset requests instead of equating them to guide.reset");
  check(line.find("wrapperPresents/s")!=std::string::npos&&line.find("SDK consumption/display not measured")!=std::string::npos,
        "Present wrapper calls and queued resets must not claim physical display or SDK consumption");
 }
 lines.clear();
 // Change provider inside the old five-second window. Its first call must not
 // inherit the previous provider's reset counters or measurement interval.
 for(unsigned i=1;i<=25;++i){now=6000+i*100;_fgOutputPresents+=2;anr.history.reset=true;Feed(&anr,"ANR",{7,2});}
 for(unsigned i=0;i<=50;++i){now=8600+i*100;_fgOutputPresents+=2;daniel.history.reset=false;Feed(&daniel,"Daniel MFG",{7,2});}
 check(lines.size()==1,"provider replacement starts a fresh metric interval");
 if(lines.size()==1){
  check(lines[0].find("Daniel MFG")!=std::string::npos&&lines[0].find("providerResetRequests=0")!=std::string::npos,
        "new provider metrics cannot inherit the old provider's reset requests");
 }
 std::printf("Native guide metrics: %u checks, %u failures; no SDK/GPU execution\n",checks,failures);
 return failures?1:0;
}
'''
    unit = unit.replace('// @RESET@', reset).replace('// @METRICS@', metrics)
    source = out / 'native_guide_metrics.cpp'
    source.write_text(unit)
    binary = source.with_suffix('')
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-parameter', '-Wno-unused-variable',
               '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(root / 'OptiScaler'), str(source), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    run = subprocess.run([str(binary)], capture_output=True, text=True) if build.returncode == 0 else None
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    (out / 'run.log').write_text(run.stdout + run.stderr if run else 'Compilation failed.\n')
    result = build.returncode or (run.returncode if run else 1)
    print(build.stdout + build.stderr + (run.stdout + run.stderr if run else ''), end='')
    (out / 'results.json').write_text(json.dumps(dict(passed=result == 0, command=command,
        compile_exit=build.returncode, run_exit=run.returncode if run else None, gpu_executed=False,
        production_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        extracted_sha256={name: hashlib.sha256(value.encode()).hexdigest() for name,value in [('reset',reset),('metrics',metrics)]}), indent=2) + '\n')
    return result


if __name__ == '__main__':
    raise SystemExit(main())
