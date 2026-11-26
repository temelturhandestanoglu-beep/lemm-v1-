#!/usr/bin/env python3
"""Adversarial fixtures for the production external-capture analyzer; no ETW/GPU run."""
import argparse, copy, csv, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FIELDS=['Application','ProcessID','SwapChainAddress','QPCTime','Dropped','msBetweenPresents','msBetweenDisplayChange','msInPresentAPI']

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    rows=[dict(zip(FIELDS,['game.exe','123','0xA',str(1000+i*16),'0','16','16','1'])) for i in range(320)]
    baseline={'schema':1,'capture_completed':True,'presentmon_exit_code':0,'timed_out':False,'os':'Windows',
      'process_id':123,'qpc_frequency':1000,'qpc_start':900,'qpc_end':6200,'duration_seconds':5,'logs':[]}
    cases=[]
    def run(name,modify=None,valid=False,tamper=False,log=None,log_flags=None,log_status=None,daniel_failures=None):
        folder=out/name;folder.mkdir(exist_ok=True);data=copy.deepcopy(rows);meta=copy.deepcopy(baseline)
        if modify:modify(data,meta)
        capture=folder/'presentmon.csv'
        with capture.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=FIELDS);writer.writeheader();writer.writerows(data)
        meta['csv']={'file':'presentmon.csv','bytes':capture.stat().st_size,'sha256':hashlib.sha256(capture.read_bytes()).hexdigest()}
        if tamper:capture.write_text(capture.read_text()+'\n')
        if log is not None:
            path=folder/'internal-00.log';path.write_bytes(log)
            meta['logs']=[dict(file=path.name,bytes=len(log),sha256=hashlib.sha256(log).hexdigest(),**(log_flags or {}))]
        (folder/'capture.json').write_text(json.dumps(meta))
        result=subprocess.run([sys.executable,'-B',str(ROOT/'tools/analyze-stability102.py'),'--capture',str(folder)],capture_output=True,text=True,timeout=15)
        (folder/'test.log').write_text(result.stdout+result.stderr)
        report=json.loads((folder/'analysis.json').read_text()) if (folder/'analysis.json').is_file() else {}
        passed=(result.returncode==0)==valid and report.get('evidence_valid') is valid and report.get('product_stability_verified') is False
        if valid:
            passed=passed and len(report['swapchains'])==len({r['SwapChainAddress'] for r in data})
            passed=passed and report['swapchains'][0]['display_interval_ms']['p99']==16.0
        if log_status is not None:
            passed=passed and report.get('internal_log_status')==log_status
            passed=passed and report.get('internal_logs_complete') is (log_status=='complete')
            passed=passed and report.get('log_errors')==meta.get('log_errors',[])
        if daniel_failures is not None:
            passed=passed and report['internal_log_markers']['daniel_failure']==daniel_failures
        cases.append({'name':name,'passed':passed,'analyzer_exit':result.returncode})
        print(('PASS' if passed else 'FAIL')+' '+name,flush=True)
    run('valid-external-data',valid=True,log_status='not-collected')
    run('wrong-process',lambda d,m:d[5].update(ProcessID='999'))
    run('stale-qpc',lambda d,m:m.update(qpc_start=7000,qpc_end=13000))
    run('nonmonotonic',lambda d,m:d[20].update(QPCTime='1001'))
    run('nan-metric',lambda d,m:d[5].update(msInPresentAPI='nan'))
    run('negative-duration',lambda d,m:d[5].update(msBetweenPresents='-1'))
    run('hash-mismatch',tamper=True)
    run('incomplete',lambda d,m:m.update(capture_completed=False))
    run('too-few-samples',lambda d,m:d.__delitem__(slice(10,None)))
    run('no-displayed-frames',lambda d,m:[r.update(Dropped='1',msBetweenDisplayChange='0') for r in d])
    run('multiple-swapchains',lambda d,m:[r.update(SwapChainAddress='0xB') for r in d[::2]],valid=True)
    run('timeout',lambda d,m:m.update(timed_out=True))
    # Bind the two actual production log prefixes and compile the actual receipt
    # formatter. The previous English-only matcher misses both Turkish records.
    prefixes=[]
    for path in ('OptiScaler/dlssnr/amd/PresentExperimental.h','OptiScaler/dlssnr/amd/AmdBridge.cpp'):
        match=re.search(r'LOG_WARN\("(Daniel NR (?:Present|pre-SR) kayıt hatası:)',(ROOT/path).read_text())
        if not match:raise RuntimeError('Production Daniel failure log prefix changed: '+path)
        prefixes.append(match.group(1))
    cpp=out/'production-daniel-log.cpp';binary=out/'production-daniel-log'
    cpp.write_text('#include "OptiScaler/dlssnr/backend/NrFrameReceipt.h"\n#include <cstdio>\nint main(){'
        'DlssNr::Backend::NrFrameReceipt receipt;receipt.stage=DlssNr::Backend::NrRecordStage::PrepareOutput;'
        'receipt.SetCode("CreateCommittedResource","HRESULT",0x8007000e);'+
        ''.join('std::printf("%s %s\\n",'+json.dumps(prefix,ensure_ascii=False)+',receipt.DiagnosticText().text);' for prefix in prefixes)+'}\n')
    subprocess.run(['c++','-std=c++20','-I',str(ROOT),'-I',str(ROOT/'OptiScaler'),str(cpp),'-o',str(binary)],check=True,timeout=30)
    production_log=subprocess.check_output([str(binary)],timeout=10)
    run('production-daniel-failures',valid=True,log=production_log,log_status='complete',daniel_failures=2)
    run('requested-log-copy-failed',lambda d,m:m.update(log_errors=['Requested product log: access denied']),
        valid=True,log_status='incomplete',daniel_failures=0)
    run('partial-log-copy-failed',lambda d,m:m.update(log_errors=['Second requested log: access denied']),
        valid=True,log=production_log,log_status='incomplete',daniel_failures=2)
    run('truncated-log',valid=True,log=production_log,log_flags={'truncated':True},log_status='incomplete',daniel_failures=2)
    run('rotated-log',valid=True,log=production_log,log_flags={'rotated':True},log_status='incomplete',daniel_failures=2)
    run('empty-log',valid=True,log=b'',log_status='not-collected',daniel_failures=0)
    pwsh=shutil.which('pwsh')
    if pwsh:
        result=subprocess.run([pwsh,'-NoProfile','-NonInteractive','-File',str(ROOT/'tools/capture-stability102.ps1'),'-PresentMonPath','C:/Tools/PresentMon.exe','-GameProcessId','123','-OutputDirectory',str(out/'plan-target'),'-PlanOnly'],capture_output=True,text=True,timeout=15)
        try:plan=json.loads(result.stdout);passed=result.returncode==0 and '--qpc_time' in plan['arguments'] and '--v1_metrics' in plan['arguments'] and '--session_name' in plan['arguments'] and not (out/'plan-target').exists()
        except (ValueError,KeyError):passed=False
        (out/'capture-plan.log').write_text(result.stdout+result.stderr)
    else:passed=False
    cases.append({'name':'actual-powershell-plan','passed':passed});print(('PASS' if passed else 'FAIL')+' actual-powershell-plan',flush=True)
    summary={'passed':all(c['passed'] for c in cases),'cases':cases,'fixtures_synthetic':True,'windows_etw_executed':False,'physical_gpu_executed':False}
    (out/'results.json').write_text(json.dumps(summary,indent=2)+'\n');return 0 if summary['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
