"""Re-run numerical tests in a temporary folder, never edit captured baselines."""
from pathlib import Path
import sys,subprocess,tempfile,json,math,shutil
root=Path(__file__).resolve().parent
def compare(a,b,path):
    if isinstance(a,dict):
        assert a.keys()==b.keys(),path
        for k,v in a.items():compare(v,b[k],path+'/'+k)
    elif isinstance(a,list):
        for i,(u,v) in enumerate(zip(a,b,strict=True)):compare(u,v,path+'/'+str(i))
    elif isinstance(a,(float,int)):assert math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-9),(path,a,b)
    else:assert a==b,(path,a,b)
def replay(data):
    with tempfile.TemporaryDirectory() as base:
        work=Path(base);(work/'quiet').mkdir()
        for path in [*root.glob('*.py'),*root.glob('quiet/*.py'),root/'pins.json']:
            shutil.copy(path,work/path.relative_to(root))
        def run(*cmd,sub=False,fail=False):
            result=subprocess.run([sys.executable,'-B',*cmd],cwd=work/'quiet' if sub else work,
                                  text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            if fail:
                assert result.returncode!=0 and 'AssertionError: untrusted new area affected' in result.stdout,result.stdout
            elif result.returncode:raise RuntimeError(result.stdout)
        def check(p):
            compare(json.loads((root/p).read_text()),json.loads((work/p).read_text()),p)
            print('PASS',p,flush=True)
        run('red.py',fail=True);run('red.py','both')
        run('quiet/check.py')
        run('settled.py',str(data));check('settled.json')
        for name in ('raw','risk','calm','both','center','blend','negative'):
            dest=f'quiet/{name}.json'
            args=['--candidate','model.py','--name',name] if name!='negative' else []
            run('quiet/quiet.py','--out',dest,*args);check(dest)
        run('slowpan.py','--candidate','../model.py',sub=True);check('quiet/slowpan.json')
        for name in ('residual','axis','longtest'):
            run(name+'.py',sub=True);check('quiet/'+name+'.json')
if __name__=='__main__':replay(Path(sys.argv[1]).resolve())
