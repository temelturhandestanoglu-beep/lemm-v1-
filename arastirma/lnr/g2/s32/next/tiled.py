"""LNG3 v13 exact tiled inference. Only the full-frame meter may be shared."""
import torch,numpy as np
from game.proof import codes,floats
from temporal.frame_study import cases
import radiance as r
from train import digest,record

@torch.no_grad()
def tiled(m,x,step=63,pad=31):
    if m.version not in (13,14) or pad<30 or step<1:raise ValueError('radius or model')
    if x.ndim!=4 or x.shape[-1]!=3 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:
        raise ValueError('linear NHWC')
    a=r.tensor(x)
    w=m.weight(a)
    h,b=x.shape[1:3]
    ans=torch.empty_like(a)
    for i in range(0,h,step):
        for j in range(0,b,step):
            top,left=max(0,i-pad),max(0,j-pad)
            end,right=min(h,i+step),min(b,j+step)
            area=a[:,:,top:end+pad,left:right+pad]
            y=area+m.layers(area,gate=w)[-1]
            ans[:,:,i:end,j:right]=y[:,:,i-top:end-top,j-left:right-left]
    return ans.permute(0,2,3,1).numpy()

@torch.no_grad()
def compare(model):
    net=r.load(model)
    rows=[]
    for name,pic in cases():
        for signal,x in [('fp32',pic),('srgb8',floats(codes(pic)))]:
            ref=r.pre(net,x[None])[1]
            a=tiled(net,x[None])
            e=abs(a-ref)
            c=np.abs(codes(a.clip(0,1)).astype(int)-codes(ref.clip(0,1)))
            rows.append(dict(name=name,signal=signal,max=float(e.max()),p99=float(np.percentile(e,99)),
                             rgb8=int(c.max()),pixels=int(e.size//3)))
    return dict(model=digest(model.read_bytes()),tile=63,pad=31,rows=rows,
                passed=all(v['max']<=5e-5 and v['p99']<=1e-5 and v['rgb8']<=1 for v in rows))
if __name__=='__main__':
    record(r.WORK/'r32-tile.json',compare(r.HERE/'models/r32.lnr'))
