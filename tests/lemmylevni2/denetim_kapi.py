"""Negative controls. No API writes. Synthetic jobs are not release inputs."""
import argparse
import copy
import os
import re
import shutil
import json
import sys
from pathlib import Path
import tempfile
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import denetim as d
import yayin_kanit as g

failures=0
def refuse(fn,*args):
    global failures
    try:
        fn(*args)
    except (ValueError, KeyError, OSError, TypeError):
        failures+=1
        return
    raise AssertionError('unexpected acceptance: '+fn.__name__)


sha=d.git('rev-parse','HEAD')
for path in (g.MAIN,g.LAB):
    run=dict(id=17,head_sha=sha,head_branch=g.BRANCH,path=path,event='push',repository=dict(full_name=g.REPO),
             status='completed',conclusion='success')
    jobs=[]
    for i,(name,steps) in enumerate(g.inventory(path).items()):
        jobs.append(dict(id=i+1,run_id=17,name=name,head_sha=sha,status='completed',conclusion='success',
                         started_at='first',completed_at='last',steps=[
            dict(name=s['name'],number=s['step'],conclusion='success' if s['required'] else 'skipped',
                 status='completed',started_at='first',completed_at='last') for s in steps]))
    table=dict(jobs=jobs,total_count=len(jobs))
    g.check_run(path,17,sha,run,table)
    for mutation in (dict(id=18),dict(head_sha='f'*40),dict(head_branch='ana'),dict(event='workflow_dispatch'),
                     dict(status='in_progress'),dict(conclusion='failure')):
        refuse(g.check_run,path,17,sha,dict(run,**mutation),table)
    for issue in ('empty','missing','duplicate','skip','step','wrong','forged'):
        other=copy.deepcopy(table)
        j=other['jobs'][0]
        if issue=='empty': other.update(jobs=[],total_count=0)
        elif issue=='missing': other['jobs'].pop()
        elif issue=='duplicate': other['jobs'][1]=j
        elif issue=='skip': j['steps'][0]['conclusion']='skipped'
        elif issue=='step': j['steps']=[]
        elif issue=='wrong': j['head_sha']='0'*40
        else: j['conclusion']='failure'
        refuse(g.check_run,path,17,sha,run,other)
marker=dict(name=g.PACKAGE,id=123,workflow_run=dict(id=17,head_branch=g.BRANCH,head_sha=sha),
            expired=False,expires_at='2099-01-01T00:00:00Z',size_in_bytes=99,digest='sha256:'+'0'*64)
args=(g.PACKAGE,17,sha,'0'*64,99)
g.check_file(marker,*args)
for mutation in (dict(expired=True),dict(size_in_bytes=98),dict(digest='sha256:'+'1'*64),dict(name='build'),
                 dict(expires_at='2001-01-01T00:00:00Z'),dict(workflow_run=dict(marker['workflow_run'],id=2))):
    refuse(g.check_file,dict(marker,**mutation),*args)
identity={'sha':sha}
refuse(g.reviews,dict(candidate=identity,open=[],unresolved=[],physical='unmeasured',reviews=[True]*3),identity)
refuse(g.reviews,dict(candidate=identity,open=[],unresolved=[],physical='unmeasured',reviews=[]),identity)
# Even a complete, self-consistent manifest must not validate a dummy package.
with tempfile.TemporaryDirectory() as temp:
    package=Path(temp)/'empty.zip'
    with ZipFile(package,'w') as archive:
        rows=[]
        for name in ('KUR.bat','OptiScaler.dll','MochizukiNrRuntime.dll','OpenFgRuntime.dll','OpenSrRuntime.dll',
                     'dlssnr-amd/dlssnr.bin','dlssnr-amd/dlssnr-small.bin'):
            archive.writestr(name,b'')
            rows.append(d.digest(b'')+' *'+name)
        archive.writestr('SHA256SUMS.txt','\n'.join(rows))
    refuse(g.package_info,package)
cli=argparse.ArgumentParser()
cli.add_argument('folder',type=Path,nargs='?')
cli.add_argument('--ek',type=int,choices=range(4))
args=cli.parse_args()
if args.folder:
    receipts=d.validate_all(args.folder,sha,args.ek)
    print('Verified inventory',len(receipts),'directories',sum(len(x['results']) for x in receipts),'invocations')
    for item in receipts:
        phase,seed=item['phase'],item['seed']
        origin=args.folder/f'tur-{phase}-{seed}'
        options=(sha,'kapsamli',phase,seed)
        data=d.validate(origin,*options)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for log in origin.glob('*.log'):
                (folder/log.name).write_bytes(log.read_bytes())
            receipt=folder/'result.json'
            for mutation in (dict(scope='other'),dict(compiler='x'),
                             dict(results=[dict(r,rc=1) for r in data['results']]),
                             dict(results=[dict(r,rc=124) for r in data['results']]),
                             dict(results=[dict(r,seconds=0) for r in data['results']]),
                             dict(results=[data['results'][0]]*len(data['results'])),dict(results=[dict(r,command=[]) for r in data['results']]),
                             dict(results=[dict(r,source='0'*64) for r in data['results']]),dict(results=[]),dict(sha='0'*40),dict(seed=seed+1),dict(results=data['results'][1:]),
                             dict(results=[dict(r,result='skipped') for r in data['results']])):
                receipt.write_text(json.dumps(dict(data,**mutation)))
                refuse(d.validate,folder,*options)
            # Recompute the receipt digest so the test exercises the content
            # check even for a validly hashed, newline-terminated partial log.
            def original(test):
                return (origin/(test+'.log')).read_bytes()

            fake_logs=[('audit_sequence',re.sub(rb'invalid=(\d+)',rb'invalid=\g<1>0',original('audit_sequence'),count=1))]
            if phase==1:
                fake_logs.append(('menu_round222',original('menu_round222').splitlines(keepends=True)[0]))
            elif phase==2:
                fake_logs.extend([
                    ('memory213',b''.join(original('memory213').splitlines(keepends=True)[:-1])),
                    ('boil_filter222',re.sub(rb'mixed seed=(\d+) recorded=\d+',rb'mixed seed=\1 recorded=0',
                                             original('boil_filter222'),count=1))])
            elif phase==3:
                fake_logs.extend([('depth503',b'age=3 blend=0.468750'),('benchmark222',d.CASES[13][2].encode()),
                                  ('test_measure',b'\nOK\n'),('test_measure',b'Ran 13 tests in 1.00s\nOK\n')])
                for status in (b'skipped',b'FAIL'):
                    fake_logs.append(('test_measure', original('test_measure').replace(b'... ok\n',b'... '+status+b'\n',1)))
            for test,raw in fake_logs:
                d.check(raw!=original(test),'negative control unchanged: '+test)
                copy_data=copy.deepcopy(data)
                row=next(r for r in copy_data['results'] if Path(r['name']).name==test)
                (folder/(test+'.log')).write_bytes(raw)
                row['sha256']=d.digest(raw)
                receipt.write_text(json.dumps(copy_data))
                refuse(d.validate,folder,*options)
                (folder/(test+'.log')).write_bytes(original(test))
            receipt.write_text(json.dumps(data))
            for marker in ('TIMEOUT','CANCELLED','FAILED'):
                raw=(origin/'audit_sequence.log').read_bytes()+marker.encode()+b'\n'
                forged=copy.deepcopy(data)
                forged['results'][0]['sha256']=d.digest(raw)
                receipt.write_text(json.dumps(forged))
                (folder/'audit_sequence.log').write_bytes(raw)
                refuse(d.validate,folder,*options)
            receipt.write_text(json.dumps(data))
            (folder/'audit_sequence.log').write_text('PASS')
            refuse(d.validate,folder,*options)
    if len(receipts)>3:
        extra=len(receipts)//3-1
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'audit'
            shutil.copytree(args.folder,root)
            key=f"tur-3-{d.SEEDS[3]+extra*104729}"
            hidden=Path(tmp)/'omitted'
            (root/key).rename(hidden)
            refuse(d.validate_all,root,sha,extra)
            hidden.rename(root/key)
            receipt=root/key/'result.json'
            raw=receipt.read_bytes()
            data=json.loads(raw)
            receipt.write_text(json.dumps(dict(data,seed=data['seed']+1)))
            refuse(d.validate_all,root,sha,extra)
            receipt.write_bytes(raw)
            # Preserve all default scopes. A repeated previous seed is still invalid.
            log=root/key/'audit_sequence.log'
            log.write_bytes((root/f'tur-3-{d.SEEDS[3]}'/'audit_sequence.log').read_bytes())
            data['results'][0]['sha256']=d.digest(log.read_bytes())
            receipt.write_text(json.dumps(data))
            refuse(d.validate_all,root,sha,extra)
            print('PASS missing, modified and repeated extra seed rejected',key)
    with tempfile.TemporaryDirectory() as tmp:
        log=Path(tmp)/'timeout.log'
        rc=d.record([sys.executable,'-c','import time;print("PASS",flush=True);time.sleep(30)'],
                    log,os.environ,timeout=1)
        d.check(rc==124 and log.read_bytes().endswith(b'TIMEOUT\n'),'timeout not recorded')
print('PASS audit negative controls',failures)
