"""Frozen display-only experiment. No truth masks, future samples or depth."""
import numpy as np

def address(m):
    h,w = m.shape[:2]
    y,x = np.mgrid[:h,:w]
    u,v = np.rint(m).astype('i').transpose(2,0,1)
    x,y = x+u,y+v
    ok = (x>=0)&(x<w)&(y>=0)&(y<h)
    return np.clip(y,0,h-1),np.clip(x,0,w-1),ok

def detect(x,mv):
    """Two current pixels compete for a previous pixel. Mark the worse match."""
    hit = np.zeros(x.shape[:3],bool)
    for t in range(1,len(x)):
        y,u,ok = address(mv[t])
        err = np.max(abs(x[t]-x[t-1,y,u]),axis=-1)
        best = np.full(err.shape,np.inf,'f')
        np.minimum.at(best,(y[ok],u[ok]),err[ok])
        hit[t] = ok & (err>best[y,u]+8/255)
    return hit

def track(hit,mv):
    """Each new disocclusion starts a fresh age, transported by current motion."""
    age = np.zeros(hit.shape,'u1')
    for t in range(1,len(hit)):
        y,x,valid = address(mv[t])
        a = age[t-1,y,x]
        age[t] = np.where(hit[t],1,np.where(valid & (a>0) & (a<8),a+1,0))
    return age

def local_style(x,mv,sade,age):
    """Estimate a colour correction, never transplant the neighbour's source RGB."""
    out = sade.copy()
    for t in range(1,len(x)):
        y,u = np.nonzero((age[t]>0)&(age[t]<=2))
        if not len(y):continue
        h,w = age.shape[1:]
        s = sade[t]-x[t]
        value = np.zeros((len(y),3),'f')
        mass = np.zeros(len(y),'f')
        for r in (4,12,24,40):
            for dx,dy in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(-1,-1),(1,-1),(-1,1)):
                j,i = y+r*dy,u+r*dx
                valid = (i>=0)&(i<w)&(j>=0)&(j<h)
                j,i = np.clip(j,0,h-1),np.clip(i,0,w-1)
                valid &= (age[t,j,i]==0) & (abs(mv[t,j,i]-mv[t,y,u]).max(-1)<1)
                d = abs(x[t,j,i]-x[t,y,u]).max(-1)
                weight = valid*np.maximum(1-d/(48/255),0)**2
                value += weight[:,None]*s[j,i]
                mass += weight
        # One self sample. Fade over the first two transported frames.
        a = np.where(age[t,y,u]==1,.75,.375).astype('f')
        delta = (value-mass[:,None]*s[y,u])/(mass[:,None]+1)
        out[t,y,u] = np.clip(sade[t,y,u]+a[:,None]*delta,0,1)
    return out.astype('f2').astype('f')

def candidates(x,mv,sade,regional,age):
    active = (age>0)[...,None]
    # Two diagnostic controls plus the single predeclared candidate.
    return {'Kapili':np.where(active,regional,sade),
            'Kisa':np.where((age==1)[...,None],regional,sade),
            'Komsu':local_style(x,mv,sade,age)}
