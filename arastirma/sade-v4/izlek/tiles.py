"""Evaluate the pre-existing held-out tile groups using the new equations."""
import sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
import axis
sys.path.insert(0,str(D.parent/'omuz'))
import still
from still import st,sub,np,rms,around
pic=axis.pic
def trial(folder,style):
    x,p,q,n1,n3=st.read(folder,style)
    comp=q+st.boost(x,p,q)
    second=axis.support(x)
    n,m=around(p-x),around(x)
    previous=json.loads((D.parent/'omuz/evidence/still.json').read_text())[style]
    out={}
    for i in [3,2,1,0]:
        a,b,c,one,three,z,avg,ref=[sub(h,i) for h in (x,p,q,n1,n3,n,m,comp)]
        rows=out[str(i)]={}
        dark=a@np.array([.25,.50,.25])<=.105
        edge=np.max(abs(a-sub(.25*sum(st.model.star(x)),i)),-1)>=5/255.
        e0=(((ref-three)*255.)**2).mean((1,2,3))
        for name,y in dict(V3=ref,second=c,**pic(a,b,c,z,avg,second=sub(np.broadcast_to(second,x.shape),i)[...,:1])).items():
            assert np.isfinite(y).all() and y.min()>=-1e-12 and y.max()<=1.+1.e-12
            e=(y-three)*255.
            col=e[...,[0,2]]-e[...,1:2]
            grad=e[:,:,1:]-e[:,:,:-1]
            new=((y<=1.e-10)|(y>=1.-1.e-10))&((ref>1.e-10)&(ref<1.-1.e-10))
            prev=(y-ref)*255.
            row=rows[name]=dict(N3=rms(e),N1=rms(255.*(y-one)),dark=rms(e[dark]),color=rms(col[dark]),
                fullcolor=rms(col),edge=rms(e[dark&edge]),horizontal=rms(grad[dark[:,:,1:]&dark[:,:,:-1]]),
                worse=int(((e*e).mean((1,2,3))>e0+1e-9).sum()),clip=int(new.sum()),
                clip8=int((((np.rint(255*y)==0)|(np.rint(255*y)==255))&(np.rint(ref*255)>0)&(np.rint(ref*255)<255)).sum()),
                diff_max=float(np.max(abs(prev))),count=int(dark.size),dark_count=int(dark.sum()))
            if name=='V3':
                for k in ('N3','N1','dark','color','edge','horizontal','count','dark_count'):
                    assert abs(previous[str(i)][name][k]-row[k])<1.e-10,(k,row[k])
        print(style,i,*[f'{m}={v["N3"]:.4f}'for m,v in rows.items()],flush=True)
    return out

stats={s:trial(Path(sys.argv[1]),s)for s in ('standard','natural','cinematic')}
old=json.loads((D.parent/'eksen/evidence/tiles.json').read_text())
for style,groups in stats.items():
    for i,rows in groups.items():
        for m in ('V3','shield'):
            for k,v in rows[m].items():assert abs(old[style][i][m][k]-v)<1e-9,(style,i,m,k)
(D/'evidence/tiles.json').write_text(json.dumps(stats,allow_nan=False,indent=1)+'\n')
