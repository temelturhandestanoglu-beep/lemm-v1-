"""Freeze all model-selection dependencies before rendering any of the new test scenes."""
from pathlib import Path
import os,subprocess as sp,sys,shutil
from identity import BASE,EV,HERE,ROOT,WORK,atomic,candidate,digest,encode,read,sha
import package32 as pkg
REPO=ROOT.parents[2]
BRANCH='arastirma/lnr'
ORIGIN='https://github.com/temelturhandestanoglu-beep/lemm-v1-.git'
SCOPE='arastirma/lnr/g2/s32/'
LOCK=HERE/'lock.json'
SHA=HERE/'checksums.json'
A1='2b92ae57395e234bce435fd1881e79f4f3779360'
MUTABLE={'README.md','DEVAM.md','SONUC.md','state.json','checksums.json','lock.json'}
def git(*args):
    return sp.check_output(['git',*args],cwd=REPO,text=True,timeout=75).strip()
def head(remote=False):
    if not (REPO/'.git').exists():
        if remote:raise ValueError('continue requires the research worktree')
        return None
    if git('branch','--show-current')!=BRANCH:raise ValueError('branch')
    current=git('rev-parse','HEAD')
    for ref,prefix in ((BASE,SCOPE),(A1,'arastirma/lnr/g2/')):
        git('merge-base','--is-ancestor',ref,current)
        for extra in [(current,),('--cached',),()]:
            for line in git('diff','--no-renames','--raw',ref,*extra).splitlines():
                code,path=line.split('\t')
                if not code.startswith(':000000 100644 ') or not code.endswith(' A') or not path.startswith(prefix):
                    raise ValueError('protected file '+path)
    if remote:
        if git('remote','get-url','origin')!=ORIGIN:raise ValueError('remote URL')
        ref='refs/heads/'+BRANCH
        if git('ls-remote','--heads','origin',ref)!=current+'\t'+ref:raise ValueError('remote disagreement')
        if git('status','--porcelain'):raise ValueError('uncommitted changes')
    return current
def protected():
    from g2 import verify
    v=verify()
    if v['a1']!=189:raise ValueError('A1 needed for the research comparison')
    old=ROOT/'evidence/checksums.json'
    if len(read(old))!=262:raise ValueError('G2 incomplete')
    return {'a1':sha(ROOT.parent/'evidence/checksums.json'),'g2':sha(old),
            'old_lock':sha(ROOT/'evidence/exam-lock.json'),'old_thresholds':sha(ROOT/'configs/thresholds.json')}
def inventory():
    names={}
    for p in sorted(HERE.rglob('*')):
        if '__pycache__' in p.parts:continue
        if p.is_symlink():raise ValueError('link in source directory')
        if p.is_file():names[p.relative_to(HERE).as_posix()]=sha(p)
    return names
def dependencies():
    fixed={'evidence/dev.json','evidence/train.json','evidence/opponent.json.gz','evidence/learning.json.gz',
           'evidence/development.json.gz','evidence/selection.json'}
    return {k:v for k,v in inventory().items() if k not in MUTABLE and not k.startswith('supplement/') and
            (not k.startswith('evidence/') or k in fixed or k.startswith('evidence/shape-'))}
def recipe(name,source):
    import light32,score32
    return dict(version=1,candidate=candidate(name)[0],source=source,spec=pkg.build_spec(name),
        controls=sorted(score32.functions()),domains=list(score32.DOMAINS),
        groups=light32.recipes('exam'),seed=391,repeats=[947,2027],bootstrap=[2027,4000,.95],
        min_pixels=64,min_families=8,gain=.0001,loss=.001,location=.1,repeat_max=1e-6,
        original=protected(),files=dependencies())
def seal(name):
    source=head()
    if not source or git('status','--porcelain') or LOCK.exists() or (WORK/'blind').exists():raise ValueError('freeze requires clean new protocol')
    chosen=read(EV/'selection.json')
    if chosen['main']!=name or chosen['model']!=candidate(name)[0]['sha256']:raise ValueError('not selected')
    record=recipe(name,source)
    if not set(record['files'])<={p[len(SCOPE):] for p in git('ls-files',SCOPE).splitlines()}:
        raise ValueError('untracked source')
    atomic(LOCK,record)
    return sha(LOCK)
def validate(record,expected):
    if not record or encode(record)!=encode(expected):raise ValueError('lock or input changed')
def check(name=None):
    record=read(LOCK)
    name=name or record['candidate']['name']
    validate(record,recipe(name,record['source']))
    current=head()
    if current:
        git('merge-base','--is-ancestor',record['source'],current)
        if git('rev-parse','HEAD:'+SCOPE+'lock.json')!=git('hash-object',str(LOCK)):raise ValueError('uncommitted holdout lock')
        commits=git('log','--diff-filter=A','--format=%H','--',SCOPE+'lock.json').splitlines()
        if len(commits)!=1 or git('rev-parse',commits[0]+'^')!=record['source']:raise ValueError('not the first lock')
        if git('diff','--name-only',commits[0],current,'--',SCOPE+'lock.json'):raise ValueError('replaced lock')
    return record

def verify_files():
    rows=inventory()
    rows.pop('checksums.json',None)
    if rows!=read(SHA):raise ValueError('delivery checksums')
    return len(rows)

def resume(name):
    import recovery32,learn32,bench32,hardware,gzip,json
    with pkg.lock(True,'research'),pkg.lock(True):
        source=head(True)
        check(name)
        verify_files()
        bench32.guard()
        shared=read(HERE/'state.json')
        spec,_=candidate(name)
        if (shared['model']!=spec['sha256'] or not shared['source'] or shared['step']!=400 or
            not shared['failures'] or shared['lock']!=sha(LOCK)):raise ValueError('incomplete state')
        folder=WORK/'opponent'/f'{name}-391'
        session=WORK/'progress.json'
        last=read(session) if session.exists() else None
        if last and (last['model']!=spec['sha256'] or last['lock']!=sha(LOCK) or last['phase'] not in ['running','recorded']):
            raise ValueError('invalid local state')
        if pkg.location(name).exists():pkg.audit(name)
        expected=json.loads(gzip.decompress((EV/'opponent.json.gz').read_bytes()))[f'{name}-391']
        ck=learn32.verify_checkpoint(folder,expected['config']) if folder.exists() else None
        job='train' if ck is None or ck['step']<400 else 'contrast'
        if ck and ck['step']==400 and (sha(folder/'model.g2')!=spec['sha256'] or
                len(ck['sequence'])!=400):raise ValueError('incomplete training')
        state=dict(source=source,model=spec['sha256'],phase='running',job=job,lock=sha(LOCK),
                   step=ck['step'] if ck else 0,hardware=hardware.render_nodes())
        atomic(session,state)
        if job=='train':
            row=recovery32.train(name,391,recovery32.data_home())
            if row['order']!=expected['order']:raise ValueError('different samples')
            state.update(phase='recorded',step=400,export=row['final'])
        else:
            import follow32
            result=follow32.run(name,recovery32.data_home())
            atomic(WORK/'contrast.json',result)
            state.update(phase='recorded',evidence=sha(WORK/'contrast.json'),effect=result['fraction'])
        state['checkpoint']=sha(folder/'last.pt')
        atomic(session,state)
        return state
