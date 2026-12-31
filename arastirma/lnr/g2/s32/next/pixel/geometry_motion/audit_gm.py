"""Verify the protected tree separately, bind one candidate and replay open vetoes."""
import gzip,hashlib,json,platform,shutil,stat,subprocess as sp,sys,zipfile
from pathlib import Path
import gmnet as g
from gmformat import parse
from sealed import GOOD,BAD,UNK,NONE,combine,digest
from reference import bridge, locks

G=g.HERE
P=G.parent
ROOT=g.pnet.ROOT
TOP=ROOT.parents[2]
PREFIX=G.relative_to(TOP).as_posix()+'/'
BASE='0747eb34040f584fcb3ed53e18bdb3bdd96bc59c'
OLD='d07274a1c67ecac997872c806cf90363018f90efc7bd302d2b21e37c6271cffc'
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):
    data=p.read_bytes()
    result=json.loads(gzip.decompress(data) if p.suffix=='.gz' else data)
    digest(result)
    return result
def sha(p):
    require(p.resolve()==p and stat.S_ISREG(p.lstat().st_mode) and not p.lstat().st_mode&0o111,'non-regular '+p.name)
    return g.sha(p)
def git(*args):
    return sp.check_output(['git','-C',str(TOP),*args],text=True).splitlines()
def doctor():
    import torch,numpy
    return dict(python=platform.python_version(),platform=platform.system(),arch=platform.machine(),
                torch=str(torch.__version__),numpy=numpy.__version__,cuda=torch.cuda.is_available(),
                hardware={k:Path(k).exists() for k in ('/dev/dri','/dev/kfd','/dev/dxg')},
                compiler=bool(shutil.which('c++')),system_powershell=bool(shutil.which('pwsh')),
                isolated_game=(g.WORK.parent/'lumen/game/tree.json').is_file(),parent=sha(g.PARENT),
                reference=bridge.doctor(),free_MiB=shutil.disk_usage(ROOT).free//2**20)
def protected():
    require(sha(P/'checksums.json')==OLD,'old inventory')
    paths=read(P/'checksums.json')
    require(len(paths)==489,'pixel count')
    for k,v in paths.items():require(sha(P/k)==v,'old pixel '+k)
    legacy=read(P/'protected.json')['paths']
    require(len(legacy)==1218,'protected count')
    for k,v in legacy.items():require(sha(ROOT.parent/k)==v,'old source '+k)
    return len(legacy)+len(paths)+1
def inventory():
    result={}
    for p in sorted(G.rglob('*')):
        require(not p.is_symlink(),'symbolic link')
        if not p.is_dir() and p!=G/'manifest.json':result[p.relative_to(G).as_posix()]=sha(p)
    return result
def scope():
    require((TOP/'.git').exists(),'verify from the Git worktree to establish branch identity')
    require(git('branch','--show-current')==['arastirma/lnr'],'wrong branch')
    git('merge-base','--is-ancestor',BASE,'HEAD')
    tree=git('ls-tree','-r',BASE,'arastirma/lnr')
    require(len(tree)==1708 and all(s.startswith('100644 blob ') for s in tree),'baseline modes')
    diff=git('diff','--raw','--no-renames',BASE,'HEAD')
    changed=set()
    for line in diff:
        data,k=line.split('\t')
        require(data.split()[1]=='100644' and data.split()[4]=='A' and k.startswith(PREFIX),'unsafe delta')
        changed.add(k[len(PREFIX):])
    require(changed==set(inventory())|{'manifest.json'},'uncommitted change')
    require(not git('status','--short'),'dirty workspace')
    return git('rev-parse','HEAD')[0]
def package(name,model):
    sys.path.insert(0,str(G/'live'))
    import pack
    archive=G/'live'/(name+'-win.zip')
    expected,meta=pack.files_for(model,name)
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None and sorted(z.namelist())==sorted(expected),'package files')
        for file,data in expected.items():require(z.read(file)==data,'package changed '+file)
    return dict(zip=sha(archive),shader=meta['shader'],pin=meta['pin'],files=len(expected))
def verify():
    from store_runs import review
    old=protected()
    entries=inventory()
    sha(G/'manifest.json')
    require(read(G/'manifest.json')==dict(base=BASE,mode='100644',paths=entries),'manifest')
    candidate=read(G/'candidate.json')
    name=candidate['name']
    target=G/'models'/f'{name}.lnr'
    require(parse(target.read_bytes(),name)==candidate['spec'],'wrong candidate')
    require(package(name,target)==candidate['windows'],'wrong package')
    import bindings
    require(candidate['base']==BASE and bindings.context(candidate)==read(G/'lock.json'),'exam plan mismatch')
    for job in read(G/'experiments/queue.json').values():
        require(len(job['jobs'])==job['count'] and all(sha(G/'models'/(r['name']+'.lnr'))==r['model']
                for r in job['jobs']),'incorrect progression')
    for label,path in [('D15','recovery'),('D25','recovery25')]:
        rec=read(G/'experiments'/(path+'.json'))
        row=read(G/'experiments'/(label+'.json.gz'))
        require(rec['interrupted']==400 and rec['steps']==1200 and rec['same_history'] and
                rec['task']==row['task'] and rec['restart']==row['model']==rec['full'],'wrong resume')
    return dict(base=BASE,head=scope(),protected=old,inventory=len(entries)+1,trials=review(),model=sha(target),verified=True)

def outcome(open_b,open_c,open_d,silver,independent=None):
    # Independent measurements may only be supplied by a bound evaluator.
    status=independent or {}
    b,c,d=[combine([flag,status.get(k,NONE)]) for flag,k in zip((open_b,open_c,open_d),'BCD')]
    perf=status.get('G',NONE)
    install=status.get('H',NONE)
    e=combine([b,c,d,perf,install])
    gates=dict(A=GOOD,B=b,C=c,D=d,E=e,F={k:silver[k] for k in ('closer','appearance')},G=perf,H=install)
    closer=all(gates[k]==GOOD for k in 'ABCDEGH') and gates['F']['closer']==GOOD
    return dict(gates=gates,playable_closer=closer,accepted=closer and gates['F']['appearance']==GOOD)

def open_report():
    from measure.check import review
    from visibility import report as visibility
    import sensitivity
    sys.path.insert(0,str(G/'live'))
    import check_game
    candidate=read(G/'candidate.json')
    name=candidate['name']
    target=G/'models'/f'{name}.lnr'
    tag=sha(target)
    require(candidate['spec']==parse(target.read_bytes(),name),'candidate')
    require(package(name,target)==candidate['windows'],'zip')
    game=check_game.assess(G/'live'/f'{name}.json.gz',G/'live'/f'{name}paired.json.gz',target)
    require(game['model']==tag and game['shader']==candidate['shader'] and game['package']==candidate['linux'],'live binding')
    metrics=review(G,tag)
    data=read(G/'experiments/visibility.json')
    vis=visibility(data['rows'])
    require(vis==data['summary'],'visibility')
    rank=read(G/'experiments/sensitivity.json')
    require(rank['model']==tag,'intervention identity')
    parity=read(G/'experiments/cpu.json')
    require(parity['model']==tag and parity['passed'] and parity['p99']<=1e-5 and
            parity['peak']<=5e-5 and parity['code']<=1,'CPU comparison')
    limits=[p['flags'] for p in metrics['panels'].values()]
    fail_b=any(q['screen'] or q['preservation'] or q['joint'] or q['worst'] for q in limits)
    fail_c=(any(q['trails'] for q in limits) or metrics['dark']>0 or
            any(not v['passed'] for k in metrics['geometry'].values() for v in k.values()) or
            any(not v['passed'] for v in metrics['time'].values()) or
            any(not v['direct']['all']['passed'] for v in vis.values()))
    fail_d=(not all(game[k] for k in ('linked','live_valid','paired_valid','geometry_valid')) or
            game['limits']['status']==BAD)
    import bindings,records
    evidence=records.extra(candidate)
    benefit=records.contribution(target,rank)
    fail_b |= not benefit['necessary']
    fail_c |= bool(evidence['mismatches'])
    fail_d |= bool(evidence['mismatches'])
    silver=bindings.development(target)
    return dict(name=name,model=tag,windows=candidate['windows'],linux=candidate['linux'],
                benefit=benefit,extended=evidence,reference={k:silver[k] for k in ('closer','appearance','measured')},
                game=game,open_image=metrics,visibility={k:v['direct']['all'] for k,v in vis.items()},
                **outcome(*(BAD if v else UNK for v in (fail_b,fail_c,fail_d)),silver))
def report():
    verify()
    import secondary
    require(digest(secondary.compare())==digest(read(G/'experiments/decisions.json')),'stale diagnostics')
    result=open_report()
    require(digest(result)==digest(read(G/'state.json')),'stale verdict')
    return result
