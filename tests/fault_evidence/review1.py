"""Exercise real wire records and decoded conclusions from the first independent HF6 review."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import signal
import sys
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,required=True)
parser.add_argument('--review2-only',action='store_true')
args=parser.parse_args()
out=args.out.resolve()
out.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('lmvd',ROOT/'tools/read-fault-evidence.py')
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)
cases={}
logs=[]


def run(*cmd,expected=0):
    proc=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=30)
    logs.append(dict(command=list(map(str,cmd)),exit=proc.returncode,stdout=proc.stdout,stderr=proc.stderr))
    if proc.returncode!=expected:
        raise RuntimeError(f"expected exit {expected}, got {proc.returncode}: {proc.stderr}")
    return proc.stdout


def finish():
    passed=all(cases.values())
    (out/'results.json').write_text(json.dumps(dict(passed=passed,cases=cases,physical_windows=False),indent=2))
    (out/'commands.json').write_text(json.dumps(logs,indent=2))
    for name,value in cases.items():
        print('PASS' if value else 'FAIL',name)
    raise SystemExit(0 if passed else 1)


def review2(tmp):
    headers=tmp/'OptiScaler/diagnostics'
    headers.mkdir(parents=True)
    for name in ('FaultEvidence.h','FaultEvidenceSites.def','FaultEvidenceState.h','FaultEvidenceRetention.h'):
        shutil.copyfile(ROOT/'OptiScaler/diagnostics'/name,headers/name)
    path=headers/'FaultEvidenceState.h'
    source=path.read_text()
    mark='    if(!Claim(s,span.invocation))'
    assert source.count(mark)==1
    path.write_text(source.replace(mark,'    extern void TestAfterClosingOwner(Mapping&,Span) noexcept;\n'
                                    '    TestAfterClosingOwner(m,span);\n'+mark))
    exe=tmp/'closing-probe'
    run('c++','-std=c++20','-O2','-pthread','-fsanitize=undefined','-DLMVD_REVIEW2_PROBE','-I'+str(tmp),
        'tests/fault_evidence/review1.cpp','-o',str(exe))
    cap=tmp/'closing.lmvd'
    line=run(exe,'closing',cap,expected=-signal.SIGKILL)
    cases['closing_before_writer_snapshot']='owner=2147483649 writer=0 committed=1 incomplete=1 outcome=0' in line
    shutil.copyfile(cap,out/'closing.lmvd')
    run(sys.executable,'-B','tools/read-fault-evidence.py',cap,'--out',out/'closing')
    report=json.loads((out/'closing/Rapor.json').read_text())
    cases['closing_before_writer_cli']=(len(report['open'])==1 and report['open'][0]['incomplete_update']
        and report['coverage']['incomplete']==[['live',0]] and not report['retained_returns'])
    cases['closing_text_signals_unpublished_result']='sonuç yayımlanmadı' in (out/'closing/SONUC.txt').read_text()
    cap=out/'invalid-owner.lmvd'
    cases['never_published_owner_validation']='empty reserved=1 impossible=0' in run(exe,'empty-owner',cap)
    cases['never_published_invalid_owner_cli']=cli.decode(cap)['coverage']['unreadable']==[['live',0,'empty_owner']]
    cap=out/'long-summary.lmvd'
    run(exe,'long',cap)
    run(sys.executable,'-B','tools/read-fault-evidence.py',cap,'--out',out/'long')
    label=next(line for line in (out/'long/SONUC.txt').read_text().splitlines() if line.startswith('Son gözlenen başarılı'))
    cases['long_return_text_names_origin']='çağrı 1' in label and 'olay 2' in label and 'çağrı 2' not in label


with tempfile.TemporaryDirectory() as tmp:
    review2(Path(tmp))
if args.review2_only:
    finish()


with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'review'
    run('c++','-std=c++20','-O2','-pthread','-fsanitize=undefined','-I.','tests/fault_evidence/review1.cpp','-o',str(exe))
    bank,empty=(out/(s+'.lmvd') for s in ('bank','empty'))
    publication=run(exe,'publication',bank,empty)
    for name,tag,p in [('bank',3,bank),('empty',0,empty)]:
        line=next(row for row in publication.splitlines() if f'2->{tag};' in row)
        cases['selector_'+name+'_snapshot_and_disk']='committed/incomplete/outcome 0/1/' in line and 'maintenance valid 0' in line
        result=cli.decode(p)
        cases['selector_'+name+'_cli']=not result['open'] and bool(result['coverage']['unreadable'] or result['coverage']['incomplete'])
    cases['retention_progress']=run(exe,'retain').strip()=='bounded retention progress'
    cases['clock_thread_stress']='retained' in run(exe,'end-clock-stress')
    line=run(exe,'history')
    cases['full_event_order']='ticket 2 QPC 200 -> ticket 2 QPC 200' in line and 'loss flags 0' not in line
    line=run(exe,'ancestry')
    cases['compact_ancestry']='expected parent 65; recorded parent 65;' in line
    p=out/'clock.lmvd'
    line=run(exe,'clock',p)
    result=cli.decode(p)
    cases['unknown_return_clock']='owner 0; outcome 1;' in line and bool(result['retained_returns']) and result['retained_returns'][0]['returned']==0
    for mode in ('mixed','long','child'):
        p=out/(mode+'.lmvd')
        run(exe,mode,p)
        result=cli.decode(p)
        if mode=='child':
            cases['lexical_child_is_not_scope_return']=len(result['open'])==1
        else:
            cases[mode+'_open_reconciled']=not result['open'] and bool(result['coverage'].get('superseded_running'))
            if mode=='long':
                cases['successful_long_return']=any(r['kind']=='LongReturn' for r in result['completed'])
    p=out/'bridge.log'
    for frame,noise in ((0,''),(1,'HF2-IPC session=77 session=76 generation=4 frame=3 hostPid=888 hostBirth=12\n')):
        p.write_text(noise+f'HF2-IPC session=1 generation=2 frame={frame} hostPid=42 hostBirth=123 terminateAttempted=1 terminateSucceeded=1\n')
        report=dict(header=dict(pid=42,birth=123,revision='unknown'),open=[dict(correlation=dict(session=1,generation=2,frame=frame))],
                    retained_returns=[],first_errors=[],history=[])
        b=cli.bridge(p,report)
        cases['known_zero' if frame==0 else 'independent_malformed_line']=b['verified'] and len(b['observations'])==1
        if noise:
            cases['malformed_line_has_own_diagnostic']=b['invalid_observations']==[dict(line=1,reason='duplicate_fields',identity=None)]
old=out/'old-prototype.lmvd'
old.write_bytes(bytes(148048))
try:
    cli.decode(old)
except ValueError:
    cases['old_unshipped_layout_rejected']=True
else:
    cases['old_unshipped_layout_rejected']=False
finish()
