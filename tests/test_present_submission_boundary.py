#!/usr/bin/env python3
"""Execute the actual Present submit/Signal boundaries with partial-queue faults."""
import argparse,hashlib,json,subprocess,re
from pathlib import Path
CASES=['consumer-throws-after-recording','provider-throws-after-producer','rejected-model-still-covers-consumer','final-signal-failure',
       'success-awaits-actual-fence-and-reset','lease-rejection-keeps-context-pinned',
       'no-detail-provider-failure','direct-execute-failure','serial-exhaustion-before-submit',
       'previous-unconfirmed-blocks-submit']
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source=root/'OptiScaler/dlssnr/amd/PresentExperimental.h';text=source.read_text()
    begin=text.index('guideWork.mayBeSubmitted=true;');end=text.index('bool neuralTimingAccepted=false;',begin)
    signal=text.index('const auto frameSignal=',end);finish=text.index('if(guideSubmissionProven && useF5',signal)
    backend=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
    header=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.h').read_text()
    def block(src,marker):
        start=src.index(marker);opening=src.index('{',start);depth=1;pos=opening+1
        while depth: depth+=(src[pos]=='{')-(src[pos]=='}');pos+=1
        return src[start:pos]
    types='\n'.join(re.search(pattern,header).group() for pattern in [r'using BeforeOwnConsumer = [^;]+;',r'struct OwnSubmission \{[^}]+\};',r'using FinishOwnConsumer = [^;]+;'])
    declaration=re.search(r'bool SubmitOwnLists\([^;]+;',header).group()
    sections={'BEGIN':text[begin:end],'SIGNAL':text[signal:finish], 'BACKEND':block(backend,'bool LmxxfBackend::SubmitOwnLists('),
              'IDLE':block(backend,'void LmxxfBackend::TrackIdleQueue('), 'TYPES':types, 'DECL':declaration,
              'DETAIL':text[text.index('            if (sourceDetail && !sourceDetail->SubmissionPossible',text.index('const auto finishConsumer =')):text.index('            if (layers && !layers->SubmissionPossible',text.index('const auto finishConsumer ='))]}
    unit=Path(__file__).with_name('present_submission_boundary.cpp.in').read_text()
    for k,v in sections.items():unit=unit.replace('// @PRODUCTION_'+k+'@',v)
    cpp=out/'present-boundary.cpp';cpp.write_text(unit);binary=out/'present-boundary'
    command=['c++', '-include', str(root/'OptiScaler/diagnostics/HostProgress.h'),'-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(cpp),'-o',str(binary)]
    r=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);records=[]
    if r.returncode==0:
        for case in CASES:
            q=subprocess.run([str(binary),case],capture_output=True,text=True);(out/(case+'.log')).write_text(q.stdout+q.stderr)
            records.append({'case':case,'exit_code':q.returncode,'output':q.stdout+q.stderr});print(case,q.returncode,(q.stdout+q.stderr).strip())
    else:print(r.stderr)
    report={'passed':r.returncode==0 and len(records)==len(CASES) and all(c['exit_code']==0 for c in records),
            'compile_command':command,'compile_exit_code':r.returncode,'cases':records,'production_sections_sha256':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in sections.items()},
            'production_source_unchanged':source.read_text()==text,'windows_executed':False,'gpu_executed':False,
            'modeled_boundaries':['provider Execute/return/throw','queue Execute/Signal/COM references',
                                  'source-detail COM wrapper, using actual lease policy',
                                  'GuideLease callbacks, checking ordering and exact final fence arguments']}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(not report['passed'])
if __name__=='__main__':raise SystemExit(main())
