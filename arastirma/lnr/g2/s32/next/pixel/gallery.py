"""Open development and training panels. Independent procedural materials and motion."""
import numpy as np
from pnet import features,r,WORK,HERE
from pbank import sha,tag
import torch
from game.proof import codes,floats

LABELS=('wet_stone','dry_stone','brushed_metal','polished_metal','fabric','skin','hair','plant','wall')
FORMS={'train':('ribs','plait','weave','pit','trellis','flare','box','disc'),
       'dev':('fan','ripple','braid2','wave','sand','grain','arc','dune')}
def panel(split,i,h=96,w=144,k=0,off=False,exposure=1.):
    assert split in FORMS and i in range(8)
    fam=FORMS[split][i]
    v,u=np.mgrid[:h,:w]
    x=(u+.5)/w;y=(v+.5)/h
    timeline=(0,0,.04,.18,.38,.54,.42,.21,.13,0,0,0)
    pos=timeline[k]
    # A fixed tripod, a moving sample tray and a sliding, unlit foreground.
    seed=(9 if split=='dev' else 0)+i
    theta=seed*.174+.22
    xx=x+pos*.17*(y<.666)
    yy=y+.008*np.sin(xx*7.2+theta)
    ix=(np.floor(xx*3)+3*np.floor(yy.clip(0,.999)*3)+seed).astype(int)%9
    a=np.cos(theta)*xx+np.sin(theta)*yy;b=np.cos(theta)*yy-np.sin(theta)*xx
    s,c=np.sin,np.cos
    g=[s(57*a),c(40*b+8*s(a*32)),s(55*a)*c(82*b),abs(s(48*b)*c(35*a)),
       s(44*a+22*b)+c(57*b-6*a),s(53*a/(.7+y)),c(30*a)*s(92*b),c(39*np.hypot(a,b)),
       s(36*np.arctan2(a,b)),c(56*(a*a+b*b)),s(72*a+12*c(b*25)),c(57*(a+b*b)),
       c(121*a)*c(38*b),s(116*b/(a*a+.5)),s(41*a*a+52*b*b*b),c(30*a+22*b+.7*s(b*44))][FORMS[split].index(fam)+(8 if split=='dev' else 0)]
    base=np.array([[.21,.23,.27],[.39,.32,.27],[.37,.4,.41],[.48,.4,.28],[.21,.23,.38],[.58,.31,.21],[.058,.032,.021],[.07,.28,.095],[.021,.021,.021]])
    base=base*(.86+.19*s(seed*np.array([.81,.17,.43])))
    rough=np.array([.21,.9,.51,.11,.86,.56,.48,.71,.98])[ix]
    metal=(ix==2)|(ix==3)
    hair=(ix==6)&(np.mod(a*110+.5*s(b*25),1.)<.25)
    leaves=(ix==7)&(c(b*182+a*7)>.7)
    tex=(1+.18*g*(ix!=8)+.08*s(a*177+b*100)*(ix==4))*(1-.65*hair-.4*leaves)
    albedo=base[ix]*tex[...,None]
    ny,nx=np.gradient(g)
    nx*=w*.006;ny*=h*.006
    norm=np.sqrt(1+nx*nx+ny*ny)
    az=theta+1.53
    cos=np.maximum(0,(.7+.714*(nx*c(az)+ny*s(az)))/norm)
    gloss=np.maximum(0,(.922+.38*(nx*c(az)+ny*s(az)))/norm)
    shadow=np.clip((a-.1-.02*s(11*b))*16+.5,0,1)
    flicker=(1.6 if k==6 else 1.)
    ambient=albedo*.32
    key=albedo*cos[...,None]*.69
    reflection=((.04+.52*metal+.17*(ix==0))*gloss**(2/(rough**2)))[...,None]*np.array([1.,.93,.76])
    x0=ambient+key
    t0=ambient+(key*1.18+reflection)*(.34+.66*shadow[...,None])
    fog=np.clip((y-.55)*.3,0,.15)[...,None]
    def expose(z):
        z=z*(1-fog)+fog*np.array([.34,.4,.49])
        lamp=((x-.38)**2+(y-.12)**2<.00056)
        z=np.where(lamp[...,None],2.,z)*flicker*exposure
        return np.clip(z,0,1).astype('f')
    x0,t0=expose(x0),expose(t0)
    wire=(abs(np.sin(75*x+3*y))<.065)&(y>.54)
    door=((abs(x-.21-pos)<.049)&(y>.06)&(y<.91))
    vis=wire|door
    obj=np.where(wire[...,None],.002,np.array([.65,.043,.019])).astype('f')
    if off:vis[:]=False
    return dict(family=fam,x=np.where(vis[...,None],obj,x0),t=np.where(vis[...,None],obj,t0),
                x0=x0,t0=t0,stable=~vis,mat=ix,wire=wire)

@torch.no_grad()
def samples():
    rng=np.random.default_rng(391)
    rows=[]
    for i,fam in enumerate(FORMS['train']):
        for k in (0,3,5,6,8,10):
            d=panel('train',i,k=k,exposure=.18 if k==3 else 1.)
            x=np.stack([d['x'],d['x0']])
            if i%2:x=floats(codes(x))
            f=features(r.tensor(x)).permute(0,2,3,1)
            ids=np.concatenate([rng.choice(np.flatnonzero(d['mat']==j),24) for j in range(9)]+[rng.choice(np.flatnonzero(~d['stable']),40)])
            ix=np.unravel_index(ids,d['mat'].shape)
            y=torch.from_numpy(d['t'][ix]);safe=torch.from_numpy(d['stable'][ix]).float()
            rows.append(torch.cat([f[0][ix],f[1][ix],y,safe[:,None]],-1))
    return torch.stack(rows)
