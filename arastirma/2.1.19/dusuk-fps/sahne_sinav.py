"""The exam set of dene.py: four pictures none of the engines, repairs or settings was ever tried on before the rule was written down
(ON-KAYIT.md). Drawn like sahne.py's, from other parts: other walls, other light, other figures, another weapon, another path.

kis    snow, bare trees far behind, a fence close by, a figure that runs with the turn (it hardly moves on the screen)
gece   a street at night: nearly black walls, lit windows, lamps; the turn goes the other way and turns back
oda    a room turned about in true perspective (90 degrees wide): what is at the sides moves twice as fast as what is ahead
dur    nothing turns: a wall that stands still, two figures that run past each other close by"""
import numpy as np
import cv2
from sahne import (WORLD, NEAR, WALKER, WEAPON, CROSS, TEXT, FRAMES, Scene, crosshair, figure, noise, polygon, shift, text, weapon)

SCENES = ('kis', 'gece', 'oda', 'dur')
TURN = dict(kis=[0, .5, .9, 1., .7, .2, -.4, -.9, -1., -.6], gece=[0, -.2, -.5, -.9, -1., -.7, -.2, .4, .9, 1.],
            oda=[0, .4, .8, 1., 1., .9, .6, .2, -.3, -.7], dur=[0]*10)


def snow(w, h, k, rng):
    img = np.zeros((h, w, 3), 'f4')
    y, _ = np.mgrid[:h, :w].astype('f4')
    img[:] = np.array([198, 206, 216], 'f4')
    img += noise(rng, h, w, (int(260*k), int(90*k)), (9, 5))[..., None]
    trees = np.zeros((h, w), 'u1')
    for _ in range(int(w / (120*k))):
        x, at, lean = rng.uniform(0, w), rng.uniform(560, 760)*k, rng.uniform(-.1, .1)
        thick = rng.uniform(5, 15)*k
        for _ in range(7):
            x2, y2 = x+np.sin(lean)*95*k, at-np.cos(lean)*95*k
            cv2.line(trees, (int(x), int(at)), (int(x2), int(y2)), 255, max(int(thick), 1), cv2.LINE_AA)
            for _ in range(2):
                b = lean+rng.uniform(-1.1, 1.1)
                cv2.line(trees, (int(x2), int(y2)), (int(x2+np.sin(b)*130*k), int(y2-np.cos(b)*130*k)), 255, max(int(thick*.35), 1), cv2.LINE_AA)
            x, at, lean, thick = x2, y2, lean+rng.uniform(-.2, .2), thick*.8
    img += (np.array([84, 80, 82], 'f4')-img)*(trees.astype('f4')/255*.75)[..., None]
    ground = np.clip((y-760*k)/(40*k), 0, 1)
    img += (np.array([222, 227, 234], 'f4')+noise(rng, h, w, (int(50*k), int(14*k), 3), (7, 4, 2.5))[..., None]-img)*ground[..., None]
    return img


def night(w, h, k, rng):
    img = np.zeros((h, w, 3), 'f4')
    y, x = np.mgrid[:h, :w].astype('f4')
    img[:] = np.array([15, 17, 23], 'f4')
    img += np.clip(noise(rng, h, w, (3, 24, int(220*k)), (1.6, 2.2, 5)), -14, 30)[..., None]
    glow = np.zeros((h//8+1, w//8+1), 'f4')
    for i in range(int(w/(250*k))):
        a, b = int((40+250*i)*k), int((180+70*((i*7) % 4))*k)
        lit = (i*5) % 3 != 0
        box = (a, b), (a+int(96*k), b+int(150*k))
        cv2.rectangle(img, *box, (226, 178, 96) if lit else (7, 8, 12), -1)
        cv2.line(img, (a+int(48*k), b), (a+int(48*k), b+int(150*k)), (30, 26, 22), max(int(5*k), 1))
        cv2.line(img, (a, b+int(70*k)), (a+int(96*k), b+int(70*k)), (30, 26, 22), max(int(4*k), 1))
        if lit:
            cv2.circle(glow, ((a+int(48*k))//8, (b+int(75*k))//8), int(16*k), 1., -1)
    img += cv2.resize(cv2.GaussianBlur(glow, (0, 0), 22*k), (w, h), interpolation=cv2.INTER_LINEAR)[..., None]*np.array([46, 34, 17], 'f4')
    road = y > 1010*k
    wet = 11+noise(rng, h, w, (int(12*k), int(120*k)), (3, 6))
    for c, t in enumerate((1.05, .98, 1.1)):
        img[..., c] = np.where(road, np.clip(wet*t, 1, None), img[..., c])
    for x0 in np.arange(200*k, w, 900*k):
        d = np.hypot(x-x0, (y-1080*k)*2.6)
        img += (np.exp(-(d/(190*k))**2)*62)[..., None]*np.array([1., .84, .58], 'f4')*road[..., None]
    return img


def room(w, h, k, rng):
    """A plane that holds a panelled room; it is seen through a turning camera."""
    img = np.zeros((h, w, 3), 'f4')
    y, x = np.mgrid[:h, :w].astype('f4')
    img[:] = np.array([96, 112, 92], 'f4')
    img += noise(rng, h, w, (3, 40, int(300*k)), (2.2, 3, 8))[..., None]
    step = 360*k
    edge = np.minimum(x % step, step-x % step)
    img -= np.clip(1.5-edge/(5*k), 0, 1)[..., None]*34
    img += np.clip(1.3-np.abs(edge-14*k)/(3*k), 0, 1)[..., None]*22
    for i in range(int(w/step)+1):
        a, b = int((i*360+70)*k), int(h/2-(330-40*(i % 3))*k)
        if i % 3 == 0:                                                    # a picture
            cv2.rectangle(img, (a, b), (a+int(220*k), b+int(170*k)), (122, 88, 44), -1)
            cv2.rectangle(img, (a+int(14*k), b+int(14*k)), (a+int(206*k), b+int(156*k)), (54, 84, 118), -1)
            cv2.circle(img, (a+int(150*k), b+int(60*k)), int(24*k), (214, 196, 150), -1, cv2.LINE_AA)
        elif i % 3 == 1:                                                  # shelves
            for j in range(4):
                c = b+int(110*j*k)
                cv2.rectangle(img, (a, c+int(84*k)), (a+int(230*k), c+int(94*k)), (66, 42, 24), -1)
                p = a
                while p < a+230*k-30*k:
                    t = rng.uniform(12, 30)*k
                    cv2.rectangle(img, (int(p), c+int(rng.uniform(8, 30)*k)), (int(p+t), c+int(84*k)), tuple(float(v) for v in rng.uniform(30, 170, 3)), -1)
                    p += t+2*k
    floor = np.clip((y-(h/2+430*k))/(8*k), 0, 1)
    board = np.minimum((y*1.0) % (54*k), 54*k-(y % (54*k)))
    wood = np.array([112, 74, 46], 'f4')+(noise(rng, h, w, (5, 60), (4, 9))-np.clip(1.4-board/(2*k), 0, 1)*30)[..., None]
    img += (wood-img)*floor[..., None]
    return img


def runner(W, H, x, y, tall, paint, stride):
    """A figure in two colours whose legs and arms swing."""
    c, a = figure(W, H, x, y, tall, paint)
    p = lambda *v: [(x+tall*s, y+tall*t) for s, t in v]
    q = .16*np.sin(stride)
    polygon(c, a, p((-.05, .02), (.05, .02), (.05+q, .5), (-.04+q, .5)), [v*.62 for v in paint])
    polygon(c, a, p((-.05, -.3), (.03, -.3), (.03-1.3*q, .06), (-.06-1.3*q, .06)), [v*1.35 for v in paint])
    polygon(c, a, p((-.12, -.3), (.12, -.3), (.12, -.22), (-.12, -.22)), (178, 172, 150))
    return c, a


def scene(name, W=3840, H=2160, fast=64.):
    k = H/1440
    rng = np.random.default_rng({'kis': 71, 'gece': 72, 'oda': 73, 'dur': 74}[name])
    path = np.cumsum(np.array(TURN[name], 'f8')*fast)
    cam = lambda t: float(np.interp(t, np.arange(FRAMES), path))
    pitch = lambda t: .07*fast*np.sin(1.3*t+.4) if name != 'dur' else 0.
    low, high = float(path.min()), float(path.max())
    gun = weapon(W, H, 1)
    cross = crosshair(W, H)
    count = text(W, H, ['HEALTH 86', 'AMMO 7'], 70*k, H-120*k, .9, paint=(246, 214, 92), centre=False)
    task = text(W, H, ['Reach the bridge before dawn.'], W/2, 150*k, .9)
    sway = lambda q: 5.2*np.sin(1.1*q+.7)

    if name == 'oda':                                                     # fast: pixels a frame ahead
        f = .5*W
        wide, tall = int(2*f*np.tan(np.arctan(1.)+(high-low)/f+.08)*1.08), int(H*2.2)
        plane = np.rint(np.clip(room(wide, tall, k, rng), 0, 255)).astype('u1')
        middle = .5*(high+low)

        def view(t):                                                      # from this picture's pixels to the plane's
            yaw, up = (cam(t)-middle)/f, pitch(t)/f
            into = np.array([[1/f, 0, -.5*W/f], [0, 1/f, -.5*H/f], [0, 0, 1]])
            ry = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
            rx = np.array([[1, 0, 0], [0, np.cos(up), -np.sin(up)], [0, np.sin(up), np.cos(up)]])
            out = np.array([[f, 0, .5*wide], [0, f, .5*tall], [0, 0, 1]])
            return out @ ry @ rx @ into

        gy, gx = np.mgrid[:H, :W].astype('f8')

        def world(t):
            m = view(t)
            img = cv2.warpPerspective(plane, m, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT).astype('f4')
            flow = np.zeros((H, W, 2), 'f4')
            if t > 0:
                b = np.linalg.inv(view(t-1)) @ m
                w = b[2, 0]*gx+b[2, 1]*gy+b[2, 2]
                flow[..., 0] = (b[0, 0]*gx+b[0, 1]*gy+b[0, 2])/w-gx
                flow[..., 1] = (b[1, 0]*gx+b[1, 1]*gy+b[1, 2])/w-gy
            return img, flow
    else:
        room_, base, tall = int(np.ceil(high-low))+90, 30-low, int(np.ceil(.2*fast))+60
        up = tall//2
        back = dict(kis=snow, gece=night, dur=night if name == 'gece' else snow)[name](W+room_, H+tall, k, rng) if name != 'dur' else None
        if name == 'dur':                                                 # a plastered wall, half in the shade
            back = np.zeros((H+tall, W+room_, 3), 'f4')+np.array([142, 126, 104], 'f4')
            y, x = np.mgrid[:back.shape[0], :back.shape[1]].astype('f4')
            back += noise(rng, *back.shape[:2], (3, 18, int(130*k)), (3.5, 5, 9))[..., None]
            for i in range(9):
                a, b = int(rng.uniform(0, W)), int(rng.uniform(.1, .7)*H)
                cv2.ellipse(back, (a, b), (int(rng.uniform(60, 190)*k), int(rng.uniform(30, 90)*k)), float(rng.uniform(0, 180)), 0, 360, (118, 92, 74), -1, cv2.LINE_AA)
            back *= (.42+.58/(1+np.exp(-(x-.9*y-.18*W)/(70*k))))[..., None]
            back = cv2.GaussianBlur(back, (0, 0), .7)
        reach = int(np.ceil(1.5*(high-low)))+60
        fence = np.zeros((H+tall, W+reach+60, 4), 'f4')
        if name == 'kis':
            for a in np.arange(int(260*k), fence.shape[1], int(330*k)):
                fence[int(900*k):, a:a+int(26*k)] = (70, 58, 50, 1)
            for b in (960, 1080):
                fence[int(b*k):int((b+16)*k)] = (88, 74, 62, 1)
        if name == 'gece':
            for a in np.arange(int(700*k), fence.shape[1], int(1500*k)):
                fence[:, a:a+int(44*k)] = (9, 9, 11, 1)
                fence[int(120*k):int(190*k), max(a-int(60*k), 0):a+int(104*k)] = (252, 226, 160, 1)
        fence = cv2.GaussianBlur(fence, (0, 0), .7)
        motion = lambda t, s=1.: (s*(cam(t)-cam(t-1)), pitch(t)-pitch(t-1)) if t > 0 else (0., 0.)

    def paint(t):
        out = []
        if name == 'oda':
            img, flow = world(t)
            out.append((img, None, flow, WORLD))
            a = lambda q: .5*W+f*np.tan(np.arctan(-.22)-(cam(q)-middle)/f)+14*q      # someone who stands in the room, walking slowly
            c, m = runner(W, H, a(t), .62*H-pitch(t), 900*k, (58, 54, 82), .5*t)
            out.append((c, m, (a(t-1)-a(t) if t > 0 else 0., (pitch(t)-pitch(t-1)) if t > 0 else 0.), WALKER))
        else:
            out.append((shift(back, base+cam(t), up+pitch(t), W, H), None, motion(t), WORLD))
            if name in ('kis', 'gece'):
                n = shift(fence, 30-1.5*low+1.5*cam(t), up+pitch(t), W, H)
                out.append((n[..., :3]/np.maximum(n[..., 3:], 1e-3), np.clip(n[..., 3], 0, 1), motion(t, 1.5), NEAR))
            who = dict(kis=[(.62*W, 1.12*fast, 700, (54, 66, 44), 0.)], gece=[(.35*W, -.45*fast, 640, (30, 29, 36), 0.)],
                       dur=[(.12*W, fast, 860, (72, 78, 52), 0.), (.88*W, -.7*fast, 640, (112, 96, 74), 0.)])[name]
            for x0, v, size, colour, _ in reversed(who):
                turn = dict(kis=1., gece=1., dur=0.)[name]
                a = lambda q, x0=x0, v=v: x0+v*q*(1. if name == 'dur' else .5)-turn*cam(q)
                y = lambda q: 800*k-pitch(q)-9*k*abs(np.sin(1.4*q))
                c, m = runner(W, H, a(t), y(t), size*k, colour, 1.4*t)
                out.append((c, m, (a(t-1)-a(t), y(t-1)-y(t)) if t > 0 else (0., 0.), WALKER))
        s = (sway(t), .4*sway(t))
        m = np.float32([[1, 0, -s[0]], [0, 1, -s[1]]])
        warp = lambda i: cv2.warpAffine(i, m, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        v = (sway(t-1)-s[0], .4*sway(t-1)-s[1]) if t > 0 else (0., 0.)
        return out+[(warp(gun[0]), warp(gun[1]), v, WEAPON), (*cross, (0., 0.), CROSS), (*count, (0., 0.), TEXT), (*task, (0., 0.), TEXT)]

    return Scene(W, H, paint)
