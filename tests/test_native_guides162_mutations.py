#!/usr/bin/env python3
"""Negative controls on generated production-method replay units; production files are untouched."""
import argparse,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--replay',type=Path,required=True);p.add_argument('--exports',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
units={'replay':(a.replay/'replay.cpp').read_text(),'exports':(a.exports/'present-guide-safety.cpp').read_text()}
mutations=[
 ('removed-is-complete','replay','if(completed==UINT64_MAX)return false;','if(false)return false;','removed'),
 ('event-is-proof','replay','if(!signaled || completed==UINT64_MAX || completed<postSerial)return false;','if(!signaled || completed==UINT64_MAX)return false;','false-wake'),
 ('lost-submission-poison','replay','postSubmissionUnconfirmed=true;','postSubmissionUnconfirmed=false;','failed-signal'),
 ('old-main-covers-post','replay','if(!WaitForPost(ms))return false;','/* mutation: skipped post proof */','main-does-not-cover-post'),
 ('skipped-frame-post','replay','!context->stopped && context->serial!=serialBefore &&','!context->stopped &&','render-skipped-no-stale'),
 ('stale-guide-source','replay','submittedGuideFrame.source!=source ||','false ||','native-stale'),
 ('skip-nontarget-rescale','replay','if (upscale) Guides(in);','if (upscale && !in.keepNativeGuides) Guides(in);','stage-nontarget-native-request'),
 ('wrong-output-dimensions','exports','guides->outputWidth = context->postWidth;','guides->outputWidth = context->width;','native-guide-export'),
 ('wrong-guide-dimensions','exports','guides->width = context->width;','guides->width = context->postWidth;','native-guide-export'),
 ('wrong-native-resource','exports','guides->motion = context->motion;','guides->motion = context->legacyFsr.FullMotion();','native-guide-export'),
 ('missing-layout-reset','exports','context->lastBridgeReset || layoutChanged','context->lastBridgeReset','guide-layout-reset'),
]
results=[]
for name,kind,old,new,case in mutations:
    assert old in units[kind],name
    cpp=a.out/(name+'.cpp');cpp.write_text(units[kind].replace(old,new));binary=a.out/name
    build=subprocess.run(['c++','-std=c++20','-O1','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(cpp),'-o',str(binary)],capture_output=True,text=True)
    (a.out/(name+'-build.log')).write_text(build.stdout+build.stderr)
    run=subprocess.run([str(binary),case],capture_output=True,text=True) if build.returncode==0 else None
    rejected=run is not None and run.returncode!=0
    output=run.stdout+run.stderr if run else build.stdout+build.stderr
    results.append(dict(name=name,case=case,build=build.returncode,exit=run.returncode if run else None,rejected=rejected,output=output));print(name,'REJECTED' if rejected else 'MISSED',output.strip())
(a.out/'results.json').write_text(json.dumps(dict(passed=all(r['rejected'] for r in results),mutations=results),indent=2));raise SystemExit(not all(r['rejected'] for r in results))
