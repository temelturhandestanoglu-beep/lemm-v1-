import numpy as np
def restrict(raw,v3,step,z,flat,mode):
    """Withdraw proposals that erase or invert adjacent RGB/opponent edges.
    Recheck neighbours after each withdrawal. Return V3 if the guard does not settle.
    """
    base=v3.astype(np.int32)
    rgb=raw.astype(np.int32)
    step=step.copy()
    def chroma(c):
        return c[:,::2]-c[:,1:2]
    for _ in range(65):
        bad=np.zeros_like(z,bool)
        for a,b in ((np.s_[:,:-1],np.s_[:,1:]),(np.s_[:-1,:],np.s_[1:,:])):
            mask=np.any(step[a]!=step[b],axis=-1) & (np.abs(z[a]-z[b])<.02)
            if not mask.any():
                continue
            guide=rgb[a][mask]-rgb[b][mask]
            old=base[a][mask]-base[b][mask]
            new=old+step[a][mask]-step[b][mask]
            veto=np.zeros(len(old),bool)
            for u,v,r in [(old,new,guide),(chroma(old),chroma(new),chroma(guide))]:
                veto|=np.all(v==0,-1) & np.any(u!=0,-1)
                veto|=(u*v).sum(1)<0
                veto|=((v*r).sum(1)<0)&((u*r).sum(1)>=0)
                if mode>=1:
                    # Don't add a channel gradient in conflict with the raw edge.
                    veto|=((v*r<0)&(np.abs(v-r)>np.abs(u-r))).any(1)
                    veto|=((r==0)&(np.abs(v)>np.abs(u))).any(1)
                if mode>=2:
                    veto|=((v!=u)&(u==0)).any(1)
                if mode>=3:
                    veto|=((v!=u)&(np.abs(v-r)>np.abs(u-r))).any(1)
                if mode>=4:
                    veto|=((v!=u)&(np.abs(v)<=np.abs(u))).any(1)
            if flat:
                veto|=((old==0)&(guide==0)&(new!=0)).any(1)
            bad[a][mask]|=veto
            bad[b][mask]|=veto
        if not bad.any():
            return step
        step[bad]=0
    return np.zeros_like(step)



def run(root,challenge):
    from functools import partial
    import analyze as a
    from archive_scores import reduce_row
    import motion_only,second

    meta,clips=a.check_pair(root/'silver',6 if challenge else 14)
    saved=a.scoring.wall,a.scoring.STRIPE
    if challenge:
        a.scoring.wall,a.scoring.STRIPE=second.wall,second.STRIPE
    try:
        planes=[a.sequence(True),a.sequence(False)]
        keys=['g2s','g2b']
        for k in keys:
            assert all(not (row['bound'] or row['used']) for row in meta['blocks'][k]['guide'])
        control=[clips[k] for k in keys]
        for mode in range(5):
            name='motion_noz' if not mode else f'gate{mode}_noz'
            def render(_,inputs,base,_other):
                raw,flow=inputs[:2]
                if not mode:
                    return motion_only.repair(raw,base,flow)
                return motion_only.repair(raw,base,flow,partial(restrict,mode=mode))
            data=a.measure(name,planes,control,[None,None],method_fn=render)
            yield {'scene':'cool-2' if challenge else 'warm-1',
                   **reduce_row('silver','2',name,data)}
    finally:
        a.scoring.wall,a.scoring.STRIPE=saved


if __name__=='__main__':
    from pathlib import Path
    import argparse
    from archive_scores import csv_write
    parser=argparse.ArgumentParser()
    parser.add_argument('first',type=Path)
    parser.add_argument('second',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    csv_write(args.out,[*run(args.first,False),*run(args.second,True)])
