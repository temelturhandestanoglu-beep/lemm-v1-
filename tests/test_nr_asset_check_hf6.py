#!/usr/bin/env python3
"""Real UI, host verification and native worker ABI regressions."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from test_daniel_bootstrap import HF6_CASES

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    runs = []
    for name, script, args in [
        ('draw', 'test_nr_engine_menu236.py', []),
        ('compatibility-interaction', 'test_nr_menu_interaction_hf6.py', []),
        ('draw-with-probe', 'test_nr_engine_menu236.py', ['--real-probe']),
        ('probe', 'test_daniel_bootstrap.py', [arg for case in [*HF6_CASES,"new-nr-terminal-host-refused"] for arg in ('--case',case)]),
        ('model', 'test_nr_model_worker_hf6.py', ['--source', str(ROOT)]),
    ]:
        with tempfile.TemporaryDirectory(prefix='hf6-assets-') as build:
            evidence = Path(build) / name
            argv = [sys.executable, '-B', str(ROOT/'tests'/script), '--out', str(evidence), *args]
            r = subprocess.run(argv, capture_output=True, text=True, timeout=420)
            log = r.stdout + r.stderr
            (out/(name+'.log')).write_text(log)
            if (evidence/'results.json').exists():
                shutil.copyfile(evidence/'results.json', out/(name+'-results.json'))
                logs=out/name
                logs.mkdir(exist_ok=True)
                for item in [*evidence.glob('*.log'),evidence/'command.txt']:
                    if item.is_file():shutil.copyfile(item,logs/item.name)
            runs.append(dict(name=name, command=argv, passed=r.returncode==0, exit=r.returncode,
                             output=name+'.log', output_sha256=hashlib.sha256(log.encode()).hexdigest()))
            print(name, r.returncode, log[-450:], flush=True)
    from nr_asset_config_fixture import settings_unit
    with tempfile.TemporaryDirectory(prefix='hf6-settings-') as build:
        unit=Path(build)/'settings.cpp'
        unit.write_text(settings_unit())
        exe=Path(build)/'settings'
        for name,argv in [('settings-build',['c++','-std=c++23','-O1','-pthread','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I'+str(ROOT/'OptiScaler'),'-I'+str(ROOT/'OptiScaler/dlssnr'),
                str(unit),'-o',str(exe)]),('settings',[str(exe)])]:
            r=subprocess.run(argv,capture_output=True,text=True,timeout=60)
            log=r.stdout+r.stderr;(out/(name+'.log')).write_text(log)
            runs.append(dict(name=name,command=argv,passed=r.returncode==0,exit=r.returncode,
                             output=name+'.log',output_sha256=hashlib.sha256(log.encode()).hexdigest(),
                             translation_unit_sha256=hashlib.sha256(unit.read_bytes()).hexdigest()))
            print(name,r.returncode,log[-450:],flush=True)
            if r.returncode:break
    files = [ROOT/name for name in (
        'tests/test_nr_asset_check_hf6.py','tests/nr_asset_check_hf6.cpp.in','tests/nr_asset_controller_fixture.py',
        'tests/nr_real_asset_fixture.py','tests/nr_menu_real_platform.cpp.in','tests/nr_control_fixture.py',
        'OptiScaler/dlssnr/backend/MochizukiControlOverrides.inc','OptiScaler/dlssnr/backend/NrEngineAssets.h','OptiScaler/dlssnr/backend/NrCheckedAsset.h',
        'tests/nr_asset_config_fixture.py','tests/nr_asset_settings_hf6.cpp.in','tests/nr_model_worker_hf6.cpp.in',
        'tests/test_nr_model_worker_hf6.py','tests/nr_prepare2381.cpp.in','tests/test_nr_engine_menu236.py',
        'tests/test_daniel_bootstrap.py','OptiScaler/Config.cpp','OptiScaler/Config.h','OptiScaler/dllmain.cpp',
        'OptiScaler/dlssnr/backend/NrAssetCheck.h','OptiScaler/dlssnr/backend/NrAssetValidity.h',
        'OptiScaler/framegen/nvngx/DanielNrAssets.h','OptiScaler/dlssnr/backend/LemmylevniControls.cpp',
        'OptiScaler/dlssnr/backend/MochizukiProfilesMenu.h','OptiScaler/dlssnr/backend/MochizukiRouteController.cpp',
        'OptiScaler/dlssnr/backend/Selector.cpp','OptiScaler/dlssnr/backend/LmxxfBackend.h',
        'OptiScaler/framegen/nvngx/DanielRuntime.cpp','OptiScaler/dlssnr/backend/NrEngineMenu.h',
        'OptiScaler/dlssnr/DlssNr_Menu.cpp','tests/nr_engine_menu236.cpp','tests/daniel_runtime_win32_fake.h',
        'tests/daniel_runtime_bootstrap.cpp.in','OptiScaler/dlssnr/backend/LmxxfBackend.cpp')]
    result = dict(passed=all(r['passed'] for r in runs), runs=runs,
                  sources={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files})
    (out/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    return int(not result['passed'])

if __name__ == '__main__':
    raise SystemExit(main())
