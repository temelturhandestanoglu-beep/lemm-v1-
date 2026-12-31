"""Recompute P20's training fit, game/control identity and regression vetoes."""
import json,hashlib,struct,numpy as np,gzip
from integrity import HERE,sha,read,must
from sealed import digest,BAD,UNK,NONE,GOOD
from assess import quick
from engine.test_evidence import check_game
from . import model,paired_game

def gz(name):
    return json.loads(gzip.decompress((HERE/'wide'/name).read_bytes()))

def verify():
    root=HERE/'wide'
    g=read('wide/gate.json')
    artifact=root/'p20.lnp'
    must(model.target()==artifact.read_bytes() and digest(g['recipe'])==g['task'],'P20 model')
    moments=np.mean(list(g['moments'].values()),axis=0)
    solution=np.linalg.solve(moments[:5,:5]+np.eye(5)*1.e-6,moments[:5,5])
    must(np.allclose(solution,g['weights'],atol=1e-7,rtol=1.e-6),'P20 solve')
    live=read('wide/p20-live.json')
    check_game(live)
    parity=read('wide/p20-parity.json')
    config=live['spec']['settings']
    coeff=hashlib.sha256(struct.pack('<5f',*g['weights'])).hexdigest()
    must(config['gate_sha']==coeff and config['generator']==sha(root/'p20_engine.py'),'P20 live gate')
    must(live['spec']['sha256']==g['recipe']['body']==sha(HERE/'models/p17.lnr'),'P20 trunk')
    must(live['spec']==parity['spec'] and parity['passed'] and parity['rgb8_peak']<=1,'P20 execution')
    measurements=gz('paired_game.json.gz')
    must(measurements['gate']==sha(root/'gate.json') and measurements['source']==sha(root/'paired_game.py')
         and measurements['live']=='p17' and not measurements['p20_live'],'P20 paired scope')
    scores,limits=paired_game.aggregate(measurements['rows'])
    must(scores==measurements['summary'] and limits==measurements['limits'],'P20 paired')
    tests=gz('p20-open.json.gz')
    must(tests['trunk']==g['recipe']['body'] and tests['gate']==sha(root/'gate.json') and
         tests['source']==sha(root/'regress.py') and len(tests['sets'])==4,'P20 controls')
    refs=quick.archive()
    flags={}
    for key,d in tests['sets'].items():
        rows={f:dict(quick.controls(refs,key,f),Y=a['Y']) for f,a in d['rows'].items()}
        must(set(rows)==set(refs['R42'][key]['rows']),'families')
        panel=quick.summarize(rows,key.rsplit('_',1)[0],d['repeat'])
        for k,v in panel.items():must(digest(d[k])==digest(v),'P20 paired summary '+k)
        flags[key]=panel['flags']
    failures={}
    for kind in ['geometry','temporal']:
        v=gz('p20-'+kind+'.json.gz')
        must(v['gate']==sha(root/'gate.json') and v['trunk']==live['spec']['sha256'] and
              v['adapter']==sha(root/'identity_test.py') and v['regression_only'],'P20 '+kind)
        failures[kind]=not v['pass']
    failed=any(failures.values()) or any(f['trails'] for f in flags.values())
    b=any(f['preservation'] or f['screen'] or f['joint'] for f in flags.values())
    gates=dict(A=GOOD,B=BAD if b else UNK,C=BAD if failed else UNK,D=limits['p20']['status'],
               E=BAD if b or failed or limits['p20']['status']==BAD else UNK,
               F=dict(closer=NONE,appearance=NONE),G=NONE,H=NONE)
    return dict(name='p20',model=sha(artifact),package=live['package'],task=g['task'],gates=gates,
                seconds=max(v['credited_s'] for v in live['active']),limits=limits['p20'],
                live=True,p20_live_in_paired_session=False,accepted=False)
