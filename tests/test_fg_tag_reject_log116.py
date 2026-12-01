#!/usr/bin/env python3
"""1.1.6 G2: final-image guide rejections are logged bounded and with a reason.

Runs the production header OptiScaler/framegen/xefg/XeFGRejectReport.h on the CPU and
checks the three production call sites (D3D11 bridge, D3D12 overlay, D3D9 bridge)."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITES = {
    'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp': 'Route::Dx11',
    'OptiScaler/menu/menu_overlay_dx.cpp': 'Route::Dx12',
    'OptiScaler/with_dx12/dx9_with_dx12.cpp': 'Route::Dx9',
}
OLD_LINES = ('"Final-image NR: XeFG rejected motion or depth guides"',
             '"Final-image NR: {} rejected motion or depth guides"',
             '"D3D9 XeFG rejected the motion or depth guides"')

PROGRAM = r'''#include "OptiScaler/framegen/xefg/XeFGRejectReport.h"
#include <cassert>
#include <string>
#include <vector>
using namespace Lemmylevni::FgTagReject;
struct Feature { bool IsActive(){return true;} bool IsPaused(){return false;}
                 unsigned long long FrameCount(){return 3960;} unsigned long long LastDispatchedFrame(){return 1;} };
struct XeFG { xefg::TagReject LastTagReject() const { return xefg::TagReject::InactiveOrPaused; }
              bool AdmissionSuppressed() const { return true; } };
struct Bare {};
std::uint64_t field(const std::string& line, const std::string& key){
    const auto a=line.find(key+"="); assert(a!=std::string::npos);
    return std::stoull(line.substr(a+key.size()+1));
}
int main(){
    Feature fg; XeFG x;
    // DoW4 log: 3579 rejections in about 80 s on the D3D11 bridge.
    std::vector<std::string> lines; std::uint64_t covered=0;
    for(unsigned i=0;i<3579;++i){
        const std::uint64_t now=1000000+std::uint64_t(i)*80000/3579;
        if(auto line=Note(Route::Dx11, MakeSample(&fg,&x,"XeFG",true,false), now)){
            lines.push_back(*line); covered+=field(*line,"count");
        }
    }
    assert(!lines.empty() && lines.size()<=10);
    assert(field(lines.front(),"count")==1);
    for(const auto& line:lines){
        assert(line.find("FG-TAG-REJECT route=dx11 provider=XeFG motion=1 depth=0 reason=InactiveOrPaused ")==0);
        assert(line.find(" active=1 paused=0 suppressed=1 frame=3960 lastDispatched=1")!=std::string::npos);
    }
    // Only the rejections after the last summary (at most one 10 s window) are still pending.
    assert(covered<=3579 && covered+3579*10000/80000+1>=3579);
    // Routes are limited separately: the first D3D12 rejection is still reported at once.
    assert(Note(Route::Dx12, MakeSample(&fg,&x,"XeFG",false,true), 1000000+80000));
    // Within 10 s nothing more on the same route, exactly at 10 s one summary.
    Limiter limiter; assert(limiter.Note(0)==1u); assert(!limiter.Note(9999)); assert(limiter.Note(10000)==2u);
    // Non-XeFG providers and fixtures without getters still format.
    Bare bare; Bare* none=nullptr;
    const auto sample=MakeSample(&bare,none,"DLSSG",false,false);
    assert(!sample.reason && sample.frame==0);
    const auto text=Format(Route::Dx9,sample,4);
    assert(text=="FG-TAG-REJECT route=dx9 provider=DLSSG motion=0 depth=0 reason=n/a count=4 active=0 paused=0 suppressed=0 frame=0 lastDispatched=0");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    for path, route in SITES.items():
        text = (ROOT / path).read_text()
        assert text.count('Lemmylevni::FgTagReject::Describe(Lemmylevni::FgTagReject::' + route) == 1, path
        assert '#include <framegen/xefg/XeFGRejectReport.h>' in text, path
        assert not any(old in text for old in OLD_LINES), path
        block = text[text.index('Lemmylevni::FgTagReject::Describe('):]
        block = block[:block.index('Deactivate();') + len('Deactivate();')]
        assert 'RecoverableAdmission()' in block, path
    print('PASS call sites', flush=True)
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'reject_log.cpp').write_text(PROGRAM)
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                        '-fno-sanitize-recover=all', '-I', str(ROOT), str(out / 'reject_log.cpp'), '-o',
                        str(out / 'reject_log')], check=True)
        subprocess.run([str(out / 'reject_log')], check=True, timeout=30)
    print('PASS test_fg_tag_reject_log116')


if __name__ == '__main__':
    sys.exit(main())
