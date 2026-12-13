"""One-shot holdout built after ed103711. Different camera, foreground, path and surfaces."""
import numpy as np
from extremes import s, NAME, mid


def setup(height):
    s.F = np.float32(1392 * height / 1440)
    s.X = (np.arange(s.W,dtype='f')+.5-s.W/2)/s.F
    s.Y = (np.arange(s.H,dtype='f')[:,None]+.5-s.H/2)/s.F
    s.WORLD = (18.6, 4.8, 7.6)
    s.YAW = (-8., -4.25, 1.25, 1.25, -4.5, -6.)
    vx = (.08, .05, -.02, -.02, .045, .18)
    vz = (0., .025, .075, .075, .19, .32)
    def pose(name,t):
        theta = np.deg2rad(s.YAW[t])
        return tuple(map(np.float32, (np.cos(theta), np.sin(theta), vx[t], vz[t])))
    s.pose = pose
    s.actor = lambda t: np.float32(-1.08+.29*t+.08*np.sin(t*1.4))
    s.labels = labels
    s.render = render
    return np.stack(list(render(NAME))), mid.halfway()


def labels(name, t, overlay=True):
    ids = np.zeros((s.H,s.W), 'i1')
    x,y = s.surface(name,t,2)
    u = x-s.actor(t)
    ids[(np.abs(u)<.59) & (np.abs(y+.21)<1.04)] = 2
    ids[((u/.375)**2 + ((y+1.43)/.38)**2)<1.] = 2
    ids[(np.abs(y-1.23)<.69) & (np.abs(np.abs(u)-.32)<.18)] = 2
    ids[(np.abs(y)<1.83) & (np.abs(u-.93-.21*y)<.023)] = 3
    x,y = s.surface(name,t,1)
    ids[((np.abs(x+1.27)<.09) | (np.abs(x-1.79)<.165)) & (y> -1.72)] = 1
    if overlay:
        u = np.arange(s.W) * (1440/s.H)
        v = np.arange(s.H)[:,None] * (1440/s.H)
        ring = (u-1210)**2+(v-687)**2
        ids[((ring>16**2) & (ring<21**2)) | ((u>1980)&(u<2470)&(v>84)&(v<133))] = -2
    return ids


def render(name):
    for t in range(len(s.YAW)):
        ids = labels(name,t)
        out = np.empty(ids.shape,'f')
        for i in range(3):
            x,y = s.surface(name,t,i)
            sel = ids==i if i<2 else ids>=2
            u,v = np.broadcast_to(x,ids.shape)[sel],y[sel]
            if i == 0:
                joints = ((np.abs(np.sin(2.65*u)) < .06) | (np.abs(np.sin(4.2*v)) < .055))
                out[sel] = (91+31*np.sin(.65*u+v)+15*np.sin(5*u+7*v)
                            +17*np.cos(np.hypot(u, v)*13)-38*joints)
            elif i == 1:
                out[sel] = 165+14*np.cos(31*u)+22*np.sin(11*v)
            else:
                u -= s.actor(t)
                out[sel] = np.where(ids[sel]==3, 187, 38+19*np.cos(8*v)+8*np.sin(51*u+v))
        yy,xx = np.nonzero(ids==-2)
        out[yy,xx] = np.where((xx//9+yy//11)%3==0, 32, 209)
        yield np.rint(out.clip(0,255)).astype('u1')
