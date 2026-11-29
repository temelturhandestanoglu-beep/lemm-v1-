#!/usr/bin/env python3
"""Exercise actual candidate preparation, cancellation and raw-guide metadata bodies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from test_lmxxf_own_submit import function
from nr_control_fixture import controls
ROOT=Path(__file__).resolve().parents[1]
CASES=('daniel-ready','daniel-no-substitution','daniel-partial','daniel-busy',
       'daniel-no-native-probe','daniel-progress-after-prepare','daniel-context-reuse',
       'daniel-runtime-pending','daniel-hooks-unavailable','daniel-device-broken','daniel-stopped',
       'daniel-exiting','daniel-invalid-size','daniel-missing-colour','daniel-foreign-colour',
       'daniel-unsupported-colour','daniel-multisample','daniel-context-failure',
       'daniel-output-failure','daniel-staging-failure','daniel-converter-failure',
       'daniel-srgb-staging','daniel-denied-srv-staging','daniel-pending-receipt','daniel-submitted-inactive',
       'daniel-failed-fit-retry','daniel-failed-context-retry','daniel-failed-converter-retry',
       'daniel-failed-layout-change','daniel-fast-recovery','daniel-fast-ready','daniel-capacity-fit','daniel-capacity-convert',
       'mochi-route-closed','mochi-hot-session-cold-model','mochi-worker-retention','mochi-builder','mochi-feature','mochi-unavailable','mochi-guides','mochi-depth-stencil')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    daniel=ROOT/'OptiScaler/dlssnr/backend/DanielNrBackend.cpp';mochi=ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp'
    bodies={path:path.read_text() for path in (daniel,mochi)}
    d='\n'.join(function(bodies[daniel],signature) for signature in
        ('Live::Preparation DanielNrBackend::Prepare(', 'void DanielNrBackend::DiscardRecorded('))
    helpers='\n'.join(function(bodies[daniel],signature) for signature in
        ('bool Texture(', 'DXGI_FORMAT StagingFormat(', 'bool ColourFormat('))
    slot_helpers='\n'.join(function(bodies[daniel],signature) for signature in
        ('Slot* Current()', 'const Slot* Current()', 'unsigned LiveJobs()', 'bool HasWork()',
         'bool OwnsList(', 'void ReleaseInputs('))
    m='\n'.join(function(bodies[mochi],signature) for signature in
        ('DWORD WINAPI LmxxfBackend::PrepareSessionWorker(', 'Live::Preparation LmxxfBackend::Prepare('))
    start=bodies[mochi].index('    const bool temporalOn =',bodies[mochi].index('ID3D12Resource* LmxxfBackend::RecordImpl('))
    guides=bodies[mochi][start:bodies[mochi].index('    // Reset is a frame contract',start)]
    types=''
    if 'Live::Preparation LmxxfBackend::PrepareAsync(' in bodies[mochi]:
        hdr=mochi.with_suffix('.h').read_text()
        types=hdr[hdr.index('    struct PreparationView {'):hdr.index('    friend struct IdleRegistration;')]
        m='\n'.join((function(bodies[mochi],'struct LmxxfBackend::ModelPreparation {')+';',
            function(bodies[mochi],'DWORD WINAPI LmxxfBackend::PrepareModelWorker('),
            function(bodies[mochi],'Live::Preparation LmxxfBackend::PrepareAsync('),m))
    header=(ROOT/'OptiScaler/Config.h').read_text()
    config_optional=header[header.index('enum HasDefaultValue'):header.index('constexpr inline int UnboundKey')]
    source=out/'prepare.cpp';source.write_text(controls(ROOT,(ROOT/'tests/nr_prepare2381.cpp.in').read_text()
        .replace('// @DANIEL@',d).replace('// @DANIEL_HELPERS@',helpers)
        .replace('// @DANIEL_SLOT_HELPERS@',slot_helpers)
        .replace('// @MODEL_TYPES@',types).replace('// @MOCHI@',m).replace('// @RECORD_GUIDES@',guides)).replace('template<class T>struct Option', config_optional+'\ntemplate<class T>struct Option'))
    binary=out/'prepare';command=['c++','-std=c++20','-O1','-g','-pthread','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-I'+str(ROOT/'tests'),'-I'+str(ROOT/'OptiScaler'),'-I'+str(mochi.parent),'-I'+str(mochi.parent/'mochizuki_runtime'),str(source),'-o',str(binary)]
    built=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(built.stdout+built.stderr);rows=[]
    if built.returncode:print(built.stderr)
    else:
        for case in CASES:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            row=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr);rows.append(row)
            (out/(case+'.log')).write_text(row['output']);print(case,run.returncode,row['output'].strip())
    (out/'results.json').write_text(json.dumps(dict(compile_exit_code=built.returncode,compile_command=command,cases=rows,
        production_sha256={str(path.relative_to(ROOT)):hashlib.sha256(body.encode()).hexdigest() for path,body in bodies.items()},
        real_record_gate_sha256={signature:hashlib.sha256(function(bodies[daniel],signature).encode()).hexdigest()
            for signature in ('ID3D12Resource* DanielNrBackend::RecordOwned(', 'void DanielNrBackend::Submitted(')},
        native_protocol_model='pre.1 external recording serial and consecutive GPU marker completion; no DLL execution',
        windows_executed=False,gpu_executed=False,real_host_executed=False),indent=2)+'\n')
    return int(bool(built.returncode) or any(r['exit_code'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
