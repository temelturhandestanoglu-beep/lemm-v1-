#!/usr/bin/env python3
"""Prepare real PE parser fixtures and run the production PowerShell entry policy.

Without PowerShell, record an explicit dependency skip; never emulate the
installer in Python or report a PowerShell/file-transaction pass.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from fixtures import pe_bytes


def cases():
    rows = []
    def add(name, imports, proxy='', *, bit=64, entry='auto', x86='auto', delayed=(), error=''):
        rows.append(dict(name=name, imports=imports, delayed=list(delayed), bit=bit,
                         proxy=proxy, entry=entry, x86Api=x86, error=error))
    add('x64-dx9', ['d3d9.dll'], 'd3d9.dll')
    add('x64-opengl', ['opengl32.dll'], 'opengl32.dll')
    add('x64-dx12', ['d3d12.dll'], 'dxgi.dll')
    add('x64-dynamic-legacy-default', [], 'dxgi.dll')
    add('x64-multiple-api', ['d3d9.dll', 'opengl32.dll'], error='H024.EntryRequired')
    add('x64-multiple-explicit-dx9', ['d3d9.dll', 'opengl32.dll'], 'd3d9.dll', entry='dx9')
    add('x64-multiple-explicit-opengl', ['d3d9.dll', 'opengl32.dll'], 'opengl32.dll', entry='opengl')
    add('x64-wrong-explicit-api', ['opengl32.dll'], entry='dx9', error='H024.EntryNotImported')
    add('x64-vulkan-no-bootstrap', ['vulkan-1.dll'], error='H024.X64ApiUnsupported')
    for bootstrap in ['version', 'winmm', 'winhttp']:
        add('x64-vulkan-'+bootstrap, ['vulkan-1.dll', bootstrap+'.dll'], bootstrap+'.dll')
    add('x64-vulkan-delay-bootstrap', ['vulkan-1.dll'], delayed=['version.dll'], error='H024.X64ApiUnsupported')
    add('x64-vulkan-explicit-delay-bootstrap', ['vulkan-1.dll'], entry='version', delayed=['version.dll'], error='H024.BootstrapMissing')
    add('x64-vulkan-wrong-bootstrap', ['vulkan-1.dll', 'version.dll'], entry='winmm', error='H024.BootstrapMissing')
    add('x64-vulkan-multiple-bootstrap', ['vulkan-1.dll', 'version.dll', 'winmm.dll'], error='H024.EntryRequired')
    add('x64-vulkan-selected-bootstrap', ['vulkan-1.dll', 'version.dll', 'winmm.dll'], 'winmm.dll', entry='winmm')
    add('x64-vulkan-dxgi-ambiguous', ['vulkan-1.dll', 'd3d12.dll'], error='H024.EntryRequired')
    add('x64-vulkan-dxgi-selected', ['vulkan-1.dll', 'd3d12.dll'], 'dxgi.dll', entry='dxgi')
    add('x64-gl-bootstrap-not-hooked', ['opengl32.dll', 'version.dll'], entry='version', error='H024.BootstrapMissing')
    add('x64-x86-option-rejected', ['d3d9.dll'], x86='dx9', error='H024.X86ApiOnX64')
    add('x86-dx9', ['d3d9.dll'], 'd3d9.dll', bit=32)
    add('x86-dx11', ['d3d11.dll'], 'dxgi.dll', bit=32)
    add('x86-opengl', ['opengl32.dll'], 'opengl32.dll', bit=32)
    add('x86-dx12-auto-rejected', ['d3d12.dll'], bit=32, error='H024.X86ApiRequired')
    add('x86-vulkan-auto-rejected', ['vulkan-1.dll'], bit=32, error='H024.X86ApiRequired')
    add('x86-dx12-explicit-rejected', ['d3d12.dll'], bit=32, x86='dxgi', error='H024.X86ApiUnsupported')
    add('x86-vulkan-explicit-rejected', ['vulkan-1.dll'], bit=32, x86='dxgi', error='H024.X86ApiUnsupported')
    add('x86-bootstrap-rejected', ['vulkan-1.dll', 'version.dll'], bit=32, entry='version', error='H024.EntryOnX86')
    add('x86-dx9-wrong-dxgi', ['d3d9.dll'], bit=32, x86='dxgi', error='H024.EntryNotImported')
    add('x86-dx11-wrong-opengl', ['d3d11.dll'], bit=32, x86='opengl', error='H024.EntryNotImported')
    add('x86-opengl-wrong-dx9', ['opengl32.dll'], bit=32, x86='dx9', error='H024.EntryNotImported')
    add('x86-dx12-gl-wrong-dxgi', ['d3d12.dll', 'opengl32.dll'], bit=32, x86='dxgi', error='H024.X86ApiUnsupported')
    add('x86-vulkan-dx9-wrong-dxgi', ['vulkan-1.dll', 'd3d9.dll'], bit=32, x86='dxgi', error='H024.X86ApiUnsupported')
    add('x86-dx12-dxgi-gl-wrong-dxgi', ['d3d12.dll', 'dxgi.dll', 'opengl32.dll'], bit=32, x86='dxgi', error='H024.X86ApiUnsupported')
    add('x86-dx12-gl-selected-opengl', ['d3d12.dll', 'opengl32.dll'], 'opengl32.dll', bit=32, x86='opengl')
    add('x86-vulkan-dx9-selected-dx9', ['vulkan-1.dll', 'd3d9.dll'], 'd3d9.dll', bit=32, x86='dx9')
    add('x86-dx11-dx12-selected-dxgi', ['d3d11.dll', 'd3d12.dll'], 'dxgi.dll', bit=32, x86='dxgi')
    add('x86-dx10', ['d3d10.dll'], 'dxgi.dll', bit=32)
    add('x86-dx10-1', ['d3d10_1.dll'], 'dxgi.dll', bit=32)
    add('x86-dxgi-explicit', ['dxgi.dll'], 'dxgi.dll', bit=32, x86='dxgi')
    add('x86-delay-dx11', [], 'dxgi.dll', bit=32, delayed=['d3d11.dll'])
    for api, proxy in [('dx9', 'd3d9.dll'), ('dxgi', 'dxgi.dll'), ('opengl', 'opengl32.dll')]:
        add('x86-dynamic-explicit-'+api, [], proxy, bit=32, x86=api)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--pwsh', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = cases()
    for row in rows:
        (args.output/(row['name']+'.exe')).write_bytes(pe_bytes(row['imports'],
            0x8664 if row['bit'] == 64 else 0x14c, delay_imports=row['delayed']))
    (args.output/'cases.json').write_text(json.dumps(rows, indent=2)+'\n')
    pwsh = str(args.pwsh) if args.pwsh else shutil.which('pwsh') or shutil.which('powershell')
    report = dict(cases_prepared=len(rows), windows_executed=False, gpu_executed=False,
                  production_powershell_executed=False)
    if not pwsh:
        report.update(status='skipped_missing_dependency', reason='PowerShell executable is unavailable.')
    else:
        command = [pwsh, '-NoProfile', '-NonInteractive', '-File', str(Path(__file__).with_suffix('.Tests.ps1')),
                   '-Source', str(args.source.resolve()), '-Fixtures', str(args.output.resolve())]
        result = subprocess.run(command, capture_output=True, text=True, env=dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1'))
        (args.output/'powershell.log').write_text(result.stdout+result.stderr)
        report.update(status='passed' if result.returncode == 0 else 'failed',
                      command=command, exit_code=result.returncode, production_powershell_executed=True)
    (args.output/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    return 1 if report['status'] == 'failed' else 0


if __name__ == '__main__':
    raise SystemExit(main())
