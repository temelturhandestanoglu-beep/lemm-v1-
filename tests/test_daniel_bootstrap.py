#!/usr/bin/env python3
"""Exercise the complete production bootstrap with fake Win32/loader/hash boundaries."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

CASES=['unselected','discovery','wrong-identity','wrong-model-hash','config-fails','hooks-fail','foreign-loaded',
       'routing-fails','load-fails','path-mismatch','pin-fails','missing-exports','wrong-abi','wrong-version','host-refused','success','reentrant','preload-retry','concurrent-ensure','thread-fails']
HF6_CASES=['new-nr-stale-config','new-nr-stale-accept','new-nr-stale-bootstrap','new-nr-rejected-boot',
           'new-nr-metadata','new-nr-file-changed','new-nr-bad-sha','new-nr-bad-sidecar','new-nr-state-contention']
CASES += ['unknown-size', *HF6_CASES]
CASES += ['new-'+case for case in ['unselected','discovery','wrong-identity','wrong-model-hash','config-fails',
          'hooks-fail','foreign-loaded','routing-fails','load-fails','path-mismatch','pin-fails','missing-exports',
          'wrong-abi','wrong-version','host-refused','success','reentrant','preload-retry','concurrent-ensure','thread-fails']]

CASES += ['new-nr-launch-xefg', 'new-nr-launch-daniel', 'new-nr-verify', 'new-nr-only', 'new-shared-both', 'new-shared-no-nr', 'new-shared-no-fg',
          'new-shared-no-carrier', 'new-late-nr', 'shared-old-host']
CASES += ['new-nr-carrier-routing', 'new-nr-carrier-load-throws', 'new-nr-carrier-wrong-image']
CASES += ['new-nr-settings-' + case for case in
          ['live', 'nr-only', 'unstarted', 'fg-only', 'write-retry', 'readback-retry', 'reparse-retry', 'normalize']]
CASES += ['new-nr-terminal-' + case for case in
          ['foreign-loaded', 'load-fails', 'missing-exports', 'host-refused']]
CASES += ['new-hint-' + case for case in
          ['valid', 'relative', 'missing-host', 'explicit', 'wrong-identity']]
CASES += ['new-select-managed-cold', 'new-select-managed-empty', 'new-select-managed-explicit',
          'new-nr-select-managed', 'new-nr-select-managed-changed', 'new-nr-select-managed-complete']
CASES += ['new-shared-fg-repaired-after-launch', 'new-nr-fg-path-edit-bypasses-cache']
CASES += ['new-ngx-explicit-indexed-models', 'new-ngx-registry-indexed-models']
CASES += ['new-ngx-repaired-indexed-models', 'new-ngx-aliased-indexed-models', 'new-ngx-managed-alias']
CASES += ['new-shared-ngx-live-index-retarget-fg', 'new-shared-ngx-live-index-retarget-nr']
CASES += ['new-daniel-path-edit-during-snapshot']
CASES += ['new-diagnostic-nr-only', 'new-diagnostic-shared-both', 'new-diagnostic-host-refused', 'new-diagnostic-load-error']


def cpp_block(source, marker):
    start = source.index(marker)
    opening = source.index('{', start)
    depth = 1
    end = opening + 1
    while depth:
        char = source[end]
        depth += (char == '{') - (char == '}')
        end += 1
    return source[start:end]


def carrier_route(repo):
    names = (repo / 'OptiScaler/DllNames.h').read_text()
    source = (repo / 'OptiScaler/hooks/LibraryLoad_Hooks.cpp').read_text()
    check = cpp_block(source, 'HMODULE LibraryLoadHooks::LoadLibraryCheckW(')
    macro = names[names.index('#define DEFINE_NAME_VECTORS'):].split('\n\n', 1)[0]
    aliases = next(line for line in names.splitlines() if line.startswith('DEFINE_NAME_VECTORS(ffxDx12,'))
    ffx = cpp_block(check, 'if (CheckDllNameW(&libName, &ffxDx12NamesW))')
    branches = [(check.index(ffx), ffx)]
    # With an older checkout the alias branch runs alone: the actual bootstrap then fails its path check.
    guard = re.search(r'if\s*\(DanielRuntime::IsNrCarrierLoad\(libName\)\)\s*(?:\{\s*)?return nullptr;\s*(?:\})?', check)
    if guard:
        branches.append((guard.start(), guard.group()))
    return '\n'.join([macro, aliases, cpp_block(names, 'inline static bool CompareFileNameW('),
                      cpp_block(names, 'inline static bool CheckDllNameW('),
                      'static HMODULE FixtureLoadLibraryCheckW(std::wstring libName) {',
                      *(branch for _, branch in sorted(branches)), 'return nullptr; }'])

def runtime_boundary(repo,fixtures=None):
    config=(repo/'OptiScaler/Config.cpp').read_text()
    methods='\n'.join(cpp_block(config, marker) for marker in [
        'Config::AssetConfig Config::ReadNrAssetConfig(', 'Config::AssetConfig Config::NrAssetConfigLocked(',
        'bool Config::TryCaptureNrAssetConfig(', 'Config::DanielPaths Config::DanielMfgPaths(', 'void Config::SetDanielMfgPath('] if marker in config)
    return ((fixtures or repo)/'tests/daniel_runtime_win32_fake.h').read_text().replace(
        '// @CARRIER_ROUTE@',carrier_route(repo)).replace('// @CONFIG_METHODS@',methods)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--case', action='append', choices=CASES)
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    runtime=args.repo/'OptiScaler/framegen/nvngx/DanielRuntime.cpp'
    if not runtime.exists(): print('FAIL: production Windows runtime bootstrap is absent');return 1
    body=re.sub(r'^\s*#include.*$','',runtime.read_text(),flags=re.M)
    body=body.replace('    return Asset::Finish(input.publication,Asset::Phase::Checked,mochi,result.valid,result.reason);',
        '    if(pauseBeforeAccept){acceptEntered.set_value();continueAccept.get_future().wait();}\n'
        '    return Asset::Finish(input.publication,Asset::Phase::Checked,mochi,result.valid,result.reason);')
    body=body.replace('        Asset::Finish(state.bootstrapTicket,Asset::Phase::Checked,',
        '        if(fixtureCase=="nr-rejected-boot"){acceptEntered.set_value();continueAccept.get_future().wait();}\n'
        '        Asset::Finish(state.bootstrapTicket,Asset::Phase::Checked,')
    source=out/'daniel_bootstrap.cpp'
    boundary=runtime_boundary(args.repo)
    util=(args.repo/'OptiScaler/Util.cpp').read_text()
    discovery='\n'.join(cpp_block(util, marker) for marker in [
        'bool Util::IsSubpath(', 'std::optional<std::filesystem::path> Util::FindFilePath('])
    menu=(args.repo/'OptiScaler/menu/menu_common.cpp').read_text().splitlines()
    edit=next(menu[i+1] for i,line in enumerate(menu) if 'ImGui::InputText("DataPath##DanielMFG"' in line)
    source.write_text((args.repo/'tests/daniel_runtime_bootstrap.cpp.in').read_text().replace('// @BOUNDARY@',boundary).replace('// @PRODUCTION@',body).replace('// @DISCOVERY@',discovery).replace('// @EDIT_DATA_PATH@',edit))
    command=['c++','-std=c++20','-g','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread','-I'+str(args.repo/'OptiScaler'),str(source),'-o',str(out/'daniel_bootstrap')]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    records=[]
    if compiled.returncode: print(compiled.stderr)
    else:
        for case in (args.case or CASES):
            run=subprocess.run([str(out/'daniel_bootstrap'),case,str(out/('fixture-'+case))],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            records.append(dict(case=case,exit_code=run.returncode,stdout=run.stdout,stderr=run.stderr))
            (out/(case+'.log')).write_text(run.stdout+run.stderr); print(case,run.returncode,run.stdout.strip(),run.stderr.strip(),flush=True)
    (out/'results.json').write_text(json.dumps(dict(compile_command=command,compile_exit_code=compiled.returncode,cases=records,windows_executed=False,gpu_executed=False,real_host_executed=False,boundaries='Complete real DanielRuntime.cpp with fake Win32/loader/hash/host exports; real filesystem/private files and production path/ABI contract.'),indent=2)+'\n')
    return int(bool(compiled.returncode) or any(r['exit_code'] for r in records))
if __name__=='__main__': raise SystemExit(main())
