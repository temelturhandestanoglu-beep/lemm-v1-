"""Numerical parity, causality and local layer interventions for registered LNG2-2 models."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile

import numpy as np
import torch

if __package__:
    from . import identity
else:
    import identity

ROOT = identity.ROOT
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import spatial
import vk_check

CPU = ROOT/'.work/build/g2cpu'
VK = ROOT/'.work/build/runtime/vk/g2vk'
LIMITS = ROOT/'configs/thresholds.json'
SEED = 2027
VARIANTS = ('full', 'first', 'second', 'center', 'zero')
NAMES = ('first','second','delta','preclip','y')


def decode8(value):
    x = value.astype(np.float64)/255
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4).astype('<f4')


def encode8(linear):
    a = np.clip(linear.astype(np.float64),0,1)
    return np.rint(255*np.where(a<=.0031308,12.92*a,1.055*a**(1/2.4)-.055)).astype('u1')


def codes(left, right):
    error = np.abs(encode8(left).astype('i2')-encode8(right).astype('i2'))
    return dict(n=int(error.size), p99=float(np.quantile(error,.99)), max=int(error.max()),
                over=int((error>1).sum()), passed=bool(error.max()<=1))


def sequences():
    rng = np.random.default_rng(SEED)
    a = rng.integers(0,256,(1201,3,5,3),dtype='u1')
    a[1::4] //= 8
    a[::50] = a[0].copy()
    b = a.copy()
    b[601:] = 255-b[601:]
    b[::50] = a[0]
    return decode8(a),decode8(b)


def causality(a, b):
    rows = {}
    for name, x, y in zip(NAMES,a,b,strict=True):
        if x.shape!=y.shape or len(x)!=1201:
            raise ValueError('Unexpected temporal probe')
        ref = x[0]
        rows[name] = dict(prefix=float(np.max(np.abs(x[:601]-y[:601]))),
                          history=float(max(np.max(np.abs(z[::50]-ref)) for z in (x,y))),
                          last=float(np.max(np.abs(y[-1]-ref))))
    return dict(passed=all(v==0 for row in rows.values() for v in row.values()), layers=rows)


def include_raw(parts, x):
    first,second,delta,y = parts
    preclip = x+delta
    if not np.array_equal(np.clip(preclip,0,1),y):
        raise ValueError('Output does not equal clamp(X + delta)')
    return first,second,delta,preclip,y


def torch_parts(net, x):
    a,b,delta = [t.permute(0,2,3,1).numpy() for t in net.layers(spatial.tensor(x))]
    return include_raw((a,b,delta,(x+delta).clip(0,1)),x)


def read_parts(path, model_id, width, x, method):
    if method=='cpu':
        buf,_=vk_check.run(CPU,path,x,'layers')
    else:
        buf,stats=vk_check.run(VK,path,x,'layers',method)
        if (stats['model_id']!=model_id or stats['version']!=2 or stats['precision']!=method
                or stats['live_alloc_bytes']!=0 or len(stats['frames'])!=len(x)):
            raise ValueError('Vulkan model, precision, playback or memory mismatch')
    return include_raw(vk_check.unpack(buf,x,width),x)


def evaluate(path, x, limits, vk):
    data=path.read_bytes()
    net=spatial.decode(data)
    if spatial.encode(net)!=data:
        raise ValueError('Re-export changed parameters')
    methods=('cpu','fp32','fp16') if vk else ('cpu',)
    model_id=int.from_bytes(data[16:20],'little')
    values={'torch':torch_parts(net,x)}
    for method in methods:
        values[method]=read_parts(path,model_id,net.w,x,method)
    pairs=[('torch','cpu','fp32')]
    if vk:
        pairs += [('cpu','fp32','fp32'),('cpu','fp16','fp16'),('fp32','fp16','fp16')]
    record=dict(model=identity.digest(data), input=identity.digest(x.tobytes()), shape=list(x.shape),
                pairs={}, fp32=True, fp16=True if vk else None, codes32=True, codes16=True if vk else None)
    for u,v,precision in pairs:
        errors=vk_check.errors(values[u],values[v],limits[precision],NAMES)
        rgb=codes(values[u][-1],values[v][-1])
        record['pairs'][u+'_'+v]=dict(layers=errors,srgb8=rgb)
        record[precision] &= all(item['passed'] for item in errors.values())
        record['codes'+precision[2:]] &= rgb['passed']
    return values,record


@torch.no_grad()
def ablate(data, variant):
    if variant not in VARIANTS:
        raise ValueError('Unknown intervention')
    net=spatial.decode(data)
    for layer,key in ((net.first,'first'),(net.second,'second')):
        if variant not in ('full','zero',key):
            center=layer.weight[:,:,1,1].clone()
            layer.weight.zero_()
            layer.weight[:,:,1,1].copy_(center)
    if variant=='zero':
        net.head.weight.zero_()
        net.head.bias.zero_()
    return spatial.encode(net)


def cards():
    # Rows 1..4 change just one sample at offsets 0,1,2,3.
    y,x=np.indices((13,17))
    neutral=np.full((13,17,3),96,dtype='u1')
    series=[neutral]
    for i in range(4):
        card=neutral.copy()
        card[6,8+i]=[249,17,107]
        series.append(card)
    ramp=np.where((x+y%3)>=9,231,36)
    series.append(np.repeat(ramp[...,None],3,axis=-1))
    series.append(np.stack([x*14,20+(x+y)%2*177,7+y*9],-1))
    series.append(np.random.default_rng(SEED).integers(0,256,(13,17,3),dtype='u1'))
    return decode8(np.asarray(series,dtype='u1'))


def summary(values):
    return dict(mean=float(np.mean(values)),mae=float(np.mean(np.abs(values))),
                max=float(np.max(np.abs(values))))


def contributions(values):
    a,b,c,d=(values[k].astype('d') for k in ('center','first','second','full'))
    first=.5*((b-a)+(d-c))
    second=.5*((c-a)+(d-b))
    if np.max(np.abs(a+first+second-d))>1e-9:
        raise ValueError('Layer decomposition mismatch')
    return dict(first=summary(first),second=summary(second),interaction=summary(d-b-c+a),
                total_spatial=summary(d-a))


def perturb(data, x, limits, vk):
    all_values={}
    rows={}
    with tempfile.TemporaryDirectory(prefix='lnr-ablate-') as private:
        for variant in VARIANTS:
            path=Path(private)/(variant+'.g2')
            path.write_bytes(ablate(data,variant))
            parts,rows[variant]=evaluate(path,x,limits,vk)
            for kind,values in parts.items():
                all_values.setdefault(kind,{})[variant]=values[-2].copy()
    diagnostics={}
    for kind,values in all_values.items():
        item=dict(effects={},support={},contributions=contributions(values),passed=True)
        for variant,y in values.items():
            item['effects'][variant]=dict(vs_full=summary(y-values['full']),vs_x=summary(y-x))
            response=np.max(np.abs(y[1:5,6,8]-y[0,6,8]),axis=-1)
            support={'center':0,'first':1,'second':1,'full':2,'zero':0}[variant]
            item['support'][variant]=response.astype(float).tolist()
            item['passed'] &= bool(np.all(response[support+1:]==0))
        item['passed'] &= bool(np.array_equal(values['zero'],x))
        diagnostics[kind]=item
    return dict(rows=rows, diagnostics=diagnostics)


def original_probes(path, limits, vk):
    if vk:
        return vk_check.verify(path,CPU,VK)
    net=spatial.decode(path.read_bytes())
    key=int.from_bytes(path.read_bytes()[16:20],'little')
    rows=[]
    for x in vk_check.probes():
        expected=torch_parts(net,x)
        actual=read_parts(path,key,net.w,x,'cpu')
        rows.append(dict(shape=list(x.shape),input_sha256=identity.digest(x.tobytes()),
                         pairs={'torch_cpu':vk_check.errors(expected,actual,limits['fp32'],NAMES)}))
    passed=all(v['passed'] for r in rows for v in r['pairs']['torch_cpu'].values())
    return dict(passed=passed,rows=rows,sha256=identity.sha(path),width=net.w)


@torch.no_grad()
def run(name,vk=True):
    """Return a JSON-compatible record, without logs, clocks or performance acceptance."""
    spec,path=identity.candidate(name)
    source=path.read_bytes()
    if identity.digest(source)!=spec['sha256'] or identity.parse(source)['format']!='LNG2-2':
        raise ValueError('Unexpected candidate')
    limits={k:identity.read(LIMITS)[k] for k in ('fp32','fp16')}
    if limits!={'fp32':{'p99':1e-5,'max':5e-5},'fp16':{'p99':.002,'max':.008}}:
        raise ValueError('Unexpected tolerances')
    saved=torch.get_num_threads()
    torch.set_num_threads(1)
    try:
        with torch.random.fork_rng(devices=[]):
            base=original_probes(path,limits,vk)
            if base['sha256']!=spec['sha256'] or base['width']!=spec['width']:
                raise ValueError('Wrong file used')
            a,b=sequences()
            first,one=evaluate(path,a,limits,vk)
            second,two=evaluate(path,b,limits,vk)
            temporal={k:causality(first[k],second[k]) for k in first}
            interventions=perturb(source,cards(),limits,vk)
    finally:
        torch.set_num_threads(saved)
    if path.read_bytes()!=source or identity.candidate(name)[0]!=spec:
        raise ValueError('Candidate changed during verification')
    entries=[one,two,*interventions['rows'].values()]
    decisions={k:all(v[k] for v in entries) if vk or k.endswith('32') else None
               for k in ('fp32','fp16','codes32','codes16')}
    for row in base['rows']:
        for label,pair in row['pairs'].items():
            key='fp16' if 'fp16' in label else 'fp32'
            decisions[key] &= all(v['passed'] for v in pair.values())
        decisions['fp32'] &= row.get('other_stripe_identical',True)
    decisions['causality']=all(v['passed'] for v in temporal.values())
    decisions['support']=all(v['passed'] for v in interventions['diagnostics'].values())
    source_files=[ROOT/f for f in ['runtime/model.h','runtime/cpu.cpp','vk_check.py','spatial.py']]
    if vk:
        source_files.extend(sorted((ROOT/'runtime/vk').glob('*')))
    return dict(candidate=spec,seed=SEED,limits=limits,roundtrip=True,vulkan=vk,
                binaries=dict(cpu=identity.sha(CPU),vulkan=identity.sha(VK) if vk else None),
                implementation=identity.sha(__file__),torch=torch.__version__,
                source={str(p.relative_to(ROOT)):identity.sha(p) for p in source_files if p.is_file()},
                base=base,sequence=[one,two],causality=temporal,ablation=interventions,
                decisions=decisions,passed=all(v is not False for v in decisions.values()))
