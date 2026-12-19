"""Deterministic synthetic SDR code arrays for spatial and motion tests. No captured game or NR data.

pair(name, width, height, bits, phase) returns independent H x W x 3 game and NR arrays.
masks(name, width, height, phase) returns disjoint bool planes named by REGIONS.
Phases advance a camera pan, foreground and fog at different integer rates. HUD and bars stay fixed.
"""
import numpy as np

NAMES = ('battle', 'fog', 'sunset', 'smooth', 'conflict', 'identity')
REGIONS = ('sky', 'dark', 'shadow', 'skin', 'armor', 'red', 'green', 'fog', 'hud', 'bars',
           'ramp', 'detail', 'exception')
SKY, DARK, SHADOW, SKIN, ARMOR, RED, GREEN, FOG, HUD, BARS, RAMP, DETAIL, EXCEPTION = range(len(REGIONS))

# Each row is one material. Bias is the NR error A-F, in RGB8 codes.
_BASE = np.array([[145, 187, 212], [26, 31, 39], [59, 54, 49], [174, 119, 86], [97, 115, 128],
                  [185, 47, 40], [49, 151, 71], [150, 157, 162], [244, 233, 185], [0, 0, 0],
                  [115, 123, 129], [98, 101, 94], [212, 201, 193]], dtype=np.float32)
_BIAS = np.array([[-12, -10, -9], [-8, -7, -6], [7, 5, 8], [-10, 4, 6], [6, -7, -9],
                  [-14, 9, 5], [14, -9, -5], [-6, -6, -5], [0, 0, 0], [0, 0, 0],
                  [4, 4, 4], [-4, -4, -4], [0, 0, 0]], dtype=np.int16)


def _pan(width, height, phase):
    # Reverse the camera at one eighth of the extent. Do not clip colour at the end of a long pan.
    limit = min(width // 24, height // 8)
    return limit - abs((phase + limit) % (4 * limit) - 2 * limit) if limit else 0


def _strips(name, width, height, phase):
    if name not in NAMES or width < 1 or height < 1:
        raise ValueError((name, width, height))
    x = np.arange(width, dtype=np.int32)[None, :]
    u = (x.astype(np.float32) + .5) / width
    world = u + 3 * phase / width
    actor = u - .602 - 2 * phase / width
    for start in range(0, height, 128):
        rows = slice(start, min(start + 128, height))
        y = np.arange(rows.start, rows.stop, dtype=np.int32)[:, None]
        v = (y.astype(np.float32) + .5) / height
        ground = v + phase / height
        # Far ridge, broken walls and long diagonal shadows.
        ridge = .42 + .055 * np.sin(15 * world) + .017 * np.sin(72 * world)
        region = np.where(ground < ridge, SKY, SHADOW).astype(np.uint8)
        wall = ((world < .13) | (world > .84)) & (ground > .17 + .08 * np.cos(25 * world))
        region[wall | (ground > .77 - .29 * world)] = DARK
        # Adjacent red and green banners under the same light but opposite NR bias.
        banners = (world > .10) & (world < .418) & (ground > .25) & (ground < .61 + .04 * np.sin(35 * world))
        region[banners] = RED
        region[banners & (world > .232 + .06 * ground)] = GREEN
        # A bank with holes exposing material behind it. Keep the foreground unmasked.
        haze = np.sin(12 * world + 15 * ground) + .44 * np.cos(27 * world - 41 * ground)
        if name == 'fog':
            distance = np.abs(ground - .49 - .1 * np.cos(10 * world - 31 * phase / width))
            region[(distance < .177 + .04 * haze) & (haze > -1.16)] = FOG

        face = (actor / .083)**2 + ((v - .373) / .165)**2
        plate = (np.abs(actor) < .24 - .6 * np.maximum(0, .72 - v)) & (v > .51 + .49 * np.abs(actor))
        region[plate] = ARMOR
        region[plate & (np.abs(actor) < .105) & (v > .66) & (v < .85)] = DETAIL
        region[face < 1] = SKIN
        helmet = ((actor / .099)**2 + ((v - .28) / .149)**2 < 1) & (v < .308 + .19 * actor)
        region[helmet] = ARMOR
        region[(face < 1) & (np.abs(v - .363) < .011) & (np.abs(np.abs(actor) - .033) < .014)] = DARK
        # Sparse exact highlights within otherwise coherent regions. These are deliberate local vetoes.
        glint = ((x + 3 * phase) % 107 == 31) & ((y + phase) % 89 == 21)
        region[glint | (plate & (np.abs(v - .587 - .37 * np.abs(actor)) < .003))] = EXCEPTION
        region[(world > .032) & (world < .335) & (ground > .685) & (ground < .795)] = RAMP
        if name == 'smooth':
            region[:] = np.where(world < .5, SKY, SHADOW)
        # Fixed, single-pixel reticle and segmented readout over moving surfaces.
        dx, dy = np.abs(x - width // 2), np.abs(y - height // 2)
        reticle = ((dx == 0) & (dy > 2) & (dy < 14)) | ((dy == 0) & (dx > 2) & (dx < 14))
        gauge = (u > .047) & (u < .261) & (v > .855) & (v < .886) & (x % 13 < 11)
        region[reticle | gauge] = HUD
        region[np.broadcast_to((v < .042) | (v > .949), region.shape)] = BARS
        yield rows, region, x, y, world, ground, face, haze


def masks(name, width=643, height=367, phase=0):
    phase = _pan(width, height, phase)
    labels = np.empty((height, width), dtype=np.uint8)
    for rows, region, *_ in _strips(name, width, height, phase):
        labels[rows] = region
    return {key: labels == i for i, key in enumerate(REGIONS)}


def pair(name, width=643, height=367, bits=8, phase=0):
    if bits not in (8, 10):
        raise ValueError(bits)
    top = (1 << bits) - 1
    phase = _pan(width, height, phase)
    frame = np.empty((height, width, 3), dtype=np.uint8 if bits == 8 else np.uint16)
    answer = np.empty_like(frame)
    palette = _BASE.copy()
    error = _BIAS * (1 << (bits - 8))
    if name == 'sunset':
        palette[SKY] = [206, 143, 98]
        palette[[SKIN, ARMOR, SHADOW]] += [16, -4, -12]
        error[[SKY, SKIN, ARMOR]] *= -1
    if bits == 10:
        error += np.sign(error) * [1, 2, 3]  # include offsets that cannot be expressed on an 8-bit lattice

    for rows, r, x, y, u, v, face, haze in _strips(name, width, height, phase):
        light = 9 * haze + 8 * np.sin(u * 57 + v * 14)
        light = np.where(r == SKY, 31 * v + 6 * haze, light)
        light = np.where(r == DARK, 6 * haze, light)
        light = np.where(r == SKIN, 29 - 47 * face + 8 * haze, light)
        light = np.where(r == ARMOR, 33 * np.cos(42 * u + 4 * v) - 18 * v, light)
        light = np.where(r == FOG, 11 * haze - 7 * v, light)
        light = np.where((r >= HUD), 0, light)
        rgb = palette[r] + light[..., None]
        if name == 'smooth':
            gradient = 40 + 138 * u + 35 * v
            rgb[r < HUD] = (gradient[..., None] + [5, -4, 9])[r < HUD]
        f = np.rint(rgb * (top / 255)).astype(np.int16)
        # Unit steps in the game ramp, alternating one-code weave only in the NR plate inset.
        wave = 16 - np.abs(((x + 3 * phase) % 64) - 32)
        f += np.where(r == RAMP, wave, 0).astype(np.int16)[..., None]
        a = f + error[r]
        weave = ((x - 2 * phase) ^ y) & 1
        a += np.where(r == DETAIL, weave, 0).astype(np.int16)[..., None]
        if name == 'conflict':
            # Every pair of active neighbours demands opposite offsets in every channel.
            sign = np.where((r == BARS) | (r == HUD), 0, 2 * weave - 1)
            a = f + sign[..., None] * [5, -7, 3]
        elif name == 'identity':
            a = f
        # A bad palette must fail loudly. Clipping or unsigned wrap would alter the intended residual.
        assert min(f.min(), a.min()) >= 0 and max(f.max(), a.max()) <= top
        frame[rows], answer[rows] = f, a
    return frame, answer


# Dark, lit and unaltered materials. The NR-like grade lifts the floor, dims highlights
# and pulls warm and cool colours toward grey. A separate weave exists only in the answer.
EXTRA = ('torch', 'neon', 'frost')
_GRADES = {
    'torch': ([[24, 29, 40], [201, 149, 104], [79, 75, 68]], [[9, 6, 3], [-17, -11, -6]]),
    'neon': ([[17, 28, 103], [208, 81, 37], [73, 51, 69]], [[8, 6, -6], [-17, -6, 6]]),
    'frost': ([[19, 31, 48], [170, 195, 225], [83, 104, 116]], [[9, 7, 5], [-9, -13, -18]]),
}


def extra_pair(name, width=643, height=367, bits=8, phase=0):
    """Three layered positive controls. Both arrays are integer SDR, with the same layout as pair()."""
    if name not in EXTRA or width < 1 or height < 1 or bits not in (8, 10):
        raise ValueError((name, width, height, bits))
    colours, drift = _GRADES[name]
    palette = np.asarray(colours, np.float32)
    offsets = np.asarray([*drift, [0, 0, 0]], np.int16)
    if bits == 10:
        offsets = offsets * 4 + np.sign(offsets)
    p = _pan(width, height, phase)
    frame = np.empty((height, width, 3), dtype=np.uint8 if bits == 8 else np.uint16)
    answer = np.empty_like(frame)
    x = np.arange(width, dtype=np.int32)[None, :] + 3 * p
    u = (x.astype(np.float32) + .5) / width
    for start in range(0, height, 128):
        rows = slice(start, min(height, start + 128))
        y = np.arange(rows.start, rows.stop, dtype=np.int32)[:, None] + p
        v = (y.astype(np.float32) + .5) / height
        # A nearer silhouette pans in the opposite direction to the background.
        dx = u - .565 - 5 * p / width + .006 * np.sin(51 * v)
        dy = v - p / height
        head = ((dx + .019) / .085)**2 + ((dy - .298) / .161)**2 < 1
        coat = (dy > .417 + .73 * np.abs(dx)) & (np.abs(dx) < .15 + .09 * dy + .01 * np.cos(38 * dy))
        figure = head | coat
        hair = head & ((dy < .237 + .021 * np.cos(83 * dx)) | (dx > .032))
        if name == 'torch':
            # Stone arch, a sleeve and a windblown flame.
            arch = ((u - .843) / .122)**2 + (np.maximum(.43 - v, 0) / .29)**2
            torch = u - .282 + .019 * np.sin(29 * v)
            fire = (torch / .067)**2 + ((v - .31) / .17)**2 < 1
            sleeve = (u > .26) & (u < .51) & (np.abs(v - .37 - .54 * u) < .062)
            lit = figure | fire | sleeve
            neutral = (arch < 1) | (np.abs(u - .286) < .012) & (v > .38)
        elif name == 'neon':
            # Red sign and its broken reflection beneath a cool foreground silhouette.
            sign = (u > .078) & (u < .802) & (v > .126 + .093 * u) & (v < .606 - .13 * u)
            water = (v > .723) & (np.abs(u - .27 + .047 * np.sin(107 * v)) < .13)
            lit = (sign | water) & ~figure
            neutral = ((u > .813) & (v > .224 + .074 * np.sin(33 * u))) | (figure & (dy > .79))
        else:
            # Snow through a pass with a dark foreground ridge and a nearer cool rock shelf.
            ridge = .626 + .113 * np.sin(11 * u) + .057 * np.cos(31 * u) + .013 * np.sin(111 * u)
            lit = (v < ridge) & ~figure
            neutral = (v > .763 + .165 * np.cos(7 * u) + .033 * np.sin(37 * u)) & ~figure
        material = np.where(lit, 1, np.where(neutral, 2, 0)).astype(np.uint8)

        # Mortar seams, grain and oblique fabric folds vary inside the three colour grades.
        joint = ((v * 13) % 1 < .06) | ((u * 8 + .5 * (np.floor(v * 13) % 2)) % 1 < .035)
        grain = (((17 * x + 37 * y) ^ (x * y)) % 11 - 5).astype(np.float32) * .32
        shade = 3 * np.sin(16 * u + 9 * v) + 2 * np.cos(27 * v) + grain
        if name == 'torch':
            shade -= 4 * (joint & ~lit)
        shade = np.where(coat, 5 * np.sin(89 * dx + 11 * dy) + grain, shade)
        shade = np.where(hair, -7, shade * np.where(lit, 1.8, 1.).astype(np.float32))
        rgb = palette[material] + shade[..., None] * np.array([1., .88, .73], np.float32)
        f = np.rint(rgb * (((1 << bits) - 1) / 255)).astype(np.int16)
        strand = hair & ((x - 5 * p + (y - p) // 4) % 5 == 0)
        a = f + offsets[material] + strand[..., None]
        assert min(f.min(), a.min()) >= 0 and max(f.max(), a.max()) < (1 << bits)
        frame[rows], answer[rows] = f, a
    return frame, answer


def relief(width=643, height=367, bits=8, phase=0):
    """Positive control: a textured blue relief, a neutral surround and a bright panel.
    Preserve one native code of fine NR-only engraving as the relief moves. Opposite
    channel biases on the two sides prohibit a common correction of the whole image.
    """
    if bits not in (8, 10) or width <= 0 or height <= 0:
        raise ValueError((width, height, bits))
    s = 1 << (bits - 8)
    p = _pan(width, height, phase)
    f = np.empty((height, width, 3), np.uint8 if bits == 8 else np.uint16)
    a = np.empty_like(f)
    x = np.arange(width, dtype=np.int32)[None, :] - p
    for row in range(0, height, 128):
        sl = slice(row, min(height, row+128))
        y = np.arange(sl.start, sl.stop, dtype=np.int32)[:, None] + p
        mask = x < width * (.431 + .062 * np.cos(13 * y / height))
        panel = np.broadcast_to(x > width * .711, mask.shape)
        height_map = (((x//4 + y//3) % 11) - 5) * s
        etch = ((x ^ (3*y)) % 5 == 0).astype(np.int32)
        ref = np.where(mask[..., None], np.array([27, 38, 64])*s + height_map[..., None],
                       np.where(panel[..., None], np.array([213, 203, 182])*s, np.array([111, 112, 115])*s))
        f[sl] = ref
        a[sl] = ref + np.where(mask, 8*s+etch, np.where(panel, -8*s, 0))[..., None]
    return f, a
