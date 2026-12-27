"""Read-only CPU diagnostic for common real shifts through binary16 and RGB8."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import runpy
from types import SimpleNamespace
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/integerlock.json"
U = 15*(1<<25)   # Units per code. Divisible by 2**25, 5, 4 and 24.
K = np.arange(-15,16,dtype=np.int64)
START = "fe78675138d240a3237ad6dd207160d4624d96c82b88f1084613b0300294f6a5"
BOUND = runpy.run_path(str(D/"rgbprojection.py"))["bounds"]


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def sources():
    return {p:digest((D/p).read_bytes()) for p in ("integerlock.py","test_nullprobe.py",
            "rgbprojection.py","../koruma/quiet/quiet.py")}


def isolated(name):
    keys = ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS")
    old = {k:os.environ.get(k) for k in keys}
    try:
        return SimpleNamespace(**runpy.run_path(str(D/name)))
    finally:
        for k,v in old.items():
            if v is None:
                os.environ.pop(k,None)
            else:
                os.environ[k] = v


def encode(q):
    return np.rint(np.asarray(q,dtype=np.float16).astype(np.float64)*255.).astype(np.int64)


def opp(q):
    return q[...,(0,2)]-q[...,1:2]


def cells():
    # All nonnegative halves through one inclusive. Their code-valued
    # significands are exact integers in U, including the subnormals.
    h = np.arange(0x3c01,dtype=np.uint16).view(np.float16).astype(float)
    z = (h*255.*U).astype(np.int64)
    i,r = np.divmod(z,U)
    byte = i+((2*r>U)|((2*r==U)&(i%2==1)))
    np.testing.assert_array_equal(byte,encode(h))
    j = 1+np.flatnonzero(np.diff(byte))
    np.testing.assert_array_equal(byte[j],np.arange(1,256))
    boundary = np.r_[0,(z[j-1]+z[j])//2,255*U]
    lower = np.r_[True,j%2==0]
    upper = np.r_[j%2==1,True]
    return boundary,lower,upper


EDGE,LC,HC = cells()


def real_intervals(q_codes):
    """Exact Fraction endpoints for any rational RGB in code units, including float ratios.
    Yield (stored integer displacement, left, right, includes_left, includes_right).
    """
    q = tuple(map(Fraction,q_codes))
    if len(q)!=3 or min(q)<0 or max(q)>255:
        raise ValueError("Three channels in [0,255] required")
    base = []
    low,high = Fraction(-14),Fraction(14)
    for a in q:
        cap = min(Fraction(14),a,255-a)
        low = max(low,-cap,min(0,Fraction(3,5)-a))
        high = min(high,cap,max(0,Fraction(1272,5)-a))
        base.append(next(i for i in range(256)
                         if a*U<int(EDGE[i+1]) or (a*U==int(EDGE[i+1]) and HC[i])))
    for k in map(int,K):
        if min(base)+k<0 or max(base)+k>255:
            continue
        lo,hi = [(low,True)],[(high,True)]
        for a,i in zip(q,base,strict=True):
            n = i+k
            lo.append((Fraction(int(EDGE[n]),U)-a,bool(LC[n])))
            hi.append((Fraction(int(EDGE[n+1]),U)-a,bool(HC[n])))
        l,r = max(v for v,_ in lo),min(v for v,_ in hi)
        left = all(closed for v,closed in lo if v==l)
        right = all(closed for v,closed in hi if v==r)
        if l<r or (l==r and left and right):
            yield k,l,r,left,right


def regions(q4):
    """Vectorized endpoints for the quarter-code bank. Matrix columns are K."""
    raw = np.asarray(q4)
    if raw.ndim!=2 or raw.shape[1]!=3 or raw.dtype.kind not in "iu" or raw.min()<0 or raw.max()>1020:
        raise ValueError("N by 3 integer quarter codes required")
    q = raw.astype(np.int64)*(U//4)
    base = encode(q/(255*U))
    cap = np.minimum(14*U,np.minimum(q,255*U-q))
    low = -np.minimum(cap,np.maximum(0,q-3*U//5)).min(-1)
    high = np.minimum(cap,np.maximum(0,255*U-q-3*U//5)).min(-1)
    shape = len(q),len(K)
    l,r = (np.broadcast_to(v[:,None],shape).copy() for v in (low,high))
    left,right,ok = (np.ones(shape,bool) for _ in range(3))
    for j in range(3):
        k = base[:,j,None]+K
        ok &= (k>=0)&(k<=255)
        k = k.clip(0,255)
        a,b = EDGE[k]-q[:,j,None],EDGE[k+1]-q[:,j,None]
        left = ((l<a)|left)&((a<l)|LC[k])
        right = ((r>b)|right)&((b>r)|HC[k])
        np.maximum(l,a,out=l)
        np.minimum(r,b,out=r)
    good = ok&((l<r)|((l==r)&left&right))
    assert good[:,15].all() and ((l[:,15]<=0)&(r[:,15]>=0)).all()
    # A nominally exact box edge may miss the FP64 q+bounds(q) edge by
    # a floating addition. Enforce both the rational and operational boxes.
    centre = q/(255*U)
    a,b = BOUND(centre)
    flo,fhi = centre+a,centre+b
    imin = low+np.any((q+low[:,None])/(255*U)<flo,axis=-1)
    imax = high-np.any((q+high[:,None])/(255*U)>fhi,axis=-1)
    i = np.maximum(l+(~left),imin[:,None])
    j = np.minimum(r-(~right),imax[:,None])
    assert np.all(~good|(i<=j))
    return SimpleNamespace(q=q,base=base,low=low,high=high,imin=imin,imax=imax,
        l=l,r=r,lc=left,hc=right,ok=good,i=i,j=j,flo=flo,fhi=fhi)


def index(l,r,valid):
    # The sorted intervals of neighbouring rows are separated by at least
    # 36 codes. Every row contains 0 and requests are clipped to ±14.
    offset = np.arange(len(l),dtype=np.int64)*(64*U)
    row,col = np.nonzero(valid)
    a,b = l[row,col]+offset[row],r[row,col]+offset[row]
    assert np.all(a<=b) and np.all(b[:-1]<=a[1:])
    def nearest(request):
        add = offset.reshape((len(offset),)+(1,)*(request.ndim-1))
        t = request.clip(-14*U,14*U)+add
        n = np.searchsorted(b,t,side="left").clip(max=len(b)-1)
        p = (n-1).clip(min=0)
        before,after = b[p],np.clip(t,a[n],b[n])
        # Ties take the lower g. At a common boundary the stored byte is
        # determined by the actual inclusive flags of the grid endpoints.
        first = abs(before-t)<=abs(after-t)
        selected = np.where(first,p,n)
        assert np.all(offset[row[selected]]==add)
        return np.where(first,before,after)-add,K[col[selected]]
    return nearest


def stored(s,g):
    q = s.q.reshape((len(s.q),)+(1,)*(g.ndim-1)+(3,))
    assert np.all(g>=s.imin.reshape(q.shape[:-1])) and np.all(g<=s.imax.reshape(q.shape[:-1]))
    rgb = (q+g[...,None])/(255*U)
    assert np.all(rgb>=s.flo.reshape(q.shape)) and np.all(rgb<=s.fhi.reshape(q.shape))
    return encode(rgb)


def prepare(s):
    s.closest = index(s.i,s.j,s.ok)
    s.closure = index(s.l,s.r,s.ok)
    a,b = -((-s.i)//U)*U,(s.j//U)*U
    s.integer = index(a,b,s.ok&(a<=b))
    return s


def project(s,want,flat=None):
    """FP64 witness computed once from the exact sum. Desired shift is in U ticks."""
    want = np.asarray(want)
    if want.shape!=(len(s.q),) or want.dtype.kind not in "iu":
        raise ValueError("One integer request in U ticks per centre required")
    if flat is not None:
        want = np.where(flat,0,want)
    g,k = s.closest(want)
    byte = stored(s,g)
    np.testing.assert_array_equal(byte,s.base+k[:,None])
    assert np.all(g[want==0]==0)
    return g,byte


def rms(v):
    return float(np.sqrt(np.mean(np.square(np.asarray(v,dtype=float)))))


def measures(values):
    a = np.abs(np.asarray(values,dtype=float))
    return dict(mean=float(a.mean()),rms=rms(a),peak=float(a.max()))


def hist(z):
    keys,n = np.unique(z,return_counts=True)
    return {str(int(k)):int(v) for k,v in zip(keys,n,strict=True)}


def interval_summary(s):
    lengths = np.where(s.ok,s.r-s.l,0).sum(1)
    width = s.high-s.low
    frac = lengths[width>0]/width[width>0]
    a,b = -((-(s.l+(~s.lc)))//U),(s.r-(~s.hc))//U
    ints = s.ok&(a<=b)
    count = np.where(ints,b-a+1,0).sum(1)
    # Independent real displacements in the original per-channel RGB box.
    # Some common byte offsets are reachable only with unequal real shifts.
    cap = np.minimum(14*U,np.minimum(s.q,255*U-s.q))
    low = -np.minimum(cap,np.maximum(0,s.q-3*U//5))
    high = np.minimum(cap,np.maximum(0,255*U-s.q-3*U//5))
    left = (encode((s.q+low)/(255*U))-s.base).max(-1)
    right = (encode((s.q+high)/(255*U))-s.base).min(-1)
    separate = (K>=left[:,None])&(K<=right[:,None])
    assert np.all(~s.ok|separate)
    misses = (separate&~s.ok)
    # Direct integer input shifts. An exact rational ±14 landing on an
    # operational FP64 box edge is counted separately from the witness grid.
    legal = ((-((-s.low)//U))[:,None]<=K)&(K<=(s.high//U)[:,None])
    preserved = np.zeros_like(legal)
    for i,k in enumerate(K):
        byte = encode((s.q+k*U)/(255*U))
        preserved[:,i] = legal[:,i]&(opp(byte)==opp(s.base)).all(-1)
    np.testing.assert_array_equal(count,preserved.sum(1))
    data = np.stack([s.l,s.r,s.lc,s.hc,s.ok],-1).astype("<i8")
    return dict(cells=int(s.ok.sum()),count=hist(s.ok.sum(1)),code_min=int(K[s.ok.any(0)].min()),
                code_max=int(K[s.ok.any(0)].max()),open_lower=int((s.ok&~s.lc).sum()),
                open_upper=int((s.ok&~s.hc).sum()),singleton=int((s.ok&(s.l==s.r)).sum()),
                mean_span=float((lengths/U).mean()),mean_box=float((width/U).mean()),
                mean_fraction=float(frac.mean()),min_fraction=float(frac.min()),
                max_fraction=float(frac.max()),with_integer=int(ints.sum()),
                no_nonzero_integer=int((count==1).sum()),
                integral_requests=int(legal.sum()),integral_preserved=int(preserved.sum()),
                separate_codes=int(separate.sum()),missing_codes=int(misses.sum()),
                missing_centres=int(misses.any(1).sum()),
                precision_guard=int(((s.imin!=s.low)|(s.imax!=s.high)).sum()),
                endpoints_sha256=digest(data.tobytes()))


def evaluate(s,want,flat=None):
    if flat is not None:
        want = np.where(flat,0,want)
    plain = np.clip(want,s.imin,s.imax)
    # Direct common integer shift before binary16, with ties to even.
    u,v = -((-s.imin)//U),s.imax//U
    rounded = np.clip(np.rint(want/U).astype(np.int64),u,v)*U
    legal,k = s.integer(want)
    locked,byte = project(s,want)
    lower,_ = s.closure(want)
    assert np.all(abs(locked-want)>=abs(lower-want))
    assert np.all(abs(locked-want)<=abs(lower-want)+1)
    out = dict(plain=(plain,stored(s,plain)),rounded=(rounded,stored(s,rounded)),
               whole=(legal,stored(s,legal)),locked=(locked,byte))
    np.testing.assert_array_equal(out["whole"][1],s.base+k[:,None])
    assert np.all(abs(locked-want)<=abs(legal-want))
    return out,lower


def costs(s,want,out,lower):
    plain,bp = out["plain"]
    groups = {}
    for key,(g,b) in out.items():
        change = abs(opp(b)-opp(s.base)).max(-1)
        groups[key] = dict(moved=int((g!=plain).sum()),zero=int((g==0).sum()),
            lost_nonzero=int(((plain!=0)&(g==0)).sum()),difference=int((change>0).sum()),
            peak_difference=int(change.max()),adjustment=measures((g-plain)/U),
            total=measures((g-want)/U),shift_rms=rms(g/U),
            changed_codes=int((bp!=b).any(-1).sum()),code_rms=rms(b-bp))
    lock = out["locked"][0]
    excess = abs(lock-want)-abs(lower-want)
    groups["grid"] = dict(extra=int((excess>0).sum()),max_ticks=int(excess.max()),
                          box_clipped=int((plain!=want).sum()))
    return groups


def step(a,b):
    return abs(opp(a)-opp(b)).max(-1)


def sweep(s):
    # 113 equally spaced common requests, independent of X and P.
    # Store results one request at a time. This also checks the real encoder.
    items = []
    witness = None
    for n in range(-56,57):
        want = np.full(len(s.q),n*(U//4),np.int64)
        ys,lower = evaluate(s,want)
        row = costs(s,want,ys,lower)
        items.append(dict(request_quarters=n,**row))
        p = ys["locked"][0]
        distance = abs(p-ys["plain"][0])
        i = int(distance.argmax())
        if witness is None or distance[i]>witness["ticks"]:
            witness = dict(ticks=int(distance[i]),index=i,request_quarters=n,
                           q4=(s.q[i]//(U//4)).tolist(),
                           shifts={k:float(g[i]/U) for k,(g,_) in ys.items()},
                           bytes={k:y[i].tolist() for k,(_,y) in ys.items()})
    totals = {}
    for method in ("plain","rounded","whole","locked"):
        rows = [v[method] for v in items]
        z = totals[method] = {k:sum(d[k] for d in rows) for k in
                       ("moved","zero","lost_nonzero","difference","changed_codes")}
        z["peak_difference"] = max(v["peak_difference"] for v in rows)
        for k in ("shift_rms","code_rms"):
            z[k] = rms([d[k] for d in rows])
        for k in ("adjustment","total"):
            z[k] = dict(mean=float(np.mean([d[k]["mean"] for d in rows])),
                        rms=rms([d[k]["rms"] for d in rows]),peak=max(d[k]["peak"] for d in rows))
    return dict(n=len(s.q)*len(items),summary=totals,by_request=items,worst=witness,
                extra=sum(d["grid"]["extra"] for d in items),
                clipped=sum(d["grid"]["box_clipped"] for d in items))


def jumps(a,b):
    return {k:step(a[k][1],b[k][1]) for k in a}


def counts(steps,pick):
    p = steps["plain"][pick]>1
    rows = {}
    for key,values in steps.items():
        v = values[pick]
        z = v>1
        rows[key] = dict(over=int(z.sum()),peak=int(v.max()),hist=hist(v),
                         added=int((z&~p).sum()),removed=int((~z&p).sum()),kept=int((z&p).sum()))
    return dict(n=int(pick.sum()),methods=rows)


def moves(bank,raw,base,s):
    boost = isolated("../koruma/quiet/quiet.py").boost
    def v3(q):
        x,p,y = (z.reshape(-1,3,3) for z in (q.astype(float)/1020.).transpose(1,0,2,3,4))
        return encode((y+boost(x,p,y))[1::3,1])
    ref = v3(raw)
    old = dict(base,Q=(None,s.base))
    all_steps,all_v3,parts,rgb,fixed = [],[],[],[],[]
    gdiff = {k:[] for k in base}
    witness = peak = None
    for direction,move in enumerate(bank.MOVES[list(bank.CASES).index("Q")]):
        new = raw.copy()
        new[:,1:,1,1] += move
        x,p,q = new[:,:,1,1].astype(np.int64).transpose(1,0,2)
        z = prepare(regions(q))
        trial,_ = evaluate(z,request(p,q),flat(x,p,q))
        now = dict(trial,Q=(None,z.base))
        jump = jumps(old,now)
        rgb.append({k:abs(now[k][1]-old[k][1]).max(-1) for k in old})
        pos = int(rgb[-1]["locked"].argmax())
        value = int(rgb[-1]["locked"][pos])
        if peak is None or value>peak["peak"]:
            peak = dict(index=pos,direction=direction,peak=value,
                        q4_before=(s.q[pos]//(U//4)).tolist(),q4_after=q[pos].tolist(),
                        plain=[v["plain"][1][pos].tolist() for v in (old,now)],
                        locked=[v["locked"][1][pos].tolist() for v in (old,now)],
                        shifts=[float(v["locked"][0][pos]/U) for v in (old,now)])
        for key in gdiff:
            gdiff[key].append(abs(base[key][0]-trial[key][0])/U)
        np.testing.assert_array_equal(jump["locked"],jump["Q"])
        np.testing.assert_array_equal(jump["whole"],jump["Q"])
        next_ref = v3(new)
        v = step(ref,next_ref)
        fixed.append((ref==next_ref).all(-1))
        all_v3.append(v)
        all_steps.append(jump)
        parts.append(dict(direction=direction,counts=counts(jump,np.ones_like(v,bool))))
        select = np.flatnonzero((v==0)&(jump["locked"]>1))
        if len(select) and witness is None:
            i = int(select[0])
            def show(a):
                return {k:b[i].tolist() for k,(_,b) in a.items()}
            witness = dict(direction=direction,index=i,before=show(old),after=show(now),
                           q4_before=(s.q[i]//(U//4)).tolist(),q4_after=q[i].tolist())
    v3step = np.concatenate(all_v3)
    merged = {k:np.concatenate([r[k] for r in all_steps]) for k in old}
    rgb_step = {k:np.concatenate([r[k] for r in rgb]) for k in old}
    dark = np.tile((raw[:,0,1,1]@[.25,.5,.25])<=.105*1020.,6)
    selected = v3step==0
    same = np.concatenate(fixed)
    assert np.all(~same|selected)
    return dict(all=counts(merged,np.ones_like(selected)),stable=counts(merged,selected),
                dark=counts(merged,dark),light=counts(merged,~dark),directions=parts,
                shift_steps={k:measures(np.concatenate(v)) for k,v in gdiff.items()},
                rgb_steps=counts(rgb_step,np.ones_like(selected)),
                rgb_at_stable=counts(rgb_step,selected),peak_rgb=peak,
                fixed_rgb=counts(rgb_step,same),fixed_colour=counts(merged,same),
                colour_saved_rgb_added=int(((merged["plain"]>1)&(merged["locked"]<=1)&
                                            (rgb_step["plain"]<=1)&(rgb_step["locked"]>1)).sum()),
                witness=witness,v3_hist=hist(v3step))


def request(p4,q4):
    return (q4.astype(np.int64)-p4).sum(-1)*(U//24)


def flat(x,p,q):
    return np.all((x==p)&(p==q),axis=-1)


def run():
    files = sources()
    bank = isolated("test_nullprobe.py")
    raw = bank.samples()
    assert bank.digest(raw)==bank.PIN==START
    x,p,q = raw[:,:,1,1].astype(np.int64).transpose(1,0,2)
    s = prepare(regions(q))
    wanted = request(p,q)
    same = flat(x,p,q)
    assert np.all(wanted[same]==0)
    ys,lower = evaluate(s,wanted,same)
    doc = dict(inputs=files,bank=START,centres=len(q),unit=U,flat=int(same.sum()),
               numpy=np.__version__,intervals=interval_summary(s),
               requested=costs(s,wanted,ys,lower),steps=moves(bank,raw,ys,s),sweep=sweep(s))
    assert sources()==files
    return doc


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    doc = run()
    if args.write:
        OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+"\n")
    else:
        assert json.loads(OUT.read_text())==doc
        print("integerlock.json matched")
    print(doc["intervals"],doc["steps"]["stable"])
