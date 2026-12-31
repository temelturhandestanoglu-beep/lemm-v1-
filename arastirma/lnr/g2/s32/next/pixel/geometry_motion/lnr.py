"""Geometry and motion research entry. Invoke from the g2 directory."""
from pathlib import Path
import argparse,os,sys,subprocess as sp,json,time
G=Path(__file__).resolve().parent
P=G.parent
N=P.parent
ROOT=N.parents[1]
WORK=ROOT/'.work/geometry_motion'
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
sys.path[:0]=[str(p) for p in (G,P,N,N.parent,ROOT)]
os.environ['PYTHONPATH']=os.pathsep.join(sys.path[:5])
def advance(one):
    import fcntl,gmtrain as t,gmbank as b,gmnet as g
    WORK.mkdir(exist_ok=True,parents=True)
    with (WORK/'writer.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        data,dev=map(b.bank,('train','dev'))
        actions=[]
        outcomes={}
        def step(c):
            label=c['name']
            prior=(WORK/'runs'/label/'done.json').is_file()
            if not prior and (G/'experiments'/(label+'.json.gz')).is_file():
                from frontier import frozen
                row=frozen(label)
                rc=row['recipe']
                if (t.key(rc)!=row['task'] or c!=rc['args'] or row['model']!=g.sha(G/'models'/(label+'.lnr')) or
                    rc['source']!=data[1]['source'] or rc['train']!=data[1]['sha'] or rc['dev']!=dev[1]['sha']
                    or rc['trainer']!=g.sha(t.__file__) or rc['format']!=g.sha(G/'gmformat.py') or
                    row['dev']!=t.evaluate(g.load(G/'models'/(label+'.lnr')),dev[0],c,dev[1])):
                    raise ValueError('incompatible archived study '+label)
                outcomes[label]=row
                return False
            try:row=t.fit(c,data,dev)
            except BaseException as err:
                with (WORK/'faults.jsonl').open('a') as log:
                    print(json.dumps(dict(name=label,error=type(err).__name__,when=time.time())),file=log)
                raise
            outcomes[label]=row
            if not prior:
                result=dict(name=label,model=row['model'],dev=t.summary(row))
                print(json.dumps(result),flush=True)
                actions.append(result)
            return one and len(actions)>0
        # The first population is pinned to the initial field adapter and never
        # reused as training observations. Continue only on the corrected schema.
        from frontier import next_trial as propose
        while len(actions)<16:
            job=propose(outcomes)
            if job is None:
                from drive import follow
                try:actions.extend(follow(one))
                except BaseException as err:
                    with (WORK/'faults.jsonl').open('a') as log:
                        print(json.dumps(dict(name='game-fit',error=type(err).__name__,when=time.time())),file=log)
                    raise
                break
            if step(job):break
        return actions
def main():
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['doctor','verify','test','continue','report'])
    a.add_argument('--one',action='store_true')
    args=a.parse_args()
    WORK.mkdir(exist_ok=True,parents=True)
    if args.action=='continue':out=advance(args.one)
    elif args.action=='test':
        for sub in ['','live']:
            sp.run([sys.executable,'-B','-m','unittest','discover','-s',str(G/sub)],check=True)
        out=dict(tests='passed')
    else:
        import audit_gm
        out=getattr(audit_gm,args.action)()
    print(json.dumps(out,indent=2,allow_nan=False,ensure_ascii=False))
if __name__=='__main__':main()
