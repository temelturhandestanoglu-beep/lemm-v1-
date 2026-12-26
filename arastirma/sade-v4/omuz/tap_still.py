"""Same RGB target, tile masks and neighbours as the main run. Read neighbours before cropping."""
from still import st,sub,np,Path,D,json,sys,rms
import taps
def board(data):
    original=json.loads((D/'evidence/still.json').read_text())
    out={}
    for style in original:
        x,p,q,one,goal=st.read(data,style)
        v3=q+st.boost(x,p,q)
        a=p-x
        for i in range(4):
            u,v,b,w,t,z=[sub(f,i)for f in (x,p,q,one,goal,v3)]
            dark=u@np.array([.25,.50,.25])<=.105
            edge=np.max(abs(u-sub(.25*sum(st.model.star(x)),i)),-1)>=5/255.
            ns=[(sub(np.roll(x,k,j),i),sub(np.roll(a,k,j),i))for j in (0,1)for k in (1,-1)]
            rows=out[style+'/'+str(i)]={}
            for m,y in dict(V3=z,**taps.assess(u,v,b,ns)).items():
                e=255*(y-t)
                grad=e[:,:,1:]-e[:,:,:-1]
                col=e[...,[0,2]]-e[...,1:2]
                n=int(((e*e).mean((1,2,3))>((z-t)**2*255**2).mean((1,2,3))+1e-9).sum())
                r=rows[m]=dict(N3=rms(e),N1=rms(255*(y-w)),color=rms(col[dark]),dark=rms(e[dark]),edge=rms(e[dark&edge]),
                    horizontal=rms(grad[dark[:,:,1:]&dark[:,:,:-1]]),worse=n)
                if m in ('V3','glide'):
                    assert all(abs(vv-original[style][str(i)][m][k])<1.e-9 for k,vv in r.items())
        print(style,'passed',flush=True)
    return out
if __name__=='__main__':
    (D/'evidence/taps_still.json').write_text(json.dumps(board(Path(sys.argv[1])),allow_nan=False)+'\n')
