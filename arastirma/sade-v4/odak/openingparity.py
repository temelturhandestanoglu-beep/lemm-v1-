"""Measure both valid history and missing history, including FP16 and final rounding."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
import numpy as np
import openingmodel as model
import recoverymodel as stable
import echoparity
from residualparity import evaluate,extract
from parity import HERE,LIMIT,ROOT,SEED,sha

NAMES=('joint','radial','collar','rebuild')
def reference(slot,r):
    x,p,q=(r[:,i,:3] for i in range(3))
    args=dict(slot=slot,raw=r[:,4,:3],past=r[:,5,:3],gap=r[:,1,3:4],age=r[:,2,3:4])
    out=model.pic(x,p,q,**args)
    assert tuple(out)==NAMES
    missing=model.pic(x,p,q,usable=False,**args)
    # Missing history must give the same result with different older measurements.
    neutral=model.pic(x,p,q,**{**args,'past':args['raw']})
    for name in NAMES:
        np.testing.assert_array_equal(missing[name],neutral[name])
        assert np.max(abs(missing[name]-out[name]))>1./255.
    for mod in (dict(age=0.),dict(gap=1.)):
        cfg={**args,**mod}
        control=stable.pic(x,p,q,**cfg)['settle']
        for val in model.pic(x,p,q,**cfg).values():
            np.testing.assert_array_equal(val,control)
    return out,missing

def run(tmp):
    files=dict(test=Path(__file__),runner=HERE/'parity.cpp',candidate=HERE/'openingmodel.py',
               shader=HERE/'openingshader.py',parity=HERE/'parity.py',echo=HERE/'echoparity.py')
    for k in ['residualparity','recoverymodel','recoveryshader','echomodel','echoshader','residualmodel','residualshader']:
        files[k]=HERE/(k+'.py')
    for k in ['weights','gradweights','residualweights']:
        files[k]=HERE/'evidence'/(k+'.json')
    hashes={k:sha(p)for k,p in files.items()}
    subprocess.run([sys.executable,'-B',files['shader'],tmp],cwd=ROOT,check=True)
    exe=tmp/'parity'
    inc=os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    subprocess.run(['g++','-std=c++20','-I',inc,files['runner'],'-l:libvulkan.so.1','-o',exe],check=True)
    rows,_=echoparity.sample()
    disabled=rows.copy()
    disabled[:,:,6,3]=-1.
    data,missing=tmp/'samples.bin',tmp/'missing.bin'
    rows.tofile(data)
    disabled.tofile(missing)
    hashes.update(samples=sha(data),disabled=sha(missing))
    expected,absent=zip(*(reference(s,r) for s,r in enumerate(rows)),strict=True)
    results={}
    for name in NAMES:
        clean=tmp/(name+'_clean.comp')
        shader,spv,out=tmp/'one.comp',tmp/'one.spv',tmp/(name+'.bin')
        shader.write_text(extract(clean.read_text()))
        subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3',shader,'-o',spv],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',spv],check=True)
        slots,driver=evaluate(exe,spv,data,out,rows,[m[name] for m in expected])
        alt,other=evaluate(exe,spv,missing,out,disabled,[m[name] for m in absent])
        assert driver==other
        results[name]=dict(clean=sha(clean),kernel=sha(shader),spirv=sha(spv),slots=slots,disabled=alt)
        print(name,[(s['max_rgb8'],s['over_limit'],s['fp16']['rounded_rgb8_changed'])for s in slots+alt])
    assert all(sha(p)==hashes[k]for k,p in files.items())
    return dict(seed=SEED,strength=3.,grouped=True,limit_rgb8=LIMIT,numpy=np.__version__,driver=driver,
                compiler=subprocess.check_output(['glslangValidator','--version'],text=True).splitlines()[0],
                sha256=hashes,results=results)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        report=run(Path(tmp))
    (HERE/'evidence/parity_opening.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    if any(s['over_limit']for r in report['results'].values()for s in r['slots']+r['disabled']):
        sys.exit('Kanal hatası 0,0001 RGB8 sınırını aştı')
