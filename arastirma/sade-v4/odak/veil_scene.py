"""Analytic translucent layers and camera stops. This file loads no display model."""
import hashlib
import numpy as np

SIZES = ((32, 18), (48, 27))
RATES = (36, 72)
GUIDES = ("dominant", "late", "broken")
NETWORKS = ("wide", "fine")
PHASES = (0, 1)
WARM = 4
MARGIN = 5
PATCH = 5
EPS = 1.e-10


def ramp(t, start, end):
    return np.clip((t-start)/(end-start), 0., 1.)


def path(rate):
    # Positions in world units, measured at the lower resolution.
    tick = np.arange(1-WARM, 3*rate//4+1)
    t = tick/rate
    outbound = ramp(t, 0., 1./6.)
    return_leg = ramp(t, 1./4., 1./2.)
    camera = np.stack((3.15*outbound-4.8*return_leg, -1.22*outbound+2.07*return_leg), -1)
    a = ramp(t, 0., 7./12.)
    b = ramp(t, 0., .5)
    copper = np.stack((-8.25+50.*a, 7.6+2.1*a), -1)
    blue = np.stack((42.5-28.25*b, 10.6-1.9*b), -1)
    stages = dict(all=tick > 0, motion=((tick > 0) & (tick <= rate//6)) |
                  ((tick > rate//4) & (tick <= rate//2)),
                  first_stop=(tick > rate//6) & (tick <= rate//4),
                  brake=(tick == rate//6+1) | (tick == rate//2+1),
                  second_stop=tick > rate//2, final=tick > 7*rate//12, last=tick == 3*rate//4)
    return camera, copper, blue, stages


def motion(displacements, ids):
    k = np.arange(len(ids))[:,None,None]
    v = displacements[k, ids]
    # A layer switch is a boundary regardless of which of the layers wins.
    rim = np.zeros_like(ids,dtype=bool)
    rim[:,1:,:] |= ids[:,1:,:] != ids[:,:-1,:]
    rim[:,:-1,:] |= ids[:,:-1,:] != ids[:,1:,:]
    rim[:,:,1:] |= ids[:,:,1:] != ids[:,:,:-1]
    rim[:,:,:-1] |= ids[:,:,:-1] != ids[:,:,1:]
    y,x = np.indices(ids.shape[1:])
    missing = rim | (((x//5+2*(y//3))%5 == 1)[None])
    broken = np.where(missing[...,None],0.,np.rint(v))
    late = np.concatenate((np.zeros_like(v[:1]), v[:-1]))
    return dict(dominant=v,late=late,broken=broken)


def draw(width, height, rate):
    assert (width,height) in SIZES and rate in RATES
    scale = width/32.
    camera, copper, blue, stages = path(rate)
    y,x = np.indices((height,width))
    u = (x+.5)/scale + camera[:,0,None,None]
    v = (y+.5)/scale + camera[:,1,None,None]
    g = 15.7 + 1.9*np.sin(.83*u+.48*v) + 1.2*np.cos(1.57*v-.28*u)
    g += 4.1*(np.cos(.68*u-.41*v) > .89) + .85*np.sin(2.7*u+2.2*v)
    wall = np.stack((g+2.1*np.cos(.62*v), g+1.1, g+2.8*np.sin(.29*u)), -1)/255.
    assert wall.min() > 7./255. and wall.max() < 28./255.
    # A perforated tilted copper sheet behind a ribbed blue film.
    ax = u-copper[:,0,None,None]
    ay = v-copper[:,1,None,None]
    bx = u-blue[:,0,None,None]
    by = v-blue[:,1,None,None]
    def cover(distance):
        return np.clip(.5-scale*distance,0.,1.)
    w = ax-.26*ay
    sheet = cover(np.maximum(abs(w)-3.93, abs(ay+.13*ax)-7.45))
    holes = cover(np.hypot(w+1.07, (ay+.93)%3.7-1.85)-.82)
    a = sheet*(1.-holes)*(.59+.16*np.cos(.73*ay+.49*w))
    p = bx+.19*by
    film = cover(np.maximum(abs(p)-4.58, abs(by-.07*bx)-6.83))
    b = film*(.52+.19*np.sin(2.41*p-.39*by))
    # Premultiplied front-over-back compositing, without a frame filter.
    weights = np.stack(((1.-a)*(1.-b), a*(1.-b), b), -1)
    np.testing.assert_allclose(weights.sum(-1),1.,rtol=0.,atol=1.e-14)
    front = np.array([23.,114.,187.])/255.
    back = np.array([174.,71.,32.])/255.
    image = weights[...,0:1]*wall+weights[...,1:2]*back+weights[...,2:3]*front
    assert image.min() > 0. and image.max() < 1.
    ids = weights.argmax(-1)
    # Current position maps to the same point on that layer in the preceding frame.
    positions = np.stack((camera,camera-copper,camera-blue),axis=1)
    shifts = scale*np.diff(positions,axis=0,prepend=positions[:1])
    guides = motion(shifts, ids)
    blank = motion(shifts, np.zeros_like(ids))
    assert tuple(guides) == tuple(blank) == GUIDES
    core = (x >= MARGIN) & (x < width-MARGIN) & (y >= MARGIN) & (y < height-MARGIN)
    for stream in (guides,blank):
        for key in GUIDES:
            assert abs(stream[key]).max() <= MARGIN
            if key != "dominant":
                assert (stream[key][:,core] != stream["dominant"][:,core]).any()
    on = (a > 0.) | (b > 0.)
    assert not on[:WARM].any() and (a[stages["final"]] == 0.).all()
    np.testing.assert_array_equal(wall[:WARM],image[:WARM])
    assert not np.diff(image[stages["final"]],axis=0).any()
    assert not guides["dominant"][stages["final"]].any()
    assert not blank["dominant"][stages["brake"]].any()
    zones = {tag:when[:,None,None] & core for tag,when in stages.items()}
    zones.update(overlap=(a > 0.) & (b > 0.) & core,
                 reveal=~on & np.roll(on,1,axis=0) & zones["all"],
                 clear=~on & zones["all"],
                 final_wall=~on & zones["final"], final_film=on & zones["final"])
    assert all(mask.any() for mask in zones.values())
    assert ((a+b)[zones["overlap"]] > 0.).all()
    return image,wall,guides,blank,zones


def check():
    h = hashlib.sha256()
    cases = frames = pixels = 0
    counts = {}
    for w,height in SIZES:
        for hz in RATES:
            image,wall,v,blank,zones = draw(w,height,hz)
            h.update(np.asarray((w,height,hz),dtype="<i4").tobytes())
            for field in (image,wall,*v.values(),*blank.values()):
                h.update(np.ascontiguousarray(field,dtype="<f8"))
            repeat = len(GUIDES)*len(NETWORKS)*len(PHASES)
            for name,m in zones.items():
                h.update(name.encode())
                h.update(np.ascontiguousarray(m,dtype="u1"))
                counts[name] = counts.get(name,0)+int(m.sum())*repeat
            cases += repeat
            frames += len(image)*repeat
            pixels += int(np.prod(image.shape[:3]))*repeat
    assert (cases,frames,pixels) == (48,2136,1999296)
    return dict(sha256=h.hexdigest(),cases=cases,frames=frames,pixels=pixels,counts=counts)


if __name__ == "__main__":
    print(check())
