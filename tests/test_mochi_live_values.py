#!/usr/bin/env python3
"""Independent actual-header regression for conservative live-edit values.

No candidate implementation is embedded. LiveCompatibilityEdit, compatibility
Parse, and the native integer parser are included from --repo. This driver is
expected RED before the strict value-validation fix. CPU only; no OS/GPU calls.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


CPP = r'''
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiLiveSettings.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsStore.h"
#include "third_party/mochizuki/windows/src/core/nr_number.hpp"
#include <iostream>
#include <string>
#include <tuple>
#include <vector>

namespace S=mochi::settings110;
const std::string baseline =
    "; preserve unrelated bytes\n[Lemmylevni]\nSettingsSchema=110\nAdapter=compatibility\nCompatibilityFast=\n"
    "[Network]\nModel=CC_SILVER_AARDWOLD\nFast Passes=1\nFast Method=extrapolation\n"
    "Fast Strength=2\nFast Saved Strength=2\nFast Detail Strength=0.25\nFast Match Passes=1\n"
    "Fast Edit Strength=2\nHalo Guard=0\nGlow Guard=0\nReset Warm-up=0\n"
    "Interleaved Passes=3\nInterleaved Preset=1\n[RenoDX]\nNRPassesMode=fast\nNRFastMethod=1\n"
    "NRFastExtrapolationPasses=2\nNRFastEditStrength=2\nNRFastInterleavedPasses=3\nNRFastInterleavedPreset=1\n"
    "[Future]\nKeep=unchanged\n";
unsigned cases=0,failures=0;
void Check(const std::string& name,bool expected,bool actual) {
    ++cases;failures+=expected!=actual;
    std::cout << "{\"case\":\"" << name << "\",\"expected_live\":" << expected
              << ",\"actual_live\":" << actual << ",\"pass\":" << (expected==actual) << "}\n";
}
void Valid(const std::string& name,const char* section,const char* key,const char* value) {
    const auto next=S::Put(baseline,section,key,value);
    Check(name,true,S::LiveCompatibilityEdit(baseline,next));
}
void Invalid(const std::string& name,const char* section,const char* key,const char* value) {
    const auto bad=S::Put(baseline,section,key,value);
    Check(name+"-edited",false,S::LiveCompatibilityEdit(baseline,bad));
    Check(name+"-previous",false,S::LiveCompatibilityEdit(bad,baseline));
}
int main() {
    Check("identical-valid",true,S::LiveCompatibilityEdit(baseline,baseline));
    for(const auto* key:{"Fast Passes","Fast Match Passes"}) {
        for(const auto* value:{"0","1","false","true","off","on","no","yes","TRUE"})
            Valid(std::string("bool-valid-")+key+"-"+value,"Network",key,value);
        for(const auto* value:{"", "maybe", "2", "0.5", "nan"})
            Invalid(std::string("bool-invalid-")+key+"-"+value,"Network",key,value);
    }
    for(const auto* value:{"0","extrapolation","3","edit strength","editstrength","4","neural detail","NEURAL DETAIL"})
        Valid(std::string("method-valid-")+value,"Network","Fast Method",value);
    for(const auto* value:{"", "not-a-method", "1", "2", "5", "3junk", "nan"})
        Invalid(std::string("method-invalid-")+value,"Network","Fast Method",value);

    struct Numeric {const char* section;const char* key;const char* low;const char* high;const char* fraction;};
    const Numeric numeric[] = {
        {"Network","Fast Strength","1","8","2.5"},
        {"Network","Fast Saved Strength","1","8","2.5"},
        {"Network","Fast Detail Strength","0","1","0.25"},
        {"Network","Fast Edit Strength","0","4","1.5"},
        {"Network","Halo Guard","0","1","0.4"},
        {"Network","Glow Guard","0","1","0.3"},
        {"RenoDX","NRFastExtrapolationPasses","1","8","2.5"},
        {"RenoDX","NRFastEditStrength","0","4","1.5"},
    };
    for(const auto& row:numeric) {
        Valid(std::string("numeric-valid-low-")+row.key,row.section,row.key,row.low);
        Valid(std::string("numeric-valid-high-")+row.key,row.section,row.key,row.high);
        Valid(std::string("numeric-valid-fraction-")+row.key,row.section,row.key,row.fraction);
        for(const auto* value:{"", "bad", "nan", "inf", "-inf", "1e999", "1junk", "-1", "999"})
            Invalid(std::string("numeric-invalid-")+row.key+"-"+value,row.section,row.key,value);
    }
    Valid("numeric-valid-comma","Network","Fast Strength","2,5");
    Valid("numeric-valid-plus","Network","Fast Strength","+2.5");
    Valid("numeric-valid-exponent","Network","Fast Strength","2e0");

    struct Count {const char* section;const char* key;const char* low;const char* high;};
    const Count counts[] = {
        {"Network","Reset Warm-up","0","8"},
        {"Network","Interleaved Passes","0","8"},
        {"Network","Interleaved Preset","1","2"},
        {"RenoDX","NRFastInterleavedPasses","2","8"},
        {"RenoDX","NRFastInterleavedPreset","1","2"},
    };
    for(const auto& row:counts) {
        Valid(std::string("count-valid-low-")+row.key,row.section,row.key,row.low);
        Valid(std::string("count-valid-high-")+row.key,row.section,row.key,row.high);
        for(const auto* value:{"", "bad", "nan", "2.5", "2junk", "-1", "999"})
            Invalid(std::string("count-invalid-")+row.key+"-"+value,row.section,row.key,value);
    }
    // Existing runtime explicitly treats 1 as Off; do not require a parser change.
    Valid("count-valid-legacy-off-one","Network","Interleaved Passes","1");
    for(const auto* value:{"", "neural detail", "NEURAL DETAIL"})
        Valid(std::string("compatibility-marker-valid-")+value,"Lemmylevni","CompatibilityFast",value);
    for(const auto* value:{"unknown", "4", "edit strength"})
        Invalid(std::string("compatibility-marker-invalid-")+value,"Lemmylevni","CompatibilityFast",value);
    for(const auto* value:{"legacy", "fast", "FAST"})
        Valid(std::string("reno-mode-valid-")+value,"RenoDX","NRPassesMode",value);
    for(const auto* value:{"", "0", "1", "unknown"})
        Invalid(std::string("reno-mode-invalid-")+value,"RenoDX","NRPassesMode",value);
    for(const auto* value:{"0", "1", "4"})
        Valid(std::string("reno-method-valid-")+value,"RenoDX","NRFastMethod",value);
    // 02/+2 and 03/+3 are valid native integer encodings for Feedback/Hybrid.
    // Route currently recognizes only the exact strings 2/3. No live exception
    // may admit an alternate spelling, invalid enum, or out-of-range fallback.
    for(const auto* value:{"2", "3", "02", "03", "+2", "+3", "0002", "0003",
                          "2.0", "3.0", "2junk", "3junk", "", "nan", "-1", "5", "999"})
        Invalid(std::string("reno-method-denied-")+value,"RenoDX","NRFastMethod",value);
    for(const auto* value:{"02", "+2", "0002", "03", "+3", "0003"}) {
        bool ok=false;const auto native=nr::parse_integer<unsigned>(value,999,&ok);
        Check(std::string("native-parser-witness-")+value,true,ok && (native==2 || native==3));
    }

    // Validation must cover both documents and every duplicate, not only Read's
    // last value; the current compatibility parser consumes duplicates in order.
    const auto badDuplicate=baseline+"[Network]\nInterleaved Passes=bad\nInterleaved Passes=3\n";
    const auto goodDuplicate=baseline+"[Network]\nInterleaved Passes=3\nInterleaved Passes=3\n";
    Check("invalid-overridden-duplicate-previous",false,S::LiveCompatibilityEdit(badDuplicate,goodDuplicate));
    Check("invalid-overridden-duplicate-edited",false,S::LiveCompatibilityEdit(goodDuplicate,badDuplicate));
    const auto bad=S::Put(baseline,"Network","Interleaved Passes","bad");
    Check("invalid-unchanged-key-in-previous-document",false,
          S::LiveCompatibilityEdit(bad,S::Put(bad,"Network","Fast Strength","3")));
    Check("runtime-interleaved-garbage-disables",true,
          lemmy::Parse(lemmy::document::Lines(baseline)).interleaved==3 &&
          lemmy::Parse(lemmy::document::Lines(bad)).interleaved==0);
    const auto native=S::Put(baseline,"Lemmylevni","Adapter","native");
    Check("native-retains-drain",false,S::LiveCompatibilityEdit(native,S::Put(native,"Network","Fast Strength","3")));
    Check("structural-model-retains-drain",false,S::LiveCompatibilityEdit(baseline,S::Put(baseline,"Network","Model","CC_SMALL_FP8")));
    std::cerr << "cases=" << cases << " failures=" << failures << "\n";
    return failures?1:0;
}
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    repo,out=args.repo.resolve(),args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    sources=[
        'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiLiveSettings.h',
        'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h',
        'OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h',
        'third_party/mochizuki/windows/src/core/nr_number.hpp',
    ]
    before={p:hashlib.sha256((repo/p).read_bytes()).hexdigest() for p in sources}
    cpp=out/'live-value-review.cpp'
    cpp.write_text(CPP)
    results=[]
    for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),
                       ('fast',['-O2','-ffast-math'])]:
        binary=out/mode
        command=['c++','-std=c++20','-Wall','-Wextra','-Werror',*flags,'-I'+str(repo),str(cpp),'-o',str(binary)]
        build=subprocess.run(command,capture_output=True,text=True)
        (out/(mode+'-compile.log')).write_text(build.stdout+build.stderr)
        record={'mode':mode,'compile_command':command,'compile_exit':build.returncode}
        if build.returncode==0:
            run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=20)
            (out/(mode+'-run.jsonl')).write_text(run.stdout)
            (out/(mode+'-run.stderr.log')).write_text(run.stderr)
            record.update(exit_code=run.returncode,cases=[json.loads(x) for x in run.stdout.splitlines() if x.startswith('{')])
            print(mode,run.stderr.strip(),'exit='+str(run.returncode))
            failing=[c for c in record['cases'] if not c['pass']]
            for case in failing[:8]:print(json.dumps(case))
        else:print(build.stdout+build.stderr)
        results.append(record)
    after={p:hashlib.sha256((repo/p).read_bytes()).hexdigest() for p in sources}
    report={'source_sha256':before,'source_unchanged':before==after,'results':results,
            'gpu_executed':False,'windows_executed':False,
            'scope':'Actual production classifier and compatibility parser headers; independent expected-value matrix. RED means invalid live edit admitted or documented valid edit unnecessarily drained.'}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(before!=after or any(r['compile_exit'] or r.get('exit_code',1) for r in results))


if __name__=='__main__':raise SystemExit(main())
