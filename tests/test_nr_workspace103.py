#!/usr/bin/env python3
"""Run actual Daniel asynchronous preparation, cache and retirement at controlled DX12 boundaries."""
import argparse
import os
from pathlib import Path
import subprocess
from test_lmxxf_own_submit import function

ROOT = Path(__file__).resolve().parents[1]


def workspace_unit():
    cpp = (ROOT / 'OptiScaler/dlssnr/backend/DanielNrBackend.cpp').read_text()
    unit = (ROOT / 'tests/nr_workspace103.cpp.in').read_text()
    for marker, signature in {
        'CURRENT': 'Slot* Current()', 'CONSTCURRENT': 'const Slot* Current()',
        'LIVEJOBS': 'unsigned LiveJobs()', 'HASWORK': 'bool HasWork()',
        'HANDOVER': 'DlssNr::Backend::Handover::State HandoverState()',
        'TAKE': 'WorkspaceBank TakeWorkspaces()', 'RESTORE': 'void RestoreWorkspaces(',
        'BYTES': 'std::uint64_t WorkspaceBytes()', 'REQUIRED': 'std::uint64_t RequiredBytes(',
        'DESTROY': 'bool DestroyContext(', 'CONTEXT': 'bool EnsureContext(', 'FIT': 'bool Fit(',
        'JOB': 'struct Job {', 'WORKER': 'static DWORD WINAPI Worker(',
        'SCHEDULE': 'bool Schedule(Job args)', 'PREPARE': 'Live::Preparation DanielNrBackend::PrepareAsync(',
        'RETIRE': 'bool DanielNrBackend::RetireGeneration(',
    }.items():
        unit = unit.replace('@' + marker + '@', function(cpp, signature) + (';' if marker == 'JOB' else ''))
    return unit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    unit = workspace_unit()
    source = args.out / 'workspace.cpp'
    source.write_text(unit)
    for name, path, arguments in (
        ('workspace', source, [(), ('partial-fit',), ('partial-convert',),*((case,) for case in ('final-retire','final-ready','final-exception','final-empty'))]),
        ('cache', ROOT/'tests/nr_resource_cache103.cpp', [()]),
        ('generation', ROOT/'tests/nr_generation103.cpp', [('model',), ('receipt',)]),
    ):
        exe = args.out/name
        subprocess.run(['c++', '-std=c++20','-O1','-g','-pthread','-fsanitize=address,undefined',
                        '-fno-pie','-no-pie','-I'+str(ROOT/'OptiScaler'),'-I'+str(ROOT/'tests'),str(path),'-o',str(exe)],check=True)
        for case in arguments:
            subprocess.run([str(exe),*case],check=True,env={**os.environ,"ASAN_OPTIONS":"detect_leaks=0"})
            print('PASS', name,*case,flush=True)


if __name__=='__main__':
    main()
