#!/usr/bin/env python3
"""Üretim son görüntü bağlantısını CPU'da sınar; Windows/GPU/oyun testi değildir."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess

CASES=('first-engine-frame','first-engine-frame-public','daniel-public-reduced','daniel-no-substitution','off','unsupported','owned-legacy-transports','always-drs','reduced','nr-off','record-refused','consumer-refused',
       'warp-refused','unwarp-refused','invalid-flow','provider-throws','same-profile','profile-change','resize','toggle',
       'telemetry-source-toggle','telemetry-same-source','telemetry-old-epoch','telemetry-failed-neural-keeps-flow','telemetry-gpu-log-rate',
       'model-after-submit','model-read-failed','model-measure-off','model-consumer-refused',
       'model-enqueue-rejected','model-zero-real-passes','model-legacy-info','model-partial-info',
       'model-submit-throws','model-failed-info','model-short-info')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];a.out.mkdir(parents=True,exist_ok=True)
    source=root/'OptiScaler/dlssnr/amd/PresentExperimental.h';text=source.read_text()
    tls_path=root/'OptiScaler/dlssnr/submission/SubmissionTls.h';tls=tls_path.read_text()
    # Retain the production owned-list guard, including its real thread-local
    # counter, when compiling the extracted Frame body on a modeled D3D boundary.
    tls_begin=tls.index('inline thread_local int g_suppressProxyWrap')
    tls_end=tls.index('\n};',tls.index('struct SuppressProxyWrap'))+len('\n};')
    suppression='namespace DlssNr::Submission {\n'+tls[tls_begin:tls_end]+'\n}\n'
    start=text.index('        namespace Fov = AmdPreSr::Foveation;',text.index('    bool Frame(ID3D12Resource* back,'))
    end=text.index('        const auto finishConsumer =',start)
    production=text[start:end]
    consumer=text[text.index('            if (proof) { submissionInfo=*proof;submissionInfoValid=true; }',end):text.index('            if (neural && !modified',end)]
    backend=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    header=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.h').read_text()
    def block(src,marker):
        start=src.index(marker);opening=src.index('{',start);depth=1;pos=opening+1
        while depth: depth+=(src[pos]=='{')-(src[pos]=='}');pos+=1
        return src[start:pos]
    backend_body=block(backend,'bool LmxxfBackend::SubmitOwnLists(').replace('LmxxfBackend::SubmitOwnLists(', 'Backend::SubmitOwnLists(',1)
    backend_types='\n'.join(re.search(pattern,header).group() for pattern in [r'using BeforeOwnConsumer = [^;]+;',r'struct OwnSubmission \{[^}]+\};',r'using FinishOwnConsumer = [^;]+;'])
    backend_decl=re.search(r'bool SubmitOwnLists\([^;]+;',header).group()
    timing_start=text.index('        namespace Telemetry = Lemmylevni::Telemetry;',text.index('    bool Frame(ID3D12Resource* back,'))
    timing_end=text.index('        telemetrySource = source;',timing_start)+len('        telemetrySource = source;')
    timing=text[timing_start:timing_end]
    submit_start=text.index('        };',text.index('return modelAdmitted; //',end))+len('        };')
    submit_end=text.index('        if(guideSubmissionProven && useF5',submit_start)
    submission=text[submit_start:submit_end]
    fixture=suppression+Path(__file__).with_name('foveation_present_fixture.cpp.in').read_text()
    unit=a.out/'foveation-present.cpp';unit.write_text(fixture.replace('// @@PRODUCTION@@',production)
        .replace('// @@PRODUCTION_TELEMETRY@@',timing).replace('// @@PRODUCTION_SUBMISSION@@',submission).replace('// @@PRODUCTION_CONSUMER@@',consumer).replace('// @@PRODUCTION_BACKEND@@',backend_body).replace('// @@PRODUCTION_BACKEND_TYPES@@',backend_types).replace('// @@PRODUCTION_BACKEND_DECL@@',backend_decl))
    binary=a.out/'foveation-present'
    command=['g++', '-include', str(root/'tests/host_progress_boundary_stub.h'),'-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all',
             '-I'+str(root/'OptiScaler'),str(unit),'-o',str(binary)]
    build=subprocess.run(command,capture_output=True,text=True)
    (a.out/'compile.log').write_text(build.stdout+build.stderr)
    results=[]
    if build.returncode==0:
        for case in CASES:
            run=subprocess.run([str(binary),case],capture_output=True,text=True)
            results.append({'case':case,'exit':run.returncode,'output':run.stdout+run.stderr})
            print(results[-1]['output'].strip())
    else: print(build.stderr)
    report={'passed':build.returncode==0 and len(results)==len(CASES) and all(x['exit']==0 for x in results),
            'kind':'Üretim bağlantısı CPU regresyonu','real_gpu_test':False,'provider_executed':False,
            'scope':'Frame odaklı giriş, NR kayıt/tüketici, geri açma, gerçek gönderim sonrası model kimliği ve süre yayımı; GPU/provider sınırları modellenir.',
            'production_sha256':hashlib.sha256((production+timing+submission).encode()).hexdigest(),
            'source_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'submission_tls_sha256':hashlib.sha256(tls.encode()).hexdigest(),
            'submission_tls_unchanged':tls_path.read_text()==tls,
            'source_unchanged':source.read_text()==text,'compile_exit':build.returncode,'cases':results}
    (a.out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    return 0 if report['passed'] and report['source_unchanged'] and report['submission_tls_unchanged'] else 1
if __name__=='__main__':raise SystemExit(main())
