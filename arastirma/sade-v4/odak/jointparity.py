"""Test joint responses in isolation, including unavailable history and raw centre changes."""
from pathlib import Path
import json, os, re, subprocess, sys, tempfile
import numpy as np
import jointmodel, echoparity
from parity import F32, HERE, LIMIT, ROOT, SEED, sha
from residualparity import evaluate

NAMES = ('plane','facet','rivet','relief')


def extract(source):
    prefix = echoparity.PREFIX.replace('float pair_detail(', 'float v4_edge(')
    suffix = echoparity.SUFFIX.replace('v4_energy=rows[i].stats.w;',
        'v4_valid=rows[i].stats.w>=0.; v4_change=rows[i].motion.x;')
    peak, = re.findall(r"^float v4_abs\(vec3 [^{}]+\{[^{}]*\}", source, re.M)
    picture, = re.findall(r"^vec3 v4_picture\(.*?(?=^// END_PICTURE)", source, re.M | re.S)
    assert 'v4_valid && gap<1.' in picture and 'v4_valid=' in suffix
    return '\n'.join((prefix,'bool v4_valid; float v4_change;',peak,picture,suffix))


def banks():
    samples = echoparity.sample()[0].copy()
    samples[:,:,7,0] = -1.
    yield 'slots',samples
    rng = np.random.default_rng(17753)
    observed = samples.copy()
    c = observed[:,:,7,0]
    c[:] = rng.uniform(0.,4./255.,size=c.shape)
    for i,level in enumerate((0., .5, 1., 3., 255.)):
        c[:,i::8] = level/255.
    yield 'measured',observed
    raw = observed.copy()
    raw[:,:,4,:3] = rng.uniform(-.2,.2,size=raw[:,:,4,:3].shape).astype(np.float16)
    yield 'independent_raw',raw
    disabled = raw.copy()
    disabled[:,:,6,3] = -1.
    yield 'disabled',disabled


def run(tmp):
    files = dict(test=Path(__file__),runner=HERE/'parity.cpp',candidate=HERE/'jointmodel.py',
                 shader=HERE/'jointshader.py',base=HERE/'parity.py',reader=HERE/'residualparity.py',
                 echo=HERE/'echoparity.py',features=HERE/'jointfit.py',limit=HERE/'echomodel.py')
    for k in ('weights','gradweights','jointweights'):
        files[k] = HERE/'evidence'/(k+'.json')
    hashes = {k:sha(p) for k,p in files.items()}
    subprocess.run([sys.executable,'-B',files['shader'],tmp],cwd=ROOT,check=True)
    exe = tmp/'parity'
    inc = os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    subprocess.run(['g++','-std=c++20','-I',inc,files['runner'],'-l:libvulkan.so.1','-o',exe],check=True)
    results = {}
    for name in NAMES:
        clean = tmp/(name+'_clean.comp')
        glsl,spv = tmp/(name+'.comp'),tmp/(name+'.spv')
        glsl.write_text(extract(clean.read_text()))
        subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3',glsl,'-o',spv],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',spv],check=True)
        results[name] = dict(clean=sha(clean),kernel=sha(glsl),spirv=sha(spv))
    drivers = set()
    for key,rows in banks():
        data = tmp/'samples.bin'
        rows.tofile(data)
        hashes[key] = sha(data)
        expected = []
        for s,r in enumerate(rows):
            x,p,q = (r[:,i,:3] for i in range(3))
            args = dict(slot=s,raw=r[:,4,:3],past=r[:,5,:3],gap=r[:,1,3:4],age=r[:,2,3:4],
                        usable=r[:,6,3:4]>=0.,change=r[:,7,:1])
            vals = jointmodel.pic(x,p,q,**args)
            assert tuple(vals)==NAMES
            if key=='measured':
                other = jointmodel.pic(x,p,q,**{**args,'change':-1.})
                for name in NAMES:
                    assert np.array_equal(vals[name],other[name])==(name=='plane')
            if key=='disabled':
                other = jointmodel.pic(x,p,q,**{**args,'past':args['raw'],'usable':True})
                for name in NAMES:np.testing.assert_array_equal(vals[name],other[name])
            expected.append(vals)
        for name in NAMES:
            slots,driver = evaluate(exe,tmp/(name+'.spv'),data,tmp/'out.bin',rows,
                                    [v[name] for v in expected])
            drivers.add(driver)
            results[name][key] = slots
            print(key,name,[(s['max_rgb8'],s['over_limit'],s['fp16']['rounded_rgb8_changed']) for s in slots])
    assert len(drivers)==1 and all(sha(p)==hashes[k] for k,p in files.items())
    return dict(seed=SEED,extra_seed=17753,strength=3.,grouped=True,limit_rgb8=LIMIT,numpy=np.__version__,
                driver=drivers.pop(),compiler=subprocess.check_output(['glslangValidator','--version'],
                text=True).splitlines()[0],sha256=hashes,results=results)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        report = run(Path(tmp))
    (HERE/'evidence/parity_jointfit.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    if any(s['over_limit'] for r in report['results'].values()
           for k in ('slots','measured','independent_raw','disabled') for s in r[k]):
        sys.exit('Kanal hatası 0,0001 RGB8 sınırını aştı')
