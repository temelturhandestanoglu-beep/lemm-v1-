#!/usr/bin/env python3
"""Execute actual hotkey, global-save and migration publication code at CPU OS boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from test_mochizuki_model_alias20 import function

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
config=root/'OptiScaler/Config.cpp';config_header=config.with_suffix('.h')
controls=root/'OptiScaler/dlssnr/backend/LemmylevniControls.cpp'
hotkeys=controls.parent/'mochizuki_runtime/lemmy_settings.hpp'
controller=controls.parent/'MochizukiRouteController.cpp'
fixture=root/'tests/mochi110_model_writers.cpp.in'
code=fixture.read_text();source=config.read_text()
start=source.index('        ini.SetValue("DlssNr", "MochizukiAco"')
start=source.index(';',start)+1
end=source.index('        ini.SetValue("DlssNr", "MochizukiOriginalModel"',start)
code=code.replace('@SAVE_FLAG@',source[start:end])
header=config_header.read_text()
accessor=function(header,'    bool PendingMochizukiInt4Migration() const') if 'PendingMochizukiInt4Migration() const' in header else ''
code=code.replace('@PENDING_ACCESSOR@',accessor)
for marker,path,prefix in [('HOST_INPUT',controls,'std::string MigrationHostSettings()'),
                           ('ENSURE',controls,'bool EnsureMochi010Settings('),
                           ('SET_KEY',hotkeys,'inline bool SetKey('),('READ',hotkeys,'    Settings Read() const'),
                           ('PRESSED',hotkeys,'    void Pressed('),
                           ('COORDINATOR_CONSTRUCTOR',controller,'    Coordinator()'),
                           ('INVALIDATE',controller,'void Invalidate() noexcept'),
                           ('SETTINGS_CHANGED',controller,'void MochizukiSettingsChanged() noexcept')]:
    code=code.replace('@'+marker+'@',function(path.read_text(),prefix))
route=controller.read_text()
start=route.index('            const bool framesRetired=')
native=route.index('                if(desired==Adapter::Native) {',start)
code=code.replace('@DRAIN_PREFIX@',route[start:native])
native_body=function(route[native:],'if(desired==Adapter::Native) {')
end=native+len(route[native:])-len(route[native:].lstrip())+len(native_body)
publish=route.index('                if(ready && owner.gate.Publish(',end)
code=code.replace('@COMPAT_ADMISSION@',route[end:publish])
condition=route[publish:route.index('{',publish)].strip()
code=code.replace('@PUBLICATION_IF@',condition)
assert '@' not in code
# The include above is relative to the original product header, not the generated unit.
code=code.replace('#include "../../../third_party/mochizuki/windows/src/core/nr_model_paths.hpp"',
                  '#include "third_party/mochizuki/windows/src/core/nr_model_paths.hpp"')
unit=out/'model-writers.cpp';unit.write_text(code)
rows=[]
for name,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
    exe=out/name
    command=['g++','-std=c++20','-pthread','-Wall','-Wextra','-Werror',*flags,'-I'+str(root),
             '-I'+str(controls.parent),str(unit),'-o',str(exe)]
    built=subprocess.run(command,capture_output=True,text=True);(out/(name+'-compile.log')).write_text(built.stdout+built.stderr)
    row={'name':name,'compile_command':command,'compile_exit':built.returncode}
    if not built.returncode:
        run=subprocess.run([str(exe)],capture_output=True,text=True);(out/(name+'-run.log')).write_text(run.stdout+run.stderr)
        row['run_exit']=run.returncode;print(name,run.returncode,run.stdout.strip(),flush=True)
    else:print(name,built.returncode,built.stderr,flush=True)
    rows.append(row)
sources=[config,config_header,controls,hotkeys,controller,fixture,Path(__file__),
         controls.parent/'MochizukiRouteGate.h',
         controls.parent/'MochizukiRenoKeys.inc',controls.parent/'ObservedNrOptions.h',
         controls.parent/'mochizuki_runtime/MochizukiSettingsTransaction.h',
         controls.parent/'mochizuki_runtime/MochizukiSettingsMigration.h',
         controls.parent/'mochizuki_runtime/LemmylevniSettingsCore.h']
report={'passed':all(row.get('run_exit')==0 for row in rows),'results':rows,
        'sources':{str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
        'scope':'Actual production Pressed/Read, Config SaveIni flag fragment, host serializer, EnsureMochi010Settings, Coordinator constructor and compatibility worker drain/admission/publication slices with real Gate/Invalidate and atomic document transaction; Config storage, Win32 file publication/attributes, GPU drain observations and tone/logging boundaries supplied. Native initialization is outside this compatibility fixture. No Windows or GPU execution.',
        'windows_executed':False,'gpu_executed':False}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['passed'] else 1)
