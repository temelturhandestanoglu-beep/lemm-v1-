"""Select unresolved observation distances. No hidden intensities enter inference."""
import torch,numpy as np,json
from field import probe
from pnet import WORK,HERE,load,r,features
from pbank import tag,sha
from sealed import digest
from train import record
from integrity import must
from challenge import weights
from game.proof import codes,floats

def choose(points):
    if 1.0 not in points:return 1.0
    if 3.0 not in points:return 3.0
    grid=sorted(points)
    pairs=[(a,b) for a,b in zip(grid,grid[1:]) if b-a>.03125]
    if not pairs:return None
    a,b=max(pairs,key=lambda p:(p[1]-p[0])*(abs(points[p[1]]-points[p[0]])+.0001))
    return (a+b)/2

@torch.no_grad()
def measure(i,scale,nets):
    y,x=np.indices((88,88),dtype='d')-43.5
    target=np.s_[36:52,36:52]
    spec=probe.recipe('dev',i)
    rows={}
    for k in ('cue','decoy','hidden'):
        # Render the radiometry at the requested pitch, never resize a previous image.
        d=probe._render(spec,x/scale,y/scale,k)
        t=d['t'][:,36:52,36:52]
        for signal in ('fp32','srgb8'):
            a=d['x'] if signal=='fp32' else floats(codes(d['x']))
            q=features(r.tensor(a)).permute(0,2,3,1)
            result={}
            for label,m in nets.items():
                b=(a+m.parts(q)['delta'].numpy()).clip(0,1)
                if signal=='srgb8':b=floats(codes(b))
                delta=(b[1]-b[0])[target]
                goal=t[1]-t[0]
                result[label]=dict(error=float(abs(delta-goal).mean()),response=float(abs(delta).mean()),
                              peak=float(abs(delta).max()))
            zero=np.array_equal(a[0,6:82,6:82],a[1,6:82,6:82])
            if zero:must(all(v['peak']==0 for v in result.values()),'outside receptive field')
            rows[k+'-'+signal]=dict(results=result,identical_window=zero,input=sha(a.tobytes()),
                   target=sha(t.tobytes()),floor=float(abs(t[1]-t[0]).mean())*.5 if zero else 0.)
    return rows

def advance(one=False):
    torch.set_num_threads(1)
    root=WORK/'reach'
    root.mkdir(exist_ok=True,parents=True)
    names=['p07m','p17','p18']
    nets={k:load(weights(k)) for k in names}
    pins={k:tag(weights(k)) for k in names}
    ctx=dict(split='dev',models=pins,code=tag(HERE/'reach.py'),renderer=tag(HERE.parent/'field/probe.py'),
             engine=tag(HERE/'pnet.py'),method='adaptive physical pitch on emitter twins',device='CPU',
             precision=['fp32','srgb8'],trainable=[],frame=88,valid=16,seed=391)
    actions=[]
    for i in range(8):
        points={}
        while True:
            scale=choose(points)
            if scale is None:break
            recipe=dict(ctx,family=probe.FAMILIES['dev'][i],scale=scale)
            task=digest(recipe)
            p=root/(task+'.json')
            if (HERE/'reach'/p.name).exists():p=HERE/'reach'/p.name
            if p.exists():
                d=json.loads(p.read_bytes())
                must(d['recipe']==recipe and d['sha']==digest(d['rows']),'invalid response')
                rows=d['rows']
            else:
                rows=measure(i,scale,nets)
                record(p,dict(recipe=recipe,sha=digest(rows),rows=rows,accepted=False))
                actions.append(dict(task=task,profile=recipe['family'],scale=scale,
                   floor=rows['cue-fp32']['floor'],status='KALDI' if rows['cue-fp32']['floor']>.001 else 'BELİRSİZ'))
            points[scale]=rows['cue-fp32']['results']['p17']['error']
            if len(actions)>=(1 if one else 8):return actions
    return actions
