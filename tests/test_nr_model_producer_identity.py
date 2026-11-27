#!/usr/bin/env python3
"""Execute production model selection/fallback -> pins -> telemetry -> GetInfo -> report.

Vulkan capability metadata and Windows deny-write handle facts are substituted; the production diagnostic
assignment, selection, pin publication and getter are extracted, never retyped.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from test_mochizuki_fast_status import COMMON, RUNTIME, ROOT, function

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
producer=ROOT/'third_party/mochizuki/windows/src/core/nr_runtime.cpp'
source=producer.read_text();runtime=RUNTIME.read_text()
# Keep every selection, fallback, layer and pin statement verbatim. Only the
# Vulkan host metadata/ACO capability boundary is supplied by the CPU fixture.
legacy=source[source.index('    const bool legacy_network ='):source.index('    nr::binary::Source legacy_source;')]
selection=source[source.index('    NetworkModel network = config.network'):source.index('    impl_->post_blend_scale =')]
layers='#if NR_INT4\n'+source[source.index('    bool int4 = false;'):source.index("    // Where the pass's own cost is measured.")]
pack=source[source.index('    // The weights as one file'):source.index("    // One pass at the frame's own extent")]
pin=source[source.index('    std::unique_ptr<identity::FilePin> model_pin, auxiliary_pin;'):source.index('    const int built = s.build')]
build_cfg=source[source.index('    const nr::BuildCfgScope cfg_scope('):source.index('    const nr::BuildCfgScope cfg_scope(')+source[source.index('    const nr::BuildCfgScope cfg_scope('):].index('\n')]
code=COMMON+(ROOT/'tests/model_runtime_identity.cpp.in').read_text()
for marker,value in {'LEGACY':legacy,'SELECT':selection,'LAYERS':layers,'PACK':pack,'BUILD_CFG':build_cfg,'PIN':pin,
                     'NETWORK_MS':function(runtime,'    void NetworkMs('),
                     'TIMING_INFO':function(runtime,'    void TimingInfo('),
                     'MODEL_JSON':function((ROOT/'OptiScaler/diagnostics/DiagnosticReport.h').read_text(),'inline Json ModelJson('),
                     'GET_INFO':function(runtime,'int32_t GetInfo(')}.items():
    code=code.replace('@'+marker+'@',value)
results=[]
for name,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
    cpp=out/(name+'.cpp');exe=out/name;cpp.write_text(code)
    command=['g++','-std=c++20','-pthread','-Wall','-Wextra','-Werror','-DNR_INT4=1','-I'+str(ROOT),'-I'+str(ROOT/'OptiScaler'),*flags,str(cpp),'-o',str(exe)]
    built=subprocess.run(command,capture_output=True,text=True)
    (out/(name+'-compile.log')).write_text(built.stdout+built.stderr)
    row={'variant':name,'compile_command':command,'compile_exit':built.returncode}
    if not built.returncode:
        run=subprocess.run([str(exe),str(out/(name+'-models'))],capture_output=True,text=True)
        (out/(name+'-run.log')).write_text(run.stdout+run.stderr);row['run_exit']=run.returncode
        print(name,run.returncode,run.stdout[-1400:])
    else:print(name,'compile failed',built.stderr)
    results.append(row)
sources=[producer,producer.parent/'nr_legacy_model.hpp',producer.parent/'nr_build_cfg.hpp',producer.parent/'nr_ini_network.hpp',producer.parent/'nr_ini_int4.hpp',producer.parent/'nr_native_plan.hpp',producer.parent/'nr_model_identity.hpp',producer.parent/'nr_model_paths.hpp',RUNTIME,Path(__file__),ROOT/'tests/model_runtime_identity.cpp.in',ROOT/'tests/test_mochizuki_fast_status.py',ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h',ROOT/'OptiScaler/telemetry/ModelIdentity.h',ROOT/'OptiScaler/diagnostics/DiagnosticReport.h']
report={'passed':all(row.get('run_exit')==0 for row in results),'results':results,'sources':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sources},'portable_cpu_tested':True,'gpu_executed':False,'windows_executed':False,'scope':'Actual production selection/fallback, identity assignment, file pins, telemetry, GetInfo and report; Vulkan metadata and valid Windows read-protection boundary substituted; actual legacy preparation, selected-layer prerequisites and configuration scope execute; real POSIX FilePin hash/bytes execute and remain unprotected.'}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['passed'] else 1)
