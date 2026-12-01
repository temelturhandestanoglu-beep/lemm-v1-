#!/usr/bin/env python3
"""1.1.6 F1: a present without a flow does not restart NR's history.

Runs the production NrFlowContinuity (OptiScaler/dlssnr/amd/NrFlowContinuity.h) and checks its use in
PresentExperimental.h: flow / no flow alternating for 600 frames restarts NR only on the first frame (the old
FlowContinuity restarted it on every change, 599 times); a flowless gap longer than 2 s restarts it once, on the
first flow again; a shorter gap does not; a changed flow signature does. Frame generation still follows the old
FlowContinuity (guideReset), so its contract is unchanged."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PROGRAM = r'''#include "OptiScaler/dlssnr/amd/FlowContinuity.h"
#include "OptiScaler/dlssnr/amd/NrFlowContinuity.h"
#include <cassert>
#include <cstdio>
using AmdPresentExperimental::NrFlowContinuity;
using AmdPresentExperimental::FlowContinuity;
int main(){
    NrFlowContinuity nr; FlowContinuity fg; unsigned nrResets=0, fgResets=0; std::uint64_t now=1000;
    for(int i=0;i<600;++i,now+=16){ const bool valid=i%2==0; nrResets+=nr.Update(17,valid,now); fgResets+=fg.Update(17,valid,false); }
    assert(nrResets==1 && fgResets==600);
    // A 2.5 s gap without flow: one restart, on the first flow again.
    unsigned gap=0; for(int i=0;i<156;++i,now+=16) gap+=nr.Update(17,false,now);
    assert(gap==0); assert(nr.Update(17,true,now)); now+=16; assert(!nr.Update(17,true,now));
    // A 1.5 s gap: none.
    for(int i=0;i<94;++i,now+=16) assert(!nr.Update(17,false,now));
    assert(!nr.Update(17,true,now));
    // A new flow signature (size, format, engine): restart.
    assert(nr.Update(18,true,now+16) && !nr.Update(18,true,now+32));
    nr.Clear(); assert(nr.Update(18,true,now+48));
    std::puts("PASS nr flow continuity");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    present = (ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    assert 'const bool nrFlowReset=nrFlowContinuity.Update(flowSignature,flowValid,GetTickCount64());' in present
    assert 'f.reset = nrResetCarry || nrFlowReset || sceneCut || (source.identity && sourceHistory.ResetRequired(source));' in present
    assert 'lastReset = guideReset;' in present and 'lastBridgeReset = guideReset;' in present
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'flow.cpp').write_text(PROGRAM)
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-I', str(ROOT), str(out / 'flow.cpp'), '-o', str(out / 'flow')],
                       check=True)
        subprocess.run([str(out / 'flow')], check=True, timeout=60)
    print('PASS test_nr_flow_continuity116')


if __name__ == '__main__':
    sys.exit(main())
