"""Isolate the display correction under a one-code impulse. Hold V3 and the other pass fixed."""
import sys,json
from pathlib import Path
from candidates import old,m,mix,pieces,np
D=Path(__file__).resolve().parent
def run(path,style):
    x,a,b,*_=old.st.read(path,style)
    # Deterministic grid in the interior. Four disjoint neighbours per centre.
    y,c=np.meshgrid(np.arange(6,954,6),np.arange(6,1914,6),indexing='ij')
    y,c=y.ravel(),c.ravel()
    y2=np.r_[y,y-1,y+1,y,y]
    c2=np.r_[c,c,c,c-1,c+1]
    assert len(np.unique(y2*1920+c2))==len(y2)
    clean=x[y2,c2]
    nx=[v[y2,c2] for v in m.star(x)]
    p,q=a-x,b-a
    light=x[y,c]@np.array([.25,.5,.25])
    sessions={}
    def values(A,B):
        # Rebuild the full neighbour means with the perturbed contribution.
        sa,n,sb,z=mix.parts(A,B)
        bal,extra=pieces(clean,*[v[y2,c2] for v in (sa,n,sb,z)],[v[y2,c2] for v in m.star(sb)],nx)
        return dict(balance=bal,**extra)
    zero=values(p,q)
    for j,label in enumerate(['A','B']):
        peaks=[]
        for sign in (-1,1):
            values0=[p,q]
            changed=values0[j].copy()
            changed[y,c]+=sign/255.
            values0[j]=changed
            cur=values(*values0)
            peaks.append({k:np.max(abs((v-zero[k])*255.),axis=-1).reshape(5,-1) for k,v in cur.items()})
        out={}
        for k in cur:
            vals=np.maximum(peaks[0][k],peaks[1][k])
            assert vals.max()<=4.+1e-10
            out[k]={}
            for mask,name in [(light<=.105,'dark'),(light>=.24,'bright'),(np.ones_like(light,dtype=bool),'all')]:
                section=out[k][name]={}
                for zone,z in [('center',vals[0,mask]),('near',vals[1:,mask].max(0))]:
                    section[zone]={'n':len(z),'rms':float(np.mean(z*z)**.5),'max':float(z.max()),
                          'p99':float(np.percentile(z,99)),'over1':int((z>1.+1e-9).sum())}
        sessions[label]=out
    print(style,len(y),flush=True)
    return sessions
if __name__=='__main__':
    data={s:run(Path(sys.argv[1]),s) for s in ('standard','natural','cinematic')}
    (D/'evidence/sensitivity.json').write_text(json.dumps(data,allow_nan=False)+'\n')
