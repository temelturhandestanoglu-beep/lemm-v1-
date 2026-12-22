"""Build local reference captures from scratch. Does not change any setting."""
from collect import *
from alternating.scenes import PAIRED
from baselines import extrapolate
def main():
    torch.set_num_threads(4);torch.set_num_interop_threads(1);blocked.install(64)
    net=Masked(root/'dlssnr.bin')
    assert net.sha==SILVER
    for folder in ('local/test','local/paired','cache','twin','bol/live','bol/extra'):(root/folder).mkdir(exist_ok=True,parents=True)
    for k in range(20,30):
        obj,empty,mate=[inputs(k,z,10).local for z in ('obj','empty','twin')]
        a,b=reference(net,obj)
        u,v=reference(net,mate)
        x,y=reference(net,obj,1009)[1],reference(net,obj,2027)[1]
        info=dict(teacher=SILVER,mask_on=True,id=k,seeds=np.array([0,1009,2027]))
        save_private(root/f'local/test/{k}.npz',**obj,p1=a,p2=b,r1=x,r2=y,**info)
        s,t=reference(net,empty,1009)[1],reference(net,empty,2027)[1]
        if k in PAIRED:
            ea,eb=reference(net,empty)
            save_private(root/f'local/paired/{k}.npz',**empty,p1=ea,p2=eb,r1=s,r2=t,**info)
        else:save_private(root/f'cache/ref_paired_{k}.npz',**{'1009':s,'2027':t})
        def ex(c,p):return np.stack([extrapolate(m,n.clip(0,1))for m,n in zip(c['x'],p)])
        save_private(root/f'twin/{k}.npz',first=np.stack([a,u]),real=np.stack([b,v]),extra=np.stack([ex(obj,a),ex(mate,u)]))
        print(k,flush=True)
if __name__=='__main__': main()
