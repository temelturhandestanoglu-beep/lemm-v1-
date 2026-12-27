"""Recompile the variants with the original shaderc checks in a temporary folder."""
import json, sys, subprocess, tempfile
from pathlib import Path
from series import groups
D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'koruma'))
import shadercheck as check

def run(phase):
    generator, names = groups[phase]
    out = {}
    with tempfile.TemporaryDirectory() as root:
        subprocess.run([sys.executable,'-B',str(D/(generator+'.py')),root],check=True)
        cc=check.Compiler('libshaderc.so.1')
        for method in dict.fromkeys(['v3','shield',*names.split()]):
            f = Path(root)/(method+'_clean.comp')
            data=check.read(f)
            rec=out[method]=dict(source=check.sha(data))
            if method=='v3': assert rec['source']==check.V3
            else:
                for version in ('clean','fault'):
                    tag=method+'_'+version
                    path=Path(root)/tag
                    proc=subprocess.run([sys.executable,'-B',str(D.parent/'koruma/shadercheck.py'),'--repo','.',
                        '--candidate',str(path)+'.comp','--out',str(path)],check=False,stdout=subprocess.DEVNULL)
                    r=json.loads((path/'shadercheck.json').read_text())
                    assert proc.returncode==int(bool(r['failures']))
                    assert r['sources']['candidate']['input_sha']==check.sha(check.read(Path(str(path)+'.comp')))
                    rec[version+'_checked']=not r['failures']
                    rec[version+'_failures']=r['failures']
                    rec[version+'_comparisons']=r['comparisons']
                    if version=='clean': baseline=r['sources']['candidate']['variants']['sade']['sha256']
            src=check.expand(data.decode(),check.FAST.resolve(),{}).encode()
            set_mode=cc.compile_options_set_optimization_level
            for level,key in enumerate(('base','perf')):
                cc.compile_options_set_optimization_level=lambda opts,unused:set_mode(opts,level*2)
                blob,asm=cc.compile(src,['LEMMY_SADE'])
                cc.validate(blob)
                meta=check.inspect(blob,asm)
                rec[key]={**meta['counts'],'sha256':meta['sha256']}
                if method!='v3' and level==0: assert baseline==meta['sha256']
            cc.compile_options_set_optimization_level=set_mode
            print(method,rec['perf'],flush=True)
    return out

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    key=sys.argv[1]
    report=run(key)
    (D/'evidence'/('cost-'+key+'.json')).write_text(json.dumps(report,indent=2)+'\n')
    if any(row.get(k+'_failures') for row in report.values() for k in ('clean','fault')):
        raise SystemExit('Static gate failed. See the recorded comparisons.')
