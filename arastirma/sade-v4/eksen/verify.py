"""Verify identities, frozen controls and complete runs independently from the product decision."""
from pathlib import Path
from statistics import mean
import json,sys,hashlib
import numpy as np
from series import groups
D=Path(__file__).resolve().parent
E=D/'evidence'
O=D.parent/'omuz'
sys.path.insert(0,str(O))
import filament
sys.path.pop(0)
names=['V3']+[n for _,gs in groups.values() for n in gs.split()]
def load(stem,base=E):
    r=json.loads((base/(stem+'.json')).read_text())
    json.dumps(r,allow_nan=False)
    return r
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def before(stem):return load(stem,O/'evidence')
def controls(a,b,ks,ms=('V3','glide')):
    for m in ms:
        i=names.index(m);j=ks.index(m)
        assert abs(a[i]-b[j])<1.e-9,(m,a[i],b[j])
def wires():
    for suite,size,points in [('filament',64,22),('transverse',256,5),('oblique',64,6)]:
        v=load(suite)
        assert v['names']==names and len(v['cases'])==size and not v['smoke']
        assert v['points_per_case']==points
        assert v['hash']['candidate']==sha(D/'axis.py')
        assert v['hash']['script']==sha((D if suite=='oblique' else O)/(suite+'.py'))
        for key,w in v['groups'].items():
            assert w==filament.summary([x for y,x in v['cases'].items() if y.startswith(key+'/')])
            assert w['n']==size//4
            for p in ('raw','fp16_rgb8'):
                for c in ('empty','hue'):
                    n=w[p][c]
                    if key.startswith('isolated'):
                        for i in [0,*range(4,len(names))]:assert n['step'][i]<1.e-10,(suite,c,p,i)
                        assert n['step'][1]>0
        if suite!='oblique':
            old=before(suite)
            for tag,row in v['cases'].items():
                for p in ('raw','fp16_rgb8'):
                    for mode,x in row[p].items():
                        for metric in ('step','peak_step','new_over1'):
                            controls(x[metric],old['cases'][tag][p][mode][metric],old['names'])
    p=load('toneprobe');t=load('terrain')
    assert p['names']==t['names']==names and len(t['groups'])==9
    assert p['hash']['candidate']==sha(D/'axis.py')
    for m in ('single','double'):
        for field in ('raw','fp16_rgb8'):
            r=p['groups'][m+'/all'][field]
            for event,size in [('hue',7008),('empty',14016)]:
                x=r[event]
                assert x['n']==size and x['changed'][0]==x['changed'][-1]==0
                if event=='hue':
                    assert not any(x['changed'][-4:])
                    assert x['changed'][names.index('reserve')]>0
                assert x['changed'][1]>0
            for k in ('hue','empty'):
                full=t['groups']['0/'+('1'if m=='single'else '2')][field][k]
                assert full['changed']==r[k]['changed']
    for rec in t['groups'].values():
        assert rec['fp16_rgb8']['hue']['changed'][0]==0
        assert not any(rec['fp16_rgb8']['hue']['changed'][-4:])
    assert t['groups']['32/2']['fp16_rgb8']['empty']['new_over1'][-1]>0
    assert load('solo')['blank_comparisons']==126144
    print('All three directions, flat and textured controls checked')
def cpu():
    z=load('tiles');old=before('still')
    assert len(z)==3
    for label,rows in z.items():
        assert len(rows)==4
        for i,vals in rows.items():
            assert set(vals)==set(names+['second'])
            for m in ('V3','glide'):
                for key,val in vals[m].items():assert abs(val-old[label][i][m][key])<1.e-9
            for m in names:
                v=vals[m]
                assert v['count']==32*108*108 and v['worse']<=32 and v['dark_count']>0
    u=load('joint')
    unit=[np.array(g)/n for g,n in zip(u['gram'],u['observations'],strict=True)]
    k=unit[0]+(unit[1]+unit[2])/2
    np.testing.assert_array_equal(np.rint(np.linalg.solve(k[:6,:6],k[:6,6])*64),[0,0,-2,-3,1,1])
    h=load('fit')
    np.testing.assert_allclose(np.linalg.solve(h['gram'],h['targets']),h['fit'])
    for r in load('boundary').values():
        assert set(r)==set(names[1:])
        assert all(a['n']==41472 for a in r.values())
    for rec in load('phase').values():
        for m in names[1:]:assert rec[m]['changed']==0
    assert load('phase')['wide']['unguarded']['changed']==2624
    rails=load('rails')
    assert rails['sweeps']==37 and rails['levels']==256
    assert rails['summary']['grey']['guarded']['backsteps']==1
    assert all(n in rails['summary']['grey'] for n in names[1:])
    for lab,n in [('exposure',96),('transitions',36),('spectrum',160)]:
        a=load(lab);b=before(lab)
        assert a['names']==names
        if lab=='transitions':
            assert a['counts']['pairs']==n==sum(map(len,a['cases'].values()))
        else:assert a['n']==n
        def check(x,y):
            if isinstance(x,dict):
                for m,v in x.items():check(v,y[m])
            elif isinstance(x,list) and len(x)==len(names):controls(x,y,b['names'])
        check(a['mean'],b['mean'])
    print('Regression coefficients, colour ramps, clipping and controls checked')
def endurance():
    for lab,n in [('noise',1440),('colour_stress',1824),('realtex',6720),('flicker',1584)]:
        a=load(lab);b=before(lab)
        assert a['names']==names and a['counts']['steps']==n
        if lab=='realtex':assert a['coords']==b['coords'] and a['inputs']==b['inputs']
        for key,z in a['mean'].items():
            u=b['mean'][key]
            if lab in ('flicker','colour_stress'):
                v=next(iter(z));z,u=z[v],u[v]
            for col in ('level','away','rounded_away','step','last'):
                controls(z[col],u[col],b['names'])
            if key in ('hold','integer','integer_xy','neutral','static_rgb'):assert max(z['step'])<1e-9
    a=load('continuous');b=before('continuous')
    assert a['methods']==names and a['length']==4096 and len(a['results'])==4
    for k,v in a['mean'].items():
        controls(v,b['mean'][k],b['methods'])
        for i,z in enumerate(v):assert abs(z-mean(t[k]['rms'][i]for t in a['results'].values()))<1e-10
    print('Long streams, five textures, movement and noise checked')
def shader():
    cost=load('cost')
    assert list(cost)==[n.lower()for n in names]
    for key,r in cost.items():
        for setting in ('base','perf'):
            for f in ('image_reads','image_writes','barriers'):assert r[setting][f]==cost['v3'][setting][f]
        if key!='v3':
            for mode in ('clean','fault'):
                assert r[mode+'_checked']
                p=D/'static'/(key+'_'+mode)/'shadercheck.json'
                if p.exists():
                    q=json.loads(p.read_text())
                    assert not q['failures']
                    if mode=='clean':assert q['sources']['candidate']['input_sha']==r['source']
    print('Shader metadata and resource counts checked')
def vulkan():
    import replay
    z,w=replay.compute()
    assert replay.malformed()==16
    for key,data in [('scores',z),('moves',w)]:
        if (E/(key+'.json')).exists():assert load(key)==json.loads(json.dumps(data))
    print('Vulkan controls and 16 corrupt fixtures checked')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Python asserts must be enabled')
    for f in (wires,cpu,endurance,shader,vulkan):
        if len(sys.argv)==1 or f.__name__ in sys.argv[1:]:f()
