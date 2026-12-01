#!/usr/bin/env python3
"""1.1.6 F2: a producer restart on a present NR does not record is kept for the next present it does.

Runs the two production statements of PresentExperimental.h (the NR frame's reset and the carry kept after the record
decision) over a present sequence: a scene cut on a present NR skipped (preparing, not selected) restarts NR on the
next recorded present, once; a cut on a recorded present is not carried; nothing else is invented."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESET = '        f.reset = nrResetCarry || nrFlowReset || sceneCut || (source.identity && sourceHistory.ResetRequired(source));\n'
CARRY = '        nrResetCarry = f.reset && !record;\n'

PROGRAM = r'''#include <cassert>
#include <cstdio>
#include <vector>
struct Frame { bool reset = false; };
struct Source { int identity = 1; };
struct History { bool ResetRequired(const Source&) const { return false; } };
struct Context {
    bool nrResetCarry = false; Source source; History sourceHistory;
    bool Present(bool sceneCut, bool record) {
        const bool nrFlowReset = false; Frame f;
// @RESET@
// @CARRY@
        return record && f.reset; // what NR received
    }
};
int main(){
    Context c; std::vector<bool> got;
    // cut on a skipped present, two more skipped, then recorded presents
    got.push_back(c.Present(true,false)); got.push_back(c.Present(false,false)); got.push_back(c.Present(false,false));
    got.push_back(c.Present(false,true)); got.push_back(c.Present(false,true));
    assert(got==std::vector<bool>({false,false,false,true,false}));
    // a cut NR records is applied there and not carried
    assert(c.Present(true,true) && !c.Present(false,true));
    // no cut: nothing invented
    for(int i=0;i<600;++i) assert(!c.Present(false,i%3!=0));
    std::puts("PASS reset carry");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    present = (ROOT / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    assert present.count(RESET) == 1 and present.count(CARRY) == 1
    assert present.index(RESET) < present.index('        record = neural && (mochizuki || daniel);\n') < present.index(CARRY)
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'carry.cpp').write_text(PROGRAM.replace('// @RESET@', RESET).replace('// @CARRY@', CARRY))
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', str(out / 'carry.cpp'), '-o', str(out / 'carry')], check=True)
        subprocess.run([str(out / 'carry')], check=True, timeout=60)
    print('PASS test_nr_reset_carry116')


if __name__ == '__main__':
    sys.exit(main())
