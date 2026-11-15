"""Measure the production overlay worker with real Linux or Windows timers, in microseconds."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument('--repeats', type=int, default=64)
parser.add_argument('--fps', type=int, nargs='+', default=(15,30,60))
parser.add_argument('--multiplier', type=int, nargs='+', default=(2,4))
parser.add_argument('--regular-only', action='store_true')
parser.add_argument('--compare', type=Path, help='randomized pairs of regular Present runs against this checkout')
parser.add_argument('--pairs', type=int, default=12)
args = parser.parse_args()
if args.repeats < 1:
    parser.error('--repeats must be positive')
def render(repo):
    source = (repo / 'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
    begin = source.index('static std::atomic<DWORD> _fgGameThread')
    end = source.index('void MenuOverlayDx::SpaceFrameGeneration()', begin)
    template = Path(__file__).with_suffix('.cpp.in').read_text()
    if 'void MenuOverlayDx::FrameGenerationReturned(' in source:
        template = template.replace('MenuOverlayDx::FrameGenerationPresent(true);','MenuOverlayDx::FrameGenerationReturned({});')
        template = template.replace('MenuOverlayDx::FrameGenerationPresent(false);','MenuOverlayDx::FrameGenerationPresent();')
    return template.replace('// @PACING@', source[begin:end])

def compile_binary(repo, tmp, name):
    cpp = tmp / (name+'.cpp')
    cpp.write_text(render(repo))
    if os.name=='nt':
        binary=cpp.with_suffix('.exe')
        command=[os.environ.get('CXX','cl'),'/nologo','/std:c++20','/EHsc','/O2','/Fe:'+str(binary),str(cpp)]
    else:
        binary=cpp.with_suffix('')
        command=[os.environ.get('CXX','c++'),'-std=c++20','-Wall','-Werror','-O2','-pthread',str(cpp),'-o',str(binary)]
    subprocess.run(command,cwd=tmp,check=True)
    return binary

with tempfile.TemporaryDirectory() as tmp:
    binary=compile_binary(args.repo, Path(tmp), 'spacing')
    if args.compare:
        old=compile_binary(args.compare, Path(tmp), 'baseline')
        print('round,revision,fps,multiplier,flags,samples,measured_source_period_ms,p50_us,p95_us,max_us',flush=True)
        # Same pair of executables, randomized within each adjacent pair to counterbalance load changes.
        import random
        rng=random.Random(159)
        for round_ in range(args.pairs):
            revisions=[('base',old),('new',binary)]
            rng.shuffle(revisions)
            for name,exe in revisions:
                for fps in args.fps:
                    for multiplier in args.multiplier:
                        out=subprocess.check_output([str(exe),str(fps),str(multiplier),'0',str(args.repeats)],text=True)
                        print(f'{round_+1},{name},{out.rstrip()}',flush=True)
    else:
        print('fps,multiplier,flags,samples,measured_source_period_ms,p50_us,p95_us,max_us',flush=True)
        for fps in args.fps:
            for multiplier in args.multiplier:
                for nonblocking in ([0] if args.regular_only else [0,1]):
                    subprocess.run([str(binary),str(fps),str(multiplier),str(nonblocking),str(args.repeats)],check=True)
