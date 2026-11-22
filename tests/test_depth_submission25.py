#!/usr/bin/env python3
"""Compile actual native tracking decisions. C4 fallback exercises the original Present and Retire bodies."""
import argparse
import os
from pathlib import Path
import subprocess
from test_depth_perf24 import native_unit, between, DEPTH, MENU

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    source = (args.repo / DEPTH).read_text()
    if '++copiesThisFrame' in source:
        text = native_unit(source, (args.repo / MENU).read_text())
        stub = 'void Retire(ID3D12CommandQueue*, std::vector<IUnknown*>&) {}'
        actual = between(source, '    void Retire(', '    void Setup(')
        text = text.replace(stub, actual).replace('// @unused@', '')
        text = text.replace('namespace Dx12SceneDepth', '''
namespace GpuRetirement {
inline ID3D12Fence* releaseFence; inline UINT64 releaseValue;
struct Batch { Batch(ID3D12Fence* f, UINT64 v){ releaseFence=f; releaseValue=v; }
void Take(IUnknown*) {} void Schedule(){delete this;} };
}
namespace Dx12SceneDepth''', 1)
        text = text[:text.index('int main(int argc')] + '''
int main() {
    Scene s;
    s.pass(s.a, 8);
    s.present(); // No physical game-list submission.
    const bool phantom = counts.conversions!=0;
    bool setupOnB = false;
    s.q.complete=false;
    s.frame();
    const auto blocked=s.t.slotValue[1];
    const auto old=s.fence.done;
    std::vector<IUnknown*> candidate{&s.a};
    s.t.Retire(&s.q,candidate);
    s.t.frames+=3;
    s.t.Retire(&s.other,candidate);
    setupOnB=GpuRetirement::releaseFence==&s.fence && s.fence.done>=blocked && old<blocked;
    std::printf("unsubmitted_converted=%d old_A_busy=%d B_signal_covers_A=%d retirement_without_submit=%d\\n",
        phantom,old<blocked,setupOnB,GpuRetirement::releaseValue!=0);
    return phantom || setupOnB || GpuRetirement::releaseValue ? 1:0;
}
'''
    else:
        text = (args.repo/'tests/depth_submission25/provenance.cpp').read_text()
    cpp=args.out/'provenance.cpp'
    cpp.write_text(text)
    exe=args.out/'provenance'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++20','-O1','-Wall','-Wextra','-Werror',
        '-Wno-unused-parameter','-I'+str(args.repo/'OptiScaler'),str(cpp),'-o',str(exe)],check=True)
    return subprocess.run([str(exe.resolve())]).returncode

if __name__=='__main__':
    raise SystemExit(main())
