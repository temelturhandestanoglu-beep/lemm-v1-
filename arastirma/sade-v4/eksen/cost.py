"""Two static builds. Optimized SPIR-V counts are neither ISA nor time."""
import sys,subprocess,tempfile,hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'koruma'))
import shadercheck as check
cc=check.Compiler('libshaderc.so.1')
set_mode=cc.compile_options_set_optimization_level
dest=D/'evidence/cost.json'
out=json.loads(dest.read_text()) if '--resume' in sys.argv else {}
with tempfile.TemporaryDirectory() as root:
    subprocess.run([sys.executable,'-B',str(D/'ridge.py'),root],check=True)
    for key in 'v3 glide onlya onlyx neither direct replica softcap flatcap grain texture balance steady equal bound disagree reserve lightequal lightreserve prism shield'.split():
        path=Path(root)/(key+'_clean.comp')
        data=check.read(path)
        if key=='v3':assert check.sha(data)==check.V3
        if key in out:
            assert out[key]['source']==check.sha(data)
            continue
        src=check.expand(data.decode(),check.FAST.resolve(),{}).encode()
        by=out[key]={'source':check.sha(data)}
        for opt in (0,2):
            cc.compile_options_set_optimization_level=lambda o,unused:set_mode(o,opt)
            spv,asm=cc.compile(src,['LEMMY_SADE'])
            cc.validate(spv)
            metrics=check.inspect(spv,asm)
            by['perf' if opt else 'base']=dict(**metrics['counts'],sha256=metrics['sha256'])
            print(key,opt,metrics['counts'],flush=True)
        if key!='v3':
            for mode in ['clean','fault']:
                raw=json.loads((D/'static'/(key+'_'+mode)/'shadercheck.json').read_text())
                assert not raw['failures']
                assert raw['sources']['candidate']['input_sha']==check.sha(check.read(Path(root)/(key+'_'+mode+'.comp')))
                if mode=='clean':
                    assert raw['sources']['candidate']['variants']['sade']['sha256']==by['base']['sha256']
                by[mode+'_checked']=True
(D/'evidence/cost.json').write_text(json.dumps(out,indent=2)+'\n')
