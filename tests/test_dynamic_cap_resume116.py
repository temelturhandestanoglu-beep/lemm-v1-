#!/usr/bin/env python3
"""1.1.6 H6: the Dynamic MFG cap keeps its failed-step back-off when FG comes back or the cap starts again.

Runs the production XeFG_DynamicCap.h: a workload whose step down always fails grows the back-off; Resume() (now
called on FG Activate and when the cap starts) keeps the back-off and its block, Reset() (Dynamic off, new
conditions) still clears it. The production call sites are checked in XeFG_Dx12.cpp."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROGRAM = r'''#include "OptiScaler/framegen/xefg/XeFG_DynamicCap.h"
#include <cassert>
#include <cstdio>
// The behaviour test's heavy load: 3x holds 100 FPS, 2x falls to 66.7, the limiter sleep promises more.
double Grow(XeFG_DynamicCap& cap, double& now, int& count, double until){
    while(now<until){
        now+=30;
        XeFG_DynamicCap::Sample s{now,30,25,100,2,count};s.sdkQueuedFrames=count+1;
        count=cap.Update(s);
    }
    return cap.BackoffMs();
}
int main(){
    XeFG_DynamicCap cap;double now=0;int count=2;
    const double grown=Grow(cap,now,count,400000);
    assert(grown>5000.0);
    cap.Resume();
    assert(cap.BackoffMs()==grown);
    // Right after the resume the cap does not try the failed step again before the back-off ends.
    int downs=0;
    for(double end=now+4000;now<end;){now+=30;XeFG_DynamicCap::Sample s{now,30,25,100,2,count};s.sdkQueuedFrames=count+1;
        const int next=cap.Update(s);if(next<count)++downs;count=next;}
    assert(downs==0);
    cap.Reset();
    assert(cap.BackoffMs()==5000.0);
    std::printf("PASS resume keeps back-off %.0f ms\n",grown);
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    source = (ROOT / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
    assert '_dynamicCount.Restart();\n            _dynamicCap.Resume();' in source
    assert 'if (!_dynamicCapActive)\n                    _dynamicCap.Resume();' in source
    assert source.count('_dynamicCap.Reset();') == 2  # Dynamic off, new conditions
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'cap.cpp').write_text(PROGRAM)
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-I', str(ROOT), str(out / 'cap.cpp'), '-o', str(out / 'cap')],
                       check=True)
        subprocess.run([str(out / 'cap')], check=True, timeout=60)
    print('PASS test_dynamic_cap_resume116')


if __name__ == '__main__':
    sys.exit(main())
