"""Old-game pictures for the stay mask (stay_warp.py, arastirma/akis/stay_trial.py). Everything is drawn here; no game's
picture is used. A brick street turns behind what the screen carries: a weapon, a crosshair, subtitles, a counter.

scene(name, W, H) gives, for every frame, the picture, the picture half a frame later, the true motion (previous place
minus this one, pixels) and a map of what each pixel shows."""
import numpy as np
import cv2

cv2.setNumThreads(2)
WORLD, NEAR, WALKER, WEAPON, CROSS, TEXT, PANEL, WALL = range(8)
NAMES = ['world', 'near', 'walker', 'weapon', 'crosshair', 'subtitle', 'menu', 'wall']
SCREEN = (WEAPON, CROSS, TEXT, PANEL)        # what stays put on the screen
FRAMES = 18
TURN = [0, 4, 7, 11, 16, 20, 20, 17, 12, 6, 2, -5, -11, -18, -22, -16, -9, -4]


def noise(rng, h, w, sizes, gains):
    out = np.zeros((h, w), 'f4')
    for size, gain in zip(sizes, gains):
        n = rng.normal(0, 1, (h // size + 3, w // size + 3)).astype('f4')
        out += gain * cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    return out


def street(W, H, travel, seed=1944):
    rng = np.random.default_rng(seed)
    w, h, k = W + travel, H + 80, H / 1440
    img = np.zeros((h, w, 3), 'f4')
    y, x = np.mgrid[:h, :w].astype('f4')
    img[:] = (118, 104, 88)
    # Bricks, their joints and a slow light over the wall.
    bh, bw = 34 * k, 86 * k
    row = np.floor(y / bh)
    ox = x + (row % 2) * bw / 2
    col = np.floor(ox / bw)
    joint = np.minimum(np.minimum(ox % bw, bw - ox % bw), np.minimum(y % bh, bh - y % bh))
    img += (16 * np.sin(12.9 * col + 78.2 * row))[..., None]
    img += np.clip(1.6 - joint / (1.3 * k), 0, 1)[..., None] * (np.array([158, 150, 138], 'f4') - img) * .8
    img += noise(rng, h, w, (3, 9, 160), (3.2, 3.5, 7))[..., None]
    # Windows, doors and posters.
    for i in range(int(w / (430 * k)) + 1):
        a, b = int((90 + 430 * i) * k), int((250 + 45 * (i % 3)) * k)
        ww, hh = int(190 * k), int(260 * k)
        cv2.rectangle(img, (a - int(12 * k), b - int(12 * k)), (a + ww + int(12 * k), b + hh + int(12 * k)), (172, 164, 150), -1)
        cv2.rectangle(img, (a, b), (a + ww, b + hh), (31, 38, 47), -1)
        cv2.rectangle(img, (a + ww // 2 - 3, b), (a + ww // 2 + 3, b + hh), (150, 141, 126), -1)
        cv2.line(img, (a + 12, b + hh - 20), (a + ww // 2 - 14, b + 25), (72, 86, 101), max(2, int(5 * k)), cv2.LINE_AA)
        if i % 2:
            c, d = int((300 + 430 * i) * k), int(620 * k)
            cv2.rectangle(img, (c, d), (c + int(105 * k), d + int(150 * k)), (176, 62, 45), -1)
            m = np.zeros((h, w), 'u1')
            cv2.putText(m, 'KINO', (c + int(8 * k), d + int(66 * k)), cv2.FONT_HERSHEY_DUPLEX, 1.15 * k, 255,
                        max(1, int(3 * k)), cv2.LINE_AA)
            img += (np.array([236, 226, 200], 'f4') - img) * (m.astype('f4') / 255)[..., None]
    # The ground: gravel, darker with distance.
    g = y > 960 * k
    stone = noise(rng, h, w, (2, 5, 14, 60), (8, 10, 9, 8))
    shade = 66 + 46 * np.clip((y - 960 * k) / (520 * k), 0, 1)
    for c, t in enumerate((1.05, .98, .84)):
        img[..., c] = np.where(g, shade * t + stone, img[..., c])
    band = np.abs(y - 960 * k) < 7 * k
    img[band] = (52, 47, 41)
    return cv2.GaussianBlur(img, (0, 0), .62)


def shift(img, dx, dy, W, H):
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)


def layer(W, H, draw):
    """An antialiased cut-out: draw(canvas, alpha) paints at four times the size of its own box."""
    colour, alpha = np.zeros((H, W, 3), 'f4'), np.zeros((H, W), 'f4')
    draw(colour, alpha)
    return colour, alpha


def polygon(colour, alpha, points, paint):
    S = 8
    p = np.round(np.float64(points) * S).astype('i4')
    m = np.zeros(alpha.shape, 'u1')
    cv2.fillPoly(m, [p], 255, cv2.LINE_AA, shift=3)
    m = m.astype('f4') / 255
    colour += (np.array(paint, 'f4') - colour) * m[..., None]
    np.maximum(alpha, m, out=alpha)


def weapon(W, H, kind=0):
    """Dark steel with large plain faces, a few edges that catch the light and a wooden grip."""
    k = H / 1440
    o = np.array([W, H], 'f8')
    c, a = np.zeros((H, W, 3), 'f4'), np.zeros((H, W), 'f4')
    q = lambda *v: [o + np.array(p) * k for p in v]
    if kind == 0:
        polygon(c, a, q((-880, 60), (-640, -330), (-560, -382), (-420, -382), (-250, -250), (60, -120), (60, 60)), (46, 47, 50))
        polygon(c, a, q((-640, -330), (-560, -382), (-545, -372), (-625, -318)), (126, 128, 131))
        polygon(c, a, q((-560, -382), (-420, -382), (-425, -366), (-552, -366)), (92, 94, 97))
        polygon(c, a, q((-515, -455), (-492, -455), (-486, -380), (-522, -380)), (28, 29, 31))
        polygon(c, a, q((-600, 60), (-470, -150), (-330, -175), (-140, 60)), (104, 68, 39))
        polygon(c, a, q((-430, -285), (-300, -210), (-306, -198), (-436, -272)), (19, 19, 21))
        polygon(c, a, q((-250, -250), (60, -120), (60, -104), (-256, -236)), (83, 85, 88))
        for i in range(5):
            polygon(c, a, q((-520 + 58 * i, 40), (-452 + 50 * i, -110), (-447 + 50 * i, -110), (-513 + 58 * i, 40)), (84, 53, 30))
    else:
        polygon(c, a, q((-560, 60), (-470, -205), (-215, -262), (60, -210), (60, 60)), (71, 66, 58))
        polygon(c, a, q((-470, -205), (-215, -262), (-213, -249), (-464, -192)), (143, 136, 124))
        polygon(c, a, q((-360, -118), (-120, -150), (-116, -88), (-350, -60)), (33, 31, 28))
    return c, a


def text(W, H, lines, x, y, size, paint=(238, 238, 232), centre=True, outline=True):
    k = H / 1440
    c, a = np.zeros((H, W, 3), 'f4'), np.zeros((H, W), 'f4')
    thick = max(1, int(round(3 * k * size)))
    for i, line in enumerate(lines):
        (tw, th), _ = cv2.getTextSize(line, cv2.FONT_HERSHEY_DUPLEX, 1.5 * k * size, thick)
        at = (int(x - tw / 2) if centre else int(x), int(y + i * 58 * k * size))
        if outline:
            m = np.zeros((H, W), 'u1')
            cv2.putText(m, line, at, cv2.FONT_HERSHEY_DUPLEX, 1.5 * k * size, 255, thick + max(2, int(round(4 * k))), cv2.LINE_AA)
            np.maximum(a, m.astype('f4') / 255, out=a)
        m = np.zeros((H, W), 'u1')
        cv2.putText(m, line, at, cv2.FONT_HERSHEY_DUPLEX, 1.5 * k * size, 255, thick, cv2.LINE_AA)
        m = m.astype('f4') / 255
        c += (np.array(paint, 'f4') - c) * m[..., None]
        np.maximum(a, m, out=a)
    return c, a


def crosshair(W, H):
    c, a = np.zeros((H, W, 3), 'f4'), np.zeros((H, W), 'f4')
    x, y, gap, long = W // 2, H // 2, 9, 15
    for box in ((x - 1, y - gap - long, x + 1, y - gap), (x - 1, y + gap, x + 1, y + gap + long),
                (x - gap - long, y - 1, x - gap, y + 1), (x + gap, y - 1, x + gap + long, y + 1)):
        a[box[1]:box[3], box[0]:box[2]] = .92
        c[box[1]:box[3], box[0]:box[2]] = (244, 244, 240)
    return c, a


def figure(W, H, x, y, tall, paint):
    """A person in one flat colour."""
    c, a = np.zeros((H, W, 3), 'f4'), np.zeros((H, W), 'f4')
    p = lambda *v: [(x + tall * s, y + tall * t) for s, t in v]
    ring = [(.075 * np.cos(q), -.43 + .09 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 40, False)]
    polygon(c, a, p(*ring), paint)
    polygon(c, a, p((-.13, -.33), (.13, -.33), (.15, -.02), (.11, .06), (-.11, .06), (-.15, -.02)), paint)
    polygon(c, a, p((-.11, .02), (-.01, .02), (-.03, .5), (-.12, .5)), paint)
    polygon(c, a, p((.01, .02), (.11, .02), (.13, .5), (.04, .5)), paint)
    return c, a


class Scene:
    """`paint(t)` returns layers from back to front: (colour, alpha or None, true motion (x, y), kind)."""

    def __init__(self, W, H, paint):
        self.W, self.H, self.paint = W, H, paint

    def picture(self, t):
        out = None
        flow, kind = np.zeros((self.H, self.W, 2), 'f4'), np.zeros((self.H, self.W), 'u1')
        for colour, alpha, move, what in self.paint(t):
            if alpha is None:
                out = colour.copy()
                flow[:] = move
                kind[:] = what
            else:
                out += (colour - out) * alpha[..., None]
                on = alpha > .5
                flow[on] = move[on] if isinstance(move, np.ndarray) else move
                kind[on] = what
        return np.rint(np.clip(out, 0, 255)).astype('u1'), flow, kind


def scene(name, W=2560, H=1440):
    k = H / 1440
    turn = np.array(TURN, 'f8')
    if name == 'slow':                                  # the camera hardly turns while a figure walks
        turn = np.array([0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 2, 1, 0, 0, 0, 0], 'f8')
    path = np.concatenate([[0], np.cumsum(turn[1:])])
    cam = lambda t: float(np.interp(t, np.arange(FRAMES), path))
    pitch = lambda t: 6 * np.sin(.5 * t)
    travel = 420
    back = street(W, H, travel)
    base = 170
    near = np.zeros((H + 80, W + 2 * travel, 4), 'f4')
    if name not in ('wall',):
        for a in (520, 1910, 2790):
            a = int(a * k)
            b = int(66 * k)
            near[int(330 * k):, a:a + b, :3] = np.linspace(.55, 1.15, b)[None, :, None] * np.array([92, 78, 58], 'f4')
            near[int(330 * k):, a:a + b, 3] = 1
            for j in range(330, 1500, 96):
                near[int(j * k):int((j + 7) * k), a:a + b, :3] = (38, 32, 25)
        near = cv2.GaussianBlur(near, (0, 0), .6)
    motion = lambda t, s=1.: (s * (cam(t) - cam(t - 1)), pitch(t) - pitch(t - 1)) if t > 0 else (0., 0.)
    guns = [weapon(W, H, 0), weapon(W, H, 1)]
    cross = crosshair(W, H)
    lines = text(W, H, ['Hold the line at the station.', 'They are coming through the cinema!'], W / 2, H - 210 * k, 1.)
    count = text(W, H, ['24 / 120'], W - 330 * k, H - 60 * k, 1.1, centre=False)
    menu = None
    if name == 'menu':
        c, a = np.zeros((H, W, 3), 'f4'), np.zeros((H, W), 'f4')
        polygon(c, a, [(700 * k, 260 * k), (1860 * k, 260 * k), (1860 * k, 1130 * k), (700 * k, 1130 * k)], (34, 38, 33))
        for i, line in enumerate(['RESUME GAME', 'OPTIONS', 'CONTROLS', 'RESTART LEVEL', 'SAVE AND QUIT']):
            d, b = text(W, H, [line], 860 * k, (430 + 130 * i) * k, 1.4, (206, 198, 160), False, False)
            c += (d - c) * b[..., None]
        menu = (c, a)
    if name == 'wall':
        # One plain wall under a lamp the player carries: its soft light stays on the screen while the wall turns.
        y, x = np.mgrid[:H, :W].astype('f4')
        glow = np.exp(-(((x - .46 * W) / (.33 * W)) ** 2 + ((y - .45 * H) / (.42 * H)) ** 2))
        wide = np.zeros((H + 80, W + travel, 3), 'f4')
        wide[:] = (171, 168, 160)
        wide += noise(np.random.default_rng(7), H + 80, W + travel, (4,), (.35,))[..., None]
        wide[:, int(250 * k):int(262 * k)] = (70, 66, 60)
        wide[:, int((W + 120) * 1.):int((W + 134) * 1.)] = (70, 66, 60)

    # walk: forwards, 1.2 % nearer a frame, turning a little. flash: the weapon lights the street up for a frame, twice, and
    # a lamp flickers over all of it. The half frame has half of the light.
    grown = lambda t: 1.012 ** t
    centre = lambda t: (base + .5 * W + .3 * cam(t), 40 + .52 * H + .4 * pitch(t))
    gy, gx = np.mgrid[:H, :W].astype('f4')
    fire = np.exp(-(((gx - .74 * W) / (.3 * W)) ** 2 + ((gy - .72 * H) / (.38 * H)) ** 2))[..., None]

    def lit(t):
        at = lambda q: .1 * np.sin(2.2 * q) + (1.1 * fire if q in (6, 9) else 0.)
        a, b = int(np.floor(t)), int(np.ceil(t))
        return 1 + (at(a) + at(b)) / 2 if a != b else 1 + at(a)

    def paint(t):
        if name == 'walk':
            z, (cx, cy) = grown(t), centre(t)
            m = np.float32([[1 / z, 0, cx - .5 * W / z], [0, 1 / z, cy - .5 * H / z]])
            world = cv2.warpAffine(back, m, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
            flow = np.zeros((H, W, 2), 'f4')
            if t > 0:
                z0, (ox, oy) = grown(t - 1), centre(t - 1)
                flow[..., 0] = (m[0, 0] * gx + m[0, 2] - ox) * z0 + .5 * W - gx
                flow[..., 1] = (m[1, 1] * gy + m[1, 2] - oy) * z0 + .5 * H - gy
            c, a = guns[0]
            return [(world, None, flow, WORLD), (c, a, (0., 0.), WEAPON), (*cross, (0., 0.), CROSS), (*count, (0., 0.), TEXT)]
        x, y = base + cam(t), 40 + pitch(t)
        if name == 'wall':
            wall = shift(wide, x, y, W, H) * (.34 + .72 * glow)[..., None]
            return [(wall, None, motion(t), WALL)]
        out = [(shift(back, x, y, W, H), None, motion(t), WORLD)]
        if name == 'slow':
            at = 760 * k + 1.7 * t - cam(t)
            c, a = figure(W, H, at, 760 * k - pitch(t), 620 * k, (96, 88, 63))
            out.append((c, a, (motion(t)[0] - 1.7 if t > 0 else 0., motion(t)[1]), WALKER))
            return out
        n = shift(near, base + 1.6 * cam(t), 40 + pitch(t), W, H)
        out.append((n[..., :3] / np.maximum(n[..., 3:], 1e-3), np.clip(n[..., 3], 0, 1), motion(t, 1.6), NEAR))
        sway = lambda t: 2.4 * np.sin(.42 * t)
        kind = int(name == 'swap' and t >= 9)
        c, a = guns[kind]
        if name != 'menu' or not 5 <= t < 11:
            s = (sway(t), .5 * sway(t))
            m = np.float32([[1, 0, -s[0]], [0, 1, -s[1]]])
            warp = lambda i: cv2.warpAffine(i, m, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
            v = (sway(t - 1) - s[0], .5 * sway(t - 1) - s[1]) if t > 0 else (0., 0.)
            out.append((warp(c), warp(a), v, WEAPON))
            out.append((*cross, (0., 0.), CROSS))
        if menu and 5 <= t < 11:
            out.append((*menu, (0., 0.), PANEL))
        if name in ('play', 'flash'):
            out.append((*lines, (0., 0.), TEXT))
        out.append((*count, (0., 0.), TEXT))
        if name == 'flash':
            bright = lit(t)
            out = [(c * bright if what in (WORLD, NEAR, WEAPON) else c, a, move, what) for c, a, move, what in out]
        return out

    return Scene(W, H, paint)


SCENES = ('play', 'wall', 'slow', 'swap', 'menu', 'walk', 'flash')
