"""Offline only. Evaluate hypotheses on F5's *unmodified* field. No geometry is available to the estimators."""
import numpy as np


def length(v):
    return np.sqrt(np.sum(v*v, axis=-1))


def sample(image, q):
    h, w = image.shape
    u, v = q[...,0].clip(0, w-1.001), q[...,1].clip(0, h-1.001)
    x, y = u.astype(int), v.astype(int)
    a, b = u-x, v-y
    return ((image[y,x]*(1-a) + image[y,x+1]*a)*(1-b)
            + (image[y+1,x]*(1-a) + image[y+1,x+1]*a)*b)


def camera(base, coords):
    # Robust quadratic flow fit on the interior, rejected on weak global support.
    h, w = base.shape[:2]
    sample_grid = np.s_[12:-12:16,12:-12:16]
    x, y = coords[:,:,0]/w-.5, coords[:,:,1]/h-.5
    design = np.stack([np.ones_like(x),x,y,x*x,x*y,y*y],-1).astype("d")
    a = design[sample_grid].reshape(-1,6)
    target = base[sample_grid].reshape(-1,2)
    centre = np.median(target, axis=0)
    if length(centre)<2:
        return base
    residual = length(target-centre)
    for scale in (12,6,3,1.5,1):
        weight = 1/(1+(residual/scale)**2)
        z = a.T*weight
        solution = np.linalg.solve(z@a+1e-6*np.eye(6),z@target)
        residual = length(a@solution-target)
    if np.mean(residual<1.6)<.6:
        return base
    return (design@solution).astype("f")


def alternatives(cur, prev, base):
    # Opposite sides of a mixed edge, a robust camera model, and a local consensus.
    h,w = cur.shape
    p = np.indices((h,w))[::-1].transpose(1,2,0).astype("f")
    cur, prev = cur.astype("f")/255, prev.astype("f")/255
    interior = (p[:,:,0]>=9)&(p[:,:,0]<w-9)&(p[:,:,1]>=9)&(p[:,:,1]<h-9)
    def valid(flow):
        q = p+flow
        return (q[:,:,0]>=3)&(q[:,:,0]<w-4)&(q[:,:,1]>=3)&(q[:,:,1]<h-4)
    original = np.abs(sample(prev,p+base)-cur)
    allow = interior & valid(base) & (original>.05) & (np.abs(cur-prev)>.035)

    def offset(dx,dy):
        return np.roll(base,(-dy,-dx),(0,1))

    def propose(goal, select, axis=None, strict=False):
        delta = length(goal-base)
        y,x = np.nonzero(allow & select & valid(goal) & (delta>.65) & (delta<w*.18))
        output = base.copy()
        if not len(x):
            return output
        u = p[y,x]
        a,b = base[y,x],goal[y,x]
        if axis is None:
            taps = [(0,0),(2,0),(-2,0),(0,2),(0,-2)]
        else:
            i,j = axis[0][y,x],axis[1][y,x]
            taps = [(0,0),(i,j),(2*i,2*j),(i+j,j+i),(i-j,j-i)]
        def residuals(flow):
            errors = []
            for dx,dy in taps:
                off = np.stack([dx,dy],-1)
                errors.append(np.abs(sample(prev,u+flow+off)-cur[y+dy,x+dx]))
            return np.array(errors)
        before, target = residuals(a),residuals(b)
        ok = ((target[0]<.035)&(target.max(0)<.075)&(target.mean(0)<.032)
              &(target.mean(0)<before.mean(0)*.45)&(before.mean(0)>.045))
        step = (a + (b-a)*(.375/delta[y,x,None])).astype("e").astype("f")
        ok &= length(step-a)<.48
        if strict:
            tested = residuals(step)
            ok &= ((tested[0] < before[0]-.018) & (tested.mean(0) < before.mean(0)-.012)
                   & (target.max(0)<.06) & (target.mean(0)<.027))
        output[y[ok],x[ok]] = step[ok]
        return output

    goal = camera(base,p)
    yield "camera", propose(goal, np.ones_like(allow))

    neighbours = np.stack([offset(i,j) for i,j in ((0,6),(0,-6),(6,0),(-6,0),(4,4),(-4,-4),(-4,4),(4,-4))])
    med = np.median(neighbours, axis=0)
    support = (length(neighbours-med)<1.2).sum(0)
    yield "local", propose(med, support>=5)
    nearby = sum((length(offset(i,j)-med)<.8).astype(int) for i,j in ((0,3),(0,-3),(3,0),(-3,0)))
    yield "checked", propose(med, (support>=6)&(nearby>=3)&(length(med-base)>.85), strict=True)

    a,b,c,d = offset(3,0),offset(-3,0),offset(0,3),offset(0,-3)
    horizontal = length(a-b)>=length(c-d)
    pos = np.where(horizontal[...,None],a,c)
    neg = np.where(horizontal[...,None],b,d)
    pa, pb, spread = length(pos-base),length(neg-base),length(pos-neg)
    side = np.where(pa<pb,1,-1)
    dx,dy = horizontal*side,(~horizontal)*side
    goal = np.where((pa<pb)[...,None],pos,neg)
    accept = ((spread>=3)&(spread<64)&(pa+pb<spread+.3)
              &(np.minimum(pa,pb)>1)&(np.minimum(pa,pb)<spread*.45))
    y,x = np.indices((h,w))
    def neighbour(r):
        return base[(y+r*dy)%h,(x+r*dx)%w]
    accept &= ((length(neighbour(1)-goal)<.8*length(goal-base)) &
               (length(neighbour(-1)-base)>.45*length(goal-base)) &
               (length(neighbour(-4)-neighbour(-3))<.45)&(length(neighbour(4)-goal)<.55))
    yield "edge", propose(goal,accept,(dx,dy))


class Score:
    def __init__(self):
        self.metrics = np.zeros(11)
        self.history = None

    def add(self, base, alt, truth, visible, obj):
        assert np.isfinite(alt).all() and length(alt-base).max()<.48
        err0,err1 = base-truth,alt-truth
        ch = (alt!=base).any(-1)
        use = visible & ch
        a,b = length(err0[use]),length(err1[use])
        self.metrics[:7] += [use.sum(), (use & (obj==8)).sum(), a.sum(), b.sum(),
                             (b<a).sum(),(b>a).sum(),(ch & ~visible).sum()]
        if self.history is not None:
            prior0, prior1, valid = self.history
            h,w = visible.shape
            y,x = np.indices((h,w))
            qx = np.clip(np.rint(np.nan_to_num(x+truth[:,:,0])).astype(int),0,w-1)
            qy = np.clip(np.rint(np.nan_to_num(y+truth[:,:,1])).astype(int),0,h-1)
            common = visible & valid[qy,qx]
            j0 = length(err0-prior0[qy,qx])[common]
            j1 = length(err1-prior1[qy,qx])[common]
            self.metrics[7:] += [(j0>1).sum(),(j1>1).sum(),((j0<=1)&(j1>1)).sum(),(j1>j0+.2).sum()]
        self.history = err0,err1,visible


def compare(name, frames, truth, flows):
    scores = {}
    for t,(gt,vis,obj) in enumerate(truth,1):
        base = flows[t]
        for key, alt in alternatives(frames[t],frames[t-1],base):
            scores.setdefault(key,Score()).add(base,base if t==1 else alt,gt,vis,obj)
    for key,score in scores.items():
        print("CPU",name,key,"changed object sumEPE0 sumEPE1 better worse outside old1 new1 added1 worse0.2",
              *score.metrics.round(4))
    return scores
