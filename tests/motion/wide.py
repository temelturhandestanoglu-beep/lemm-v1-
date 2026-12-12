"""Native-resolution geometry test. Ground truth is analytic, never supplied to F5."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transitions import compare
from measure import render

def plane(w, h, angles, seed):
    # Rotate a pinhole camera around its optical centre with a moving textured panel.
    rng = np.random.default_rng(seed)
    f = np.float32(.72*w)
    y,x = np.indices((h,w),dtype="f")
    xx,yy = (x-w*.5)/f, (y-h*.5)/f
    def projection(a):
        co,si = np.float32(np.cos(a)), np.float32(np.sin(a))
        inv = f/(co-si*xx)
        return (co*xx+si)*inv+w*.5, yy*inv+h*.5
    def lookup(texture,u,v):
        i,j = np.floor(u).astype('i'),np.floor(v).astype('i')
        a,b = u-i.astype('f'),v-j.astype('f')
        nh,nw = texture.shape
        return ((1-a)*texture[j%nh,i%nw]+a*texture[j%nh,(i+1)%nw])*(1-b)+(
            (1-a)*texture[(j+1)%nh,i%nw]+a*texture[(j+1)%nh,(i+1)%nw])*b
    def make():
        return rng.integers(0,256,(h,w),dtype="u1")
    near,coarse,fine = make(),make(),make()
    frames,truth=[],[]
    for t,angle in enumerate(np.deg2rad(angles)):
        u,v = projection(angle)
        back = .5*lookup(coarse,u/9,v/9)+.5*lookup(fine,u/2,v/2)
        offset = (t-3)*int(.016*w)
        local = x-offset
        mask = (y>h*.24)&(y<h*.87)&(((local>w*.31)&(local<w*.51))|
                   ((local>w*.55)&(local<w*.56))|((local>w*.61)&(local<w*.615)))
        frame = np.where(mask,lookup(near,local/2,y/2),back)
        frames.append(np.rint(frame).astype("u1"))
        if t:
            u,v = projection(angle-old_angle)
            u = np.where(mask,local+old_offset,u)
            v = np.where(mask,y,v)
            gt = np.stack([u-x,v-y],-1).astype("f")
            inside = (u>=0)&(v>=0)&(u<w-1)&(v<h-1)
            i,j = u.astype(int).clip(0,w-2), v.astype(int).clip(0,h-2)
            visible = inside & (mask==old_mask[j,i])
            for a,b in ((0,1),(1,0),(1,1)):
                visible &= mask| (old_mask[j+b,i+a]==mask)
            truth.append((gt,visible,mask.astype("u1")*8))
        old_angle,old_mask,old_offset=angle,mask,offset
    return frames,truth

if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        results=[]
        for w,h,angles in [(1280,720,[0,1,3,6,10,13,13,10,6,3,1,0]),
                           (2560,1440,[-4,-2,0,2,4,3,1,-2])]:
            frames,truth = plane(w,h,angles,w)
            pairs = list(render(Path(tmp),frames,True))
            if len(sys.argv)>2 and h==720:
                # Synthetic input only. Preserve the raw field even when an acceptance criterion fails.
                np.savez_compressed(sys.argv[2],frames=frames,flow=np.array([p[0] for p in pairs],"<f2"),
                                    changed=np.array([np.any(p[0]!=p[1],axis=-1) for p in pairs]))
            results.append(compare(str(h)+"p",pairs,truth,frames))
            del pairs
            del frames,truth
    for r in results:
        assert r[4] > 0 and r[5] == 0
        assert (r[11:] == 0).all()
        assert r[6] >= r[7] and r[9] >= r[10]
