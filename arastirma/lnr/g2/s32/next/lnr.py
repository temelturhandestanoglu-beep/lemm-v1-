"""Research entry point from g2. No automatic downloads or installation."""
import sys,os,json,platform,argparse,shutil,importlib.util,subprocess,re
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
sys.path[:0]=list(map(str,(root,root.parent,root.parents[1])))
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
from vault import verify,read,HERE,WORK,ROOT,require
from verdict import evaluate

def doctor():
    return dict(python=sys.version.split()[0],platform=platform.system(),machine=platform.machine(),
                free_MiB=shutil.disk_usage(ROOT).free//2**20,card_nodes=sorted(p.name for p in Path('/dev/dri').glob('*')),
                modules={k:importlib.util.find_spec(k) is not None for k in ('numpy','torch')},
                programs={k:bool(shutil.which(k)) for k in ('Xvfb','g++','cmake','glslangValidator','pwsh')},
                sdk=(WORK/'game/cache').is_dir(),gpu_verified=None,silver_runtime=None,identity=verify())

def extra(args,tag):
    from audit import windows_audit as wa
    suites={}
    common=None
    windows=read('evidence/'+read('candidate.json')['name']+'-windows.json')
    for kind in ('speed','long'):
        request=getattr(args,kind)
        if request:
            plan,folder,ledger=request
            cfg=wa.json_file(Path(plan))
            require(cfg['kind']==kind and cfg['spec']['sha256']==tag and cfg['package']==windows['package'],'campaign pin')
            require(cfg['settings']['shader']==windows['shader'] and cfg['settings']['runtime']==windows['runtime'],'renderer pin')
            if common is not None:require(cfg['settings']==common,'platform mismatch')
            common=cfg['settings']
            suites[kind]=wa.audit_suite(Path(folder),cfg,ledger)
    silver=None
    if args.silver:
        from silver.paired import evaluate as compare
        require(args.silver_lock,'exam lock required')
        silver=compare(args.silver,HERE/read('candidate.json')['path'],'exam',args.silver_lock)
    return suites,silver

def run(args):
    if args.job=='doctor':return doctor()
    identity=verify()
    if args.job=='verify':return identity
    if args.job=='report':
        result=evaluate(identity,*extra(args,identity['model']))
        if not any((args.speed,args.long,args.silver)):
            require(result==read('state.json'),'outdated assessment')
        return result
    if args.job=='continue':
        import client,progress
        with client.exclusive():
            require(evaluate(identity)==read('state.json'),'prior measurements')
            from factor.resume import advance
            recent=advance(one=args.one)
            if args.one and recent['restored']:
                return dict(recent=recent,jobs=[],accepted=False)
            return dict(progress.run(args.one),recent=recent)
    if args.job=='test':return tests()
    raise ValueError(args.job)

def tests():
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=os.pathsep.join(map(str,(HERE,HERE.parent,ROOT))))
    results={}
    for package in ('audit','benefit','chroma','controls','domain','field','geometry/tests','high','lightgame',
                    'light32game','light41game','light42game','light46game','light48game','light50game','light52game','force52','routepick','silver/tests','taa/tests','temporal/tests','win','tests'):
        folder=HERE/package
        if (folder/'__init__.py').exists():
            parts=[package+'.'+p.stem for p in sorted(folder.glob('test*.py'))]
        else:parts=['discover','-s',str(folder)]
        p=subprocess.run([sys.executable,'-B','-m','unittest',*parts],cwd=ROOT,env=env,
                         stderr=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        if p.returncode:
            print(p.stdout,p.stderr,file=sys.stderr)
            raise ValueError('suite '+package)
        matches=re.findall(r'Ran (\d+) tests?',p.stderr)
        require(matches and int(matches[-1])>0 and 'skipped=' not in p.stderr,'incomplete '+package)
        results[package]=int(matches[-1])
        print(package,results[package],file=sys.stderr,flush=True)
    return dict(suites=results,passed=sum(results.values()))

def main():
    p=argparse.ArgumentParser()
    sp=p.add_subparsers(dest='job',required=True)
    for k in ('doctor','verify','test'):sp.add_parser(k)
    sp.add_parser('continue').add_argument('--one',action='store_true')
    report=sp.add_parser('report')
    for v in ('speed','long'):
        report.add_argument('--'+v,nargs=3,metavar=('PLAN','ROOT','INDEPENDENT_SHA'))
    report.add_argument('--silver',type=Path,action='append')
    report.add_argument('--silver-lock',type=Path)
    print(json.dumps(run(p.parse_args()),ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':main()
