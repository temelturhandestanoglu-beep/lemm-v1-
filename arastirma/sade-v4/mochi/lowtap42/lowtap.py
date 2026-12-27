"""CPU model of four adjacent participating lanes. No GPU, I/O or production binding."""
from dataclasses import dataclass
from math import isfinite

BASIC, BALLOT, SHUFFLE = 1, 8, 16
REQUIRED = BASIC | BALLOT | SHUFFLE


def require_wave(size, operations, compute):
    """Values match VkSubgroupFeatureFlagBits. The host must request exactly 32."""
    if size != 32 or operations & REQUIRED != REQUIRED or not compute:
        raise ValueError("compute wave32 with basic, ballot and shuffle required")


def readers(lane, active, votes, peer=False, width=32):
    """Actual lane id passed to shuffle and whether that read may be used."""
    if width != 32 or not 0 <= lane < 32 or not active & (1 << lane):
        return None
    group = 15 << (lane & 28)
    if active & group != group:
        return lane,False
    valid = votes & active & group
    if peer:
        pair = 3 << (lane & 30)
        return (lane^1,True) if valid & pair == pair else (lane,False)
    return ((valid & -valid).bit_length()-1,True) if valid else (lane,False)


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def finite(a):
    return all(map(isfinite,a))


def infnorm(a):
    return max(map(abs,a))


@dataclass(frozen=True)
class Receiver:
    p: tuple     # zero-based current texel
    v: tuple     # backward motion in texels, already read by the native shader
    x: tuple     # already available current RGB
    h: tuple     # original five-tap RGB, before this repair


def group(receivers, size, flow, current, history, *, width=32, active=15, after=None, base=0):
    """Returns per-lane (chosen history, extra reads, read addresses, reason).

    This starts after native sampling. The caller supplies the *already computed*
    centre history, not another texture lookup. Integer witnesses are unfiltered.
    """
    if len(receivers)!=4 or base not in range(0,32,4):
        raise ValueError("one aligned quad")
    if after is None:
        after=active
    if after & ~active:
        raise ValueError("inactive lane cannot enter between shuffles")
    def inside(p):
        return all(0<=v<lim for v,lim in zip(p,size))

    reads=[[] for _ in range(4)]
    def fetch(i,kind,function,position):
        if not inside(position):
            raise AssertionError("out-of-bounds read")
        reads[i].append((kind,position))
        return function(position)

    proposals=[(0,0)]*4
    suspect=[False]*4
    accept=[False]*4
    edits=[(0.,)*3]*4
    ds=[(0,0)]*4
    answers=[r.h for r in receivers]
    why=["inactive"]*4
    axes=((8,0),(-8,0),(0,8),(0,-8))
    for i,r in enumerate(receivers):
        if width!=32 or not active & (1<<i):
            continue
        why[i]="quiet"
        gap=infnorm(sub(r.h,r.x))
        suspect[i]=(gap>.25 and finite(r.x) and finite(r.h) and r.v==(0,0) and inside(r.p))
        if not suspect[i]:
            continue
        why[i]="no_proposal"
        pos=add(r.p,axes[i])
        if inside(pos):
            u=fetch(i,"motion_probe",flow,pos)
            if all(abs(x)<limit for x,limit in zip(u,size)) and sum(x*y for x,y in zip(u,axes[i]))<0:
                proposals[i]=tuple(round(-x) for x in u)
    votes=sum((p!=(0,0))<<i for i,p in enumerate(proposals))
    for i,r in enumerate(receivers):
        if not suspect[i]:
            continue
        src,ok=readers(base+i,active<<base,votes<<base)
        if not ok:
            continue
        d=ds[i]=proposals[src-base]
        owner,witness=add(r.p,d),sub(r.p,d)
        why[i]="screen"
        if not inside(owner) or not inside(witness):
            continue
        u=fetch(i,"motion_owner",flow,owner)
        why[i]="owner"
        if not finite(u) or infnorm(add(d,u))>=.5 or not all(0<=x<=lim-1 for x,lim in zip(add(owner,u),size)):
            continue
        xw=fetch(i,"current_witness",current,witness)
        why[i]="source"
        gap=infnorm(sub(r.h,r.x))
        if not finite(xw) or 4*infnorm(sub(xw,r.x))>=gap:
            continue
        e=sub(fetch(i,"history_witness",history,witness),xw)
        why[i]="edit"
        if not finite(e) or 4*infnorm(e)>=gap or not all(0<=a<=1 for a in add(r.x,e)):
            continue
        edits[i]=e
        accept[i]=True
        why[i]="uncorroborated"
    approvals=sum(flag<<i for i,flag in enumerate(accept))
    for i,r in enumerate(receivers):
        if not accept[i] or not after & (1<<i):
            continue
        peer,ok=readers(base+i,after<<base,approvals<<base,peer=True)
        if not ok:
            continue
        j=peer-base
        if sum(map(abs,sub(r.p,receivers[j].p)))!=1 or ds[i]!=ds[j]:
            continue
        if sum(x*y for x,y in zip(edits[i],edits[j]))<0:
            continue
        if 4*infnorm(sub(edits[i],edits[j]))>=infnorm(sub(r.h,r.x)):
            continue
        why[i]="transport"
        answers[i]=add(r.x,edits[i])
    return [(answers[i],len(reads[i]),reads[i],why[i]) for i in range(4)]
