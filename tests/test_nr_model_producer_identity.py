#!/usr/bin/env python3
"""Execute production model selection/fallback -> pins -> telemetry -> GetInfo -> report.

Vulkan/weight-conversion and Windows deny-write handle facts are substituted; the production diagnostic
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
selection=source[source.index('    NetworkModel network = NetworkModel::Small;'):source.index('    impl_->network = network;')]
int4=source[source.index('    bool int4 = false;'):source.index('    impl_->int4_mixed = int4;')+len('    impl_->int4_mixed = int4;')]
assignment=source[source.index('    impl_->loaded_model.kind ='):source.index('    // One pass at the frame\'s own extent')]
pack_start=source.index('    const auto pack = experimental ? xweights')
pack=source[pack_start:source.index(';',pack_start)+1]
pin=source[source.index('        model_pin = std::make_unique<identity::FilePin>(pack);'):source.index('    const int built = s.build')]
# The enclosing GPU-build guard is replaced; its entire file-pin body is real.
pin=pin[:pin.rindex('    }')]
code=COMMON+(ROOT/'tests/model_runtime_identity.cpp.in').read_text()
for marker,value in {'SELECT':selection,'INT4':int4,'PACK':pack,'ASSIGN':assignment,'PIN':pin,
                     'NETWORK_MODEL':function((producer.parent/'nr_native_plan.hpp').read_text(),'enum class NetworkModel')+';',
                     'NETWORK_MS':function(runtime,'    void NetworkMs('),
                     'TIMING_INFO':function(runtime,'    void TimingInfo('),
                     'MODEL_JSON':function((ROOT/'OptiScaler/diagnostics/DiagnosticReport.h').read_text(),'inline Json ModelJson('),
                     'GET_INFO':function(runtime,'int32_t GetInfo(')}.items():
    code=code.replace('@'+marker+'@',value)
# The source's namespace aliases are declared outside Runtime's constructor.
code=code.replace('using nr::NetworkModel;','using nr::NetworkModel;namespace identity=nr::identity;')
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
sources=[producer,producer.parent/'nr_native_plan.hpp',producer.parent/'nr_model_identity.hpp',producer.parent/'nr_model_paths.hpp',RUNTIME,Path(__file__),ROOT/'tests/model_runtime_identity.cpp.in',ROOT/'tests/test_mochizuki_fast_status.py',ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h',ROOT/'OptiScaler/telemetry/ModelIdentity.h',ROOT/'OptiScaler/diagnostics/DiagnosticReport.h']
report={'passed':all(row.get('run_exit')==0 for row in results),'results':results,'sources':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sources},'portable_cpu_tested':True,'gpu_executed':False,'windows_executed':False,'scope':'Actual production selection/fallback, identity assignment, file pins, telemetry, GetInfo and report; Vulkan metadata, weight conversion and valid Windows read-protection boundary substituted; real POSIX FilePin hash/bytes execute and remain unprotected.'}
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['passed'] else 1)
