#!/usr/bin/env python3
"""Exercise the production DX12 decision with CPU-only readiness inputs."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h')
args = p.parse_args()
text = args.source.read_text()
if args.mode == 'red':
    assert 'if(guides && !snapshotRecorded && !(orderedFg && useF5))' in text
    expression = 'orderedFg && useF5'
else:
    start = text.index('const bool skipGuideCompletion=')
    expression = text[start:].split('=', 1)[1].split(';', 1)[0]
    assert 'if(guides && !snapshotRecorded && !skipGuideCompletion)' in text
driver = r'''
#include <cstdio>
bool skip(bool orderedFg, bool useF5, bool dx12OrderedGuides, bool delayedDx12Ready)
{
    (void)dx12OrderedGuides; (void)delayedDx12Ready;
    return EXPRESSION;
}
int main() {
    struct Case { const char* name; bool ordered, f5, dx12, delayed, expected; };
    const Case cases[] = {
        {"delayed", true, true, true, true, true},
        {"warmup-or-stale", true, true, true, false, false},
        {"ffx-or-native", true, false, true, false, false},
        {"option-off", false, true, false, false, false},
        {"dx11-legacy", true, true, false, false, true},
    };
    unsigned failures=0;
    for (const auto& c:cases) {
        const bool ok = skip(c.ordered,c.f5,c.dx12,c.delayed)==c.expected;
        std::printf("%s %s\n", ok ? "PASS" : "FAIL", c.name);
        if (!ok && c.name[0]!='w') return 2;
        failures += !ok;
    }
    return failures;
}
'''
with tempfile.TemporaryDirectory() as folder:
    source = Path(folder)/'probe.cpp'
    exe = source.with_suffix('')
    source.write_text(driver.replace('EXPRESSION', expression))
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror',str(source),'-o',str(exe)],check=True)
    result = subprocess.run([str(exe)]).returncode
raise SystemExit(0 if result == (1 if args.mode == 'red' else 0) else 1)
