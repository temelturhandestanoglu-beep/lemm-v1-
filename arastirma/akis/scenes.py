"""Two independent 2560x1440 holdouts. Fixed before observing either motion field."""
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'n3-hareket'))
import f5_karsilastir as old
import f5_sahneler as parallax
import n3_prototip as n

NEW = ('turn1440','pass1440')
SMALL = old.SCENES + parallax.SCENES
YAW = (-8., -6.25, -2.5, 2.5, 6., 6., 1., -3., -6., -7.25)
WORLD = (17., 4.4, 7.8)
W, H = 2560, 1440
F = np.float32(1576.)
X = (np.arange(W,dtype='f')+.5-W/2)/F
Y = (np.arange(H,dtype='f')[:,None]+.5-H/2)/F


def pose(name,t):
    if name == NEW[0]:
        angle, dx, dz = YAW[t], 0., 0.
    else:
        angle = (-5.,-5.,-5.,-4.,-2.,1.,1.,-1.,-3.,-3.5)[t]
        dx, dz = -.5+.125*t,.097*t
    theta = np.deg2rad(angle)
    return np.float32(np.cos(theta)), np.float32(np.sin(theta)), np.float32(dx), np.float32(dz)


def surface(name,t,i):
    c,s,dx,dz = pose(name,t)
    scale = (np.float32(WORLD[i])-dz)/(c-s*X)
    return dx+(c*X+s)*scale,Y*scale


def actor(t):
    return np.float32(-.75+.157*t)


def labels(name,t):
    ids = np.zeros((H,W),np.int8)
    x,y = surface(name,t,2)
    local = x-actor(t)
    ids[(np.abs(y-.28)<1.73)&(np.abs(local)<.95)] = 2
    ids[(np.abs(y)<1.3)&(np.abs(local-1.14)<.029)] = 3
    x,y = surface(name,t,1)
    ids[((np.abs(x+2.06)<.139)|(np.abs(x-1.81)<.111))&(y> -1.27)] = 1
    u,v = np.arange(W),np.arange(H)[:,None]
    mask = ((u>84)&(u<514)&(v>1295)&(v<1346))|((abs(u-1280)<3)&(abs(v-720)<31))
    mask |= (abs(v-720)<3)&(abs(u-1280)<31)
    ids[mask] = -2
    return ids


def lookup(a,x,y):
    i,j = np.floor(x).astype('i'),np.floor(y).astype('i')
    dx,dy = x-i.astype('f'),y-j.astype('f')
    return ((1-dx)*a[j&511,i&511]+dx*a[j&511,(i+1)&511])*(1-dy)+(
        (1-dx)*a[(j+1)&511,i&511]+dx*a[(j+1)&511,(i+1)&511])*dy


def render(name):
    rng = np.random.default_rng(98263 if name==NEW[0] else 73981)
    tiles = rng.integers(0,256,(3,2,512,512),dtype='u1')
    for t in range(len(YAW)):
        ids = labels(name,t)
        out = np.empty((H,W),'f')
        for i,z in enumerate(WORLD):
            x,y = surface(name,t,i)
            if i==2:
                x = x-actor(t)
            take = ids==i if i!=2 else ids>=2
            u,v = np.broadcast_to(x,take.shape)[take]*(F/z),y[take]*(F/z)
            values = .59*lookup(tiles[i,0],u/14,v/14)+.41*lookup(tiles[i,1],u/3.5,v/3.5)
            if name==NEW[1] and i==0:
                values = np.where(v< -165,110.+.055*values,65.+.5*values)
            out[take] = values
        v,u = np.nonzero(ids==-2)
        out[v,u] = np.where(((u//14+v//6)%2)==0,237,29)
        yield np.rint(out).astype('u1')


def reference(name,t):
    """Current surface to previous surface, independent of predicted motion."""
    ids,prev = labels(name,t),labels(name,t-1)
    c,s,dx,dz = pose(name,t-1)
    gt = np.zeros((H,W,2),'f')
    vis = ids==-2
    for i,z in enumerate(WORLD):
        x,y = surface(name,t,i)
        if i==2:
            x=x-actor(t)+actor(t-1)
        x = x-dx
        depth = s*x+c*(np.float32(z)-dz)
        u = (c*x-s*(np.float32(z)-dz))*F/depth+W/2-.5
        v = y*F/depth+H/2-.5
        sel = ids==i if i!=2 else ids>=2
        gt[...,0][sel] = np.broadcast_to(u-np.arange(W,dtype='f'),sel.shape)[sel]
        gt[...,1][sel] = (v-np.arange(H,dtype='f')[:,None])[sel]
        a,b = np.floor(u).astype(int).clip(0,W-2),np.floor(v).astype(int).clip(0,H-2)
        ok = sel & (u>=0)&(u<W-1)&(v>=0)&(v<H-1)
        for j,k in ((0,0),(1,0),(0,1),(1,1)):
            ok &= prev[b+j,a+k]==ids
        vis |= ok
    return gt,vis,ids


def small(name):
    n.W,n.H = 480,272
    if name in parallax.SCENES:
        return parallax.sequence(n,name)[0]
    if name=='720p':
        return old.wide.plane(1280,720,old.ANGLES,1280)[0]
    if name=='layers':
        return old.transitions.test.layers()[0]
    return old.transitions.room({'fast':[-20+4*i for i in range(12)],'slow':[-5+1.15*i for i in range(12)],
                                 'reversal':[0,2,4,8,14,16,12,6,0,-6,-8,-8,-5,-2]}[name])[0]
