"""One change at a time. The target here is preservation, T = X, not a rendering style."""
import numpy as np


def _inputs():
    f,h,w = 8,40,48
    k,v,u = np.indices((f,h,w))
    t = (k >= 2) & (k < 5)
    base = np.stack((.052+.0015*u,.082+.001*v,.12+.03*np.sin(.4*u+.8*v)), -1)
    r2 = (u-24)**2+(v-20)**2
    yield "dark", base, t, .012, False
    grid = ((u+k+v)%11==0) | ((u+k-v)%11==0)
    yield "wire", base, t&grid, .81, False
    window = (abs(u-24)<12)&(abs(v-20)<15)&(u!=24)&(v!=20)
    yield "window", base, t&window, .961, False
    smoke = .51*np.exp(-r2/141)[...,None]
    yield "smoke", base, t&(r2<390), base*(1-smoke)+.7*smoke, False
    yield "flash", base, k==2, .85+base*.5, False
    blast = base+np.exp(-r2/76)[...,None]*[1.,.47,.018]
    yield "blast", base, t&(r2<225), blast.clip(0,1), False
    yield "injury", base, t, base*[1.,.4,.42]+[.26,0.,0.], False
    blur = np.mean([np.take(base,np.arange(w)+i,axis=2,mode="clip") for i in range(-3,4)],axis=0)
    yield "blur", base, t, blur, False
    cross = ((u==24)&(abs(v-20)<8))|((v==20)&(abs(u-24)<8))
    yield "crosshair", base, t&cross, .94, True
    prop = (v>18)&(abs(u-18-.37*v)<2.7)
    yield "weapon", base, t&prop, [.27,.26,.245], False
    chart = (u-10)**2+(v-10)**2 < 62
    yield "map", base, t&chart, base*.28+[.09,.44,.14], True
    glyph = (abs(u-24)<18)&(v>=32)&(v<=37)&((u%4==1)|((v==32)&(u%4>0)))
    yield "subtitle", base, t&glyph, .83, True
    alpha = (.27+.55*(k==3))[...,None]
    yield "menu", base, t&(u>26)&(v<32), base*(1-alpha)+.64*alpha, True


def _mean(values,mask):
    return float(values[mask].mean(dtype=np.float64)) if mask.any() else None


def sweep(fn):
    items = list(_inputs())
    frames = [np.where(mask[...,None],pic,base) for _,base,mask,pic,_ in items]
    x = np.concatenate(frames).astype("f")
    y = np.asarray(fn(x.copy()))
    if x.shape != y.shape or not np.isfinite(y).all():
        raise ValueError("Invalid event output")
    results = {}
    for (name,_,mask,_,ui), raw, out in zip(items,np.split(x,len(items)),np.split(y,len(items))):
        delta = np.abs(out-raw)
        active = np.broadcast_to(mask.any((1,2))[:,None,None],mask.shape)
        auto = (raw.min(-1)>.93)&(np.ptp(raw,axis=-1)<.005)
        pad = np.pad(mask,((0,0),(1,1),(1,1)))
        ring = np.lib.stride_tricks.sliding_window_view(pad,(3,3),axis=(1,2)).any((-2,-1)) & ~mask
        clip = ((out<=0)|(out>=1))&(raw>0)&(raw<1)
        diff = np.abs(np.diff(out,axis=0)-np.diff(raw,axis=0))
        event = mask[:-1]|mask[1:]
        after = int(np.where(mask)[0].max()+1)
        results[name] = dict(active_n=int(mask.sum()), coverage=float(mask.mean()),
            active_mae=_mean(delta,mask), extra_clip=_mean(clip,mask),
            excess_delta=_mean(diff,event), temporal_n=int(event.sum()),
            return_mae=float(np.abs(out[after]-out[0]).mean()),
            return_n=int(mask[0].size), ring_n=int(ring.sum()),
            ring_excess=_mean(np.abs(out-out[0]),ring),
            ui_external_mae=_mean(np.abs(np.where(mask[...,None],raw,out)-raw),mask) if ui else None,
            ui_auto_mae=_mean(np.where(auto[...,None],0,delta),mask) if ui else None,
            auto_false_positive=_mean(auto,active&~mask if ui else active),
            negative_n=int((active&~mask if ui else active).sum()))
    return results
