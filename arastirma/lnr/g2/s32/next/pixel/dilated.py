"""Frozen, phase-preserving wider support as a causal diagnostic. No spatial averaging."""
import torch,numpy as np
from field import probe
from pnet import r,load,features,HERE,WORK
from challenge import weights
from pbank import tag,sha
from train import record

def centre(x,stride):
    # Fold phases into batch, evaluate each exactly once. Enough border to exclude padding.
    batch,side,_,channels=x.shape
    assert side%stride==0 and side//2>=30*stride+8
    n=side//stride
    phases=x.reshape(batch,n,stride,n,stride,channels).transpose(0,2,4,1,3,5).reshape(-1,n,n,channels)
    f=features(r.tensor(phases)).permute(0,2,3,1)
    f=f.reshape(batch,stride,stride,n,n,27).permute(0,3,1,4,2,5).reshape(batch,side,side,27)
    j=side//2-8
    return f[:,j:j+16,j:j+16].contiguous()

@torch.no_grad()
def run():
    torch.set_num_threads(1)
    models={k:load(weights(k)) for k in ('p07m','p17','p18')}
    results=[]
    for i in range(8):
        v,u=(np.indices((204,204),dtype='d')-101.5)/3.
        for kind in ('cue','decoy'):
            d=probe._render(probe.recipe('dev',i),u,v,kind)
            t=d['t'][:,94:110,94:110]
            row=dict(profile=probe.FAMILIES['dev'][i],kind=kind,signal='linear FP32',target=sha(t.tobytes()),
                input=sha(d['x'].tobytes()),target_change=float(abs(t[1]-t[0]).mean()),scores={})
            for stride in (1,2,3):
                f=centre(d['x'],stride)
                for key,m in models.items():
                    y=(f[...,:3]+m.parts(f)['delta']).clip(0,1).numpy()
                    row['scores'][key+'-'+str(stride)]=dict(error=float(abs((y[1]-y[0])-(t[1]-t[0])).mean()),
                            mae=float(abs(y-t).mean()),response=float(abs(y[1]-y[0]).mean()))
            results.append(row)
        print(i,flush=True)
    return dict(models={k:tag(weights(k)) for k in models},source=tag(HERE/'dilated.py'),dev=results)
if __name__=='__main__':record(WORK/'dilated.json',run())
