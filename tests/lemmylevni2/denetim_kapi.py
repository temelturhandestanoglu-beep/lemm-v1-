"""Negative controls. No API writes. Synthetic jobs are not release inputs."""
import copy
import json
import sys
from pathlib import Path
import tempfile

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
if len(sys.argv)>1:
    for phase,seed in d.SEEDS.items():
        origin=Path(sys.argv[1])/f'tur-{phase}-{seed}'
        options=(sha,'kapsamli',phase,seed)
        data=d.validate(origin,*options)
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for log in origin.glob('*.log'):
                (folder/log.name).write_bytes(log.read_bytes())
            receipt=folder/'result.json'
            for mutation in (dict(results=[]),dict(sha='0'*40),dict(seed=seed+1),dict(results=data['results'][1:]),
                             dict(results=[dict(r,result='skipped') for r in data['results']])):
                receipt.write_text(json.dumps(dict(data,**mutation)))
                refuse(d.validate,folder,*options)
            receipt.write_text(json.dumps(data))
            (folder/'audit_sequence.log').write_text('PASS')
            refuse(d.validate,folder,*options)
print('PASS audit negative controls',failures)
