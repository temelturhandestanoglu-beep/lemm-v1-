"""Generate the paired SDR inputs of an independent, procedural motion check."""
import argparse
from pathlib import Path

import numpy as np

if __package__:
    from .holdout import N, F, H, W, CUTS
else:
    from holdout import N, F, H, W, CUTS


NAMES = ('control', 'shutter', 'crossing', 'reticle', 'zoom',
         'shadow', 'night', 'glare', 'pulse')
Y, X = np.mgrid[:H, :W]
U, V = X-W/2, Y-H/2
ZERO = np.zeros((H, W, 2))


def layer(t, pose):
    """Map screen pixels to object space and back into the previous frame."""
    x, y, angle, scale = pose(t)
    ox, oy, rotation, old_scale = pose(t-1)
    u = ((U-x)*np.cos(angle) + (V-y)*np.sin(angle))/scale
    v = ((V-y)*np.cos(angle) - (U-x)*np.sin(angle))/scale
    prev_x = ox + old_scale*(u*np.cos(rotation) - v*np.sin(rotation))
    prev_y = oy + old_scale*(u*np.sin(rotation) + v*np.cos(rotation))
    return u, v, np.stack([prev_x-U, prev_y-V], axis=-1)


def band(distance, width=1.):
    """Coverage from an approximate signed distance in pixels."""
    return np.clip(.5-distance/width, 0, 1)


def rgba(colour):
    image = np.empty((H, W, 4), dtype='u1')
    image[..., :3] = np.clip(np.rint(colour), 0, 255)
    image[..., 3] = 255
    return image


def draw(index, frame):
    scene = NAMES[index]
    t = frame-int(CUTS[index])
    change = index != 0 and t < 0
    if scene == 'reticle':
        camera = lambda k: (-3.3*k, .625*k, 0., 1.)
    elif scene == 'zoom':
        camera = lambda k: (1.2*k, -.5*k, -.014*k, 1.035**k)
    elif scene == 'crossing':
        camera = lambda k: (2*k, -k, 0., 1.)
    else:
        camera = lambda k: (0., 0., 0., 1.)
    u, v, mv = layer(t, camera)
    grain = np.sin(u*.44 + np.sin(v*.18)) + np.cos(.37*v-.09*u)
    surface = (np.sin((u+v)*.065) + .32*grain + .14*np.cos(u*1.35+v*.91))
    colour = [100.,130.,117.] + surface[...,None]*[28.,40.,27.]
    if scene == 'night':
        colour = [8.,12.,23.] + surface[...,None]*[3.,6.,8.]
    if scene == 'glare':
        colour = [201.,195.,169.] + surface[...,None]*[42.,36.,26.]
    a, b = colour, colour
    z = .81 + .04*np.tanh(v/60.)

    def paint(alpha, rgb, difference, velocity, depth):
        nonlocal a, b, mv, z
        coverage = alpha[..., None]
        a = a*(1-coverage) + coverage*rgb
        b = b*(1-coverage) + coverage*(rgb+difference if change else rgb)
        solid = alpha >= .5
        mv = np.where(solid[...,None], velocity, mv)
        z = np.where(solid, depth, z)

    if scene in ('control', 'shutter'):
        x, y, flow = layer(t, lambda k: (11*k-4, 0., 0., 1.))
        blade = np.maximum(abs(x)-40., abs(y)-59.)
        slits = np.minimum(abs((y+4)%17-8)-1., 29.-abs(x))
        gate = band(np.maximum(blade, -slits))
        paint(gate, [177.,89.,52.] + np.sin(y*.37)[...,None]*[12.,9.,7.],
              [-57.,12.,64.], flow, .27)
    elif scene == 'crossing':
        for direction, depth in ((1,.51), (-1,.19)):
            x, y, flow = layer(t, lambda k: (direction*(8*k+4), direction*16+k, 0., 1.))
            contour = np.hypot(np.maximum(abs(x)-29,0), np.maximum(abs(y)-16,0))-9
            rgb = [157.,132.,99.] + np.sin((x+direction*y)*.16)[...,None]*[32.,44.,12.]
            paint(band(contour), rgb, [32.*direction,-28.,24.], flow, depth)
    elif scene == 'reticle':
        x, y, flow = layer(t, lambda k: (5.2*k, -1.2*k, .02*k, 1.))
        mast = np.minimum(abs(x-.28*y)-6., np.maximum(abs(y+22)-3., abs(x)-39.))
        paint(band(mast), np.array([48.,67.,83.]), [49.,-16.,30.], flow, .36)
        ring = np.abs(np.hypot(U-3,V+5)-19.)-.86
        dash = np.maximum(abs(V+5)-1., abs(U-3)-6.)
        paint(band(np.minimum(ring,dash)), np.array([236.,229.,135.]), [0.,0.,0.], ZERO, .07)
    elif scene == 'zoom':
        x, y, flow = layer(t, lambda k: (-2.7*k, 1.7*k, .036*k, 1.062**k))
        hoop = np.abs(np.hypot(x,y)-46.)-4.8
        spokes = np.maximum(np.minimum(abs(x),abs(y))-1.6, np.hypot(x,y)-46.)
        paint(band(np.minimum(hoop,spokes)), np.array([97.,101.,132.]), [22.,-13.,-8.], flow, .38)
    elif scene == 'shadow':
        # A moving cast shadow on a stationary surface has no object velocity.
        shade = .62*band(abs(U+.42*V-6.45*t)-21., 16.)
        paint(shade, colour*.34, np.array([9.,11.,15.]), ZERO, z)
    elif scene == 'night':
        x, y, flow = layer(t, lambda k: (3.4*k, 6*np.sin(k*.43), -.05*k, 1.))
        silhouette = np.minimum(np.hypot(x,y+24.)-13., np.hypot(x*.78,y*.47-9.)-19.)
        paint(band(silhouette), np.array([3.,5.,10.]), [5.,3.,2.], flow, .32)
    elif scene == 'glare':
        x, y, flow = layer(t, lambda k: (-7*k, 3*k, 0., 1.))
        glint = np.exp(-((x*.8)**2+(y-x*.32)**2)/674.)
        paint(glint, np.array([380.,298.,188.]), [-82.,12.,83.], flow, .42)
    elif scene == 'pulse':
        # Emissive slats change brightness independently of their geometry.
        rail = np.maximum(abs(U)-76., np.maximum(abs(V)-52., abs((U+8)%19-9)-5.))
        light = 126.+83.*np.cos(.83*t+np.floor((U+8)/19)*.71)
        paint(band(rail), light[...,None]*[.75,.91,1.12], [12.,-19.,6.], ZERO, .52)
    if frame == 0:
        mv = ZERO
    return rgba(a), rgba(b), mv.astype('<f2'), z.astype('<f4')


def emit(stream):
    assert len(NAMES) == N
    for i, cut in enumerate(CUTS):
        for f in range(F):
            a, b, mv, depth = draw(i, f)
            expected = i == 0 or f >= cut
            if np.array_equal(a,b) != expected:
                raise ValueError(f'Invalid RGB pair at {NAMES[i]} frame {f}')
            if not (np.isfinite(mv).all() and np.isfinite(depth).all()):
                raise ValueError(f'Invalid guide at {NAMES[i]} frame {f}')
            assert mv.shape == (H,W,2) and depth.shape == (H,W)
            for plane in (a,b,mv,depth):
                stream.write(plane.tobytes())


def generate(path):
    """Write the same [scene, frame, RGBA8 A, RGBA8 B, motion RG16F, depth R32F] layout."""
    with Path(path).open('wb') as stream:
        emit(stream)
        if stream.tell() != N*F*W*H*16:
            raise RuntimeError('Incomplete frame file')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    generate(args.path)
    print(f'{args.path}  {N} scenes x {F} frames x {W}x{H}  cuts={CUTS.tolist()}')
