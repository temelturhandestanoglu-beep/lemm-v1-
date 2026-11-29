#!/usr/bin/env python3
"""Exercise actual ImGui NR engine selection and explicit cached validation on CPU."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from nr_asset_controller_fixture import compose
from nr_real_asset_fixture import prepare, production_tree, CASES as REAL_CASES
import re

CASES=('blocked_draw','unchanged_polls','stale_poll','start_failures','exception','capture_contention','same_draw_recheck','name','explicit_validation','not_checked','choose_off','future_schema','choose_daniel','independent_availability','unavailable_daniel','return_mochi')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--menu-header',type=Path,help='Frozen production header for a baseline comparison; copied verbatim')
    p.add_argument("--real-probe",action="store_true")
    p.add_argument("--production-base",help="Compile real probe against this local git revision")
    p.add_argument("--vendor",type=Path,help="Optional original vendor payload paths as JSON")
    a=p.parse_args();root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    production=production_tree(root,out,a.production_base) if a.real_probe else root
    imgui=production/'OptiScaler/include/imgui';config=out/'imgui-test-config.h'
    config.write_text('#include "'+str(imgui/'imconfig.h')+'"\n#undef IMGUI_ENABLE_FREETYPE\n')
    sources=[root/'tests/nr_engine_menu236.cpp',*(imgui/(s+'.cpp') for s in ('imgui','imgui_draw','imgui_tables','imgui_widgets'))]
    if not a.real_probe:(out/'nr_asset_controller.inc').write_text(compose(root))
    flags=['-I'+str(out)]
    if a.real_probe:
        flags.append('-DHF6_REAL_DANIEL')
        vendor=json.loads(a.vendor.read_text()) if a.vendor else None
        prepare(production,out,vendor,root)
        flags.extend(['-I'+str(production/'OptiScaler/dlssnr/backend'),'-I'+str(production/'external/nlohmann'),'-I'+str(root/'tests/asset-win-stubs')])
    if a.menu_header:
        overlay=out/'include/dlssnr/backend';overlay.mkdir(parents=True)
        (overlay/'NrEngineMenu.h').write_bytes(a.menu_header.read_bytes())
        (overlay/'Kind.h').write_bytes((production/'OptiScaler/dlssnr/backend/Kind.h').read_bytes())
        flags.append('-I'+str(out/'include'))
    command=['c++','-std=c++20','-O0','-g','-DIMGUI_ENABLE_TEST_ENGINE','-DIMGUI_USER_CONFIG="'+str(config)+'"',*flags,
             '-I'+str(production/'OptiScaler'),'-I'+str(production/'OptiScaler/include'),'-I'+str(imgui),
             *map(str,sources),*(['-lcrypto'] if a.real_probe else []),'-o',str(out/'menu')]
    built=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(built.stdout+built.stderr)
    cases=[]
    if built.returncode==0:
        for name in (REAL_CASES if a.real_probe else CASES):
            r=subprocess.run([str(out/'menu'),name,*([str(out/'real-assets')] if a.real_probe else [])],capture_output=True,text=True,timeout=20)
            (out/(name+'.log')).write_text(r.stdout+r.stderr);cases.append(dict(name=name,exit_code=r.returncode))
            print(name,r.returncode,(r.stdout+r.stderr).strip())
    else:print(built.stderr)
    if a.real_probe:
        sources.extend([out/'nr_asset_controller.inc', out/'trust-data.json', root/'tests/nr_menu_real_platform.cpp.in',
                        root/'tests/nr_real_asset_fixture.py',production/'OptiScaler/dlssnr/backend/NrCheckedAsset.h'])
    sources.extend([Path(__file__),production/'OptiScaler/dlssnr/backend/NrEngineMenu.h',production/'OptiScaler/dlssnr/backend/Kind.h'])
    report=dict(passed=built.returncode==0 and len(cases)==(len(REAL_CASES) if a.real_probe else len(CASES)) and all(r['exit_code']==0 for r in cases),
                compile_exit_code=built.returncode,compile_command=command,cases=cases,
                sources={str(f.relative_to(production)) if f.is_relative_to(production) else str(f.relative_to(root)) if f.is_relative_to(root) else f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sources},
                windows_executed=False,gpu_executed=False,host_started=False,actual_imgui=True)
    if a.menu_header:
        report['menu_header_override']={'path':str(a.menu_header.resolve()),'sha256':hashlib.sha256(a.menu_header.read_bytes()).hexdigest()}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
