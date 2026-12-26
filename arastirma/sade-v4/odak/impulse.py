"""Restrict only the difference of two observations, not the final RGB chroma."""
from probe import data, stage, stats, differences, np, D, json
def run():
    x,p,q,idx,v,ids=data()
    ref=stats(stage.rgb8(v),ids)
    a=p-x;b=q-p
    curve=np.minimum(a*a/np.maximum(x,6/255.),.5*abs(a))
    reach=np.minimum(np.minimum(q,1-q),14/255.)
    rows=[]
    for cap in (1.5,3.,6.,12.):
        err=np.clip(a+.4*curve-b,-cap/255.,cap/255.)
        mean=err.mean(-1,keepdims=True)
        for k in (-.75,-.5,-.25,.25,.5,.75,1.):
            # Store all choices. 'k' multiplies only disagreement, not scene saturation.
            for g in (-.25,.0,.25,.5,.75,1.):
                for mu in (0.,.125,.25,.375,.5,.625):
                    u=mu*a+k*(err-mean)+g*mean
                    room=np.maximum(0.,np.where(u>0.,1.-q,q)-.60/255.)
                    y=q+np.sign(u)*np.minimum(abs(u),np.minimum(room,reach))
                    counts=differences(stats(stage.rgb8(y)[idx],ids),ref)
                    rows.append([cap,k,g,mu,*counts])
    print(sorted(rows,key=lambda r:sum(r[4:]))[:8])
    return rows
if __name__=='__main__':
    (D/'evidence/impulse.json').write_text(json.dumps(dict(columns=['cap','difference','mean','gain','hue_new','hue_worse','empty_new','empty_worse'],rows=run()),allow_nan=False)+'\n')
