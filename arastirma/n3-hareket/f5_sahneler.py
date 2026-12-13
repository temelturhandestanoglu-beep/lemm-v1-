"""Parallax and appearance controls. Only 8-bit images go to the estimators."""
import numpy as np

SCENES = ('walk', 'side', 'mixed', 'flat', 'dark', 'fog', 'repeat', 'hud', 'holdout')


def _pose(n, name, t):
    if name == 'walk':
        x, z, yaw, pitch = 0., .16*t, 0., -5.
    elif name == 'side':
        x, z, yaw, pitch = -.7+.14*t, 0., 0., -5.
    elif name == 'holdout':
        x, z = .60*np.cos(.28*t), .11*t
        yaw, pitch = 12*np.sin(.37*t), -6+2*np.sin(.43*t)
    else:
        x, z = -.55+.105*t, .10*t
        yaw, pitch = [-8, -7, -5, -2, 2, 5, 5, 3, 0, -4, -6][t], -5+.25*np.sin(t)
    return np.array([x, 1.6, -5+z]), n.rot(np.deg2rad(yaw), np.deg2rad(pitch))


def _room(n, held):
    room = n.oda(hareketli=(8, (-.115 if held else .093, 0, 0)))
    room.kutular[8] = (np.array([-.05 if held else -.95, 0, 1.5]),
                       np.array([.95 if held else .05, 1.45, 2.5]))
    for x, z in ((-1.5, -1.6), (1.3, -.7)):
        room.kutular.append((np.array([x, 0., z]), np.array([x+.32, 2.45, z+.4])))
    return room


def _overlay(n):
    y, x = np.indices((n.H, n.W))
    mask = n.hud_maske()
    mask |= (y >= 218) & (y < 236) & (x > 145) & (x < 335) & ((x % 8) < 5)
    return mask, np.where((x//3 + y//4) % 2 == 0, 245, 48)


def _render(n, room, name, t, pose):
    points, depth, obj = n._isin_izle(room, t, pose)
    luma = np.zeros_like(depth)
    for dx, dy in ((-.25, -.25), (.25, -.25), (-.25, .25), (.25, .25)):
        p, z, ids = n._isin_izle(room, t, pose, dx, dy)
        sample = n._doku(room, t, p, ids)
        if name == 'flat':
            sample = np.where(ids == 8, sample, .22 + .047*ids)
        if name in ('repeat', 'holdout'):
            pattern = np.floor(4*p[..., 0])+np.floor(4*p[..., 2])+np.floor(4*p[..., 1])
            repeated = .26+.46*(pattern % 2)
            change = ids != 8 if name == 'repeat' else (ids == 0) | (ids == 1)
            sample = np.where(change & (ids >= 0), repeated, sample)
        if name in ('fog', 'holdout'):
            sample = .63 + (sample - .63)*np.exp(-.17*z)
        if name == 'dark':
            sample = .006+.11*sample**1.6
        if name == 'holdout':
            sample = (.29+.04*np.sin(.8*t))*sample
        luma += .25*sample
    image = np.rint(luma.clip(0, 1)*255).astype('u1')
    return image, points, depth, obj


def sequence(n, name):
    """Ground truth is current-to-previous. Depth and labels are scoring-only."""
    if name not in SCENES or (n.W, n.H) != (480, 272):
        raise ValueError('Expected a known 480x272 control')
    room = _room(n, name == 'holdout')
    frames, truth, depths = [], [], []
    overlay = name in ('hud', 'holdout')
    mask, hud = _overlay(n)
    y, x = np.indices((n.H, n.W))
    for t in range(15 if name == 'holdout' else 11):
        pose = _pose(n, name, t)
        image, points, depth, ids = _render(n, room, name, t, pose)
        if overlay:
            image[mask] = hud[mask]
        if t:
            gt, visible = n.gercek_hareket(room, t, pose, old_pose, points, ids, old_depth)
            if overlay:
                u = np.rint(np.nan_to_num(x+gt[..., 0])).clip(0, n.W-1).astype(int)
                v = np.rint(np.nan_to_num(y+gt[..., 1])).clip(0, n.H-1).astype(int)
                visible = (visible & ~mask[v, u]) | mask
                gt[mask] = 0
                ids[mask] = -2
            truth.append((gt, visible, ids))
            depths.append(depth)
        frames.append(image)
        old_pose, old_depth = pose, depth
    return frames, truth, depths


def archive(n, render, folder, output):
    """Archive raw F5 only, never H1 output or the scene's answer key."""
    for name in SCENES:
        frames, _, _ = sequence(n, name)
        fields = np.array([raw for raw, _ in render(folder, frames, True)], '<f2')
        if fields.shape != (len(frames), n.H, n.W, 2) or not np.isfinite(fields).all():
            raise ValueError(f'Invalid F5 field: {name}')
        if not np.any(fields[1:]):
            raise ValueError(f'No F5 activity: {name}')
        np.savez_compressed(output / (name+'.npz'), frames=frames, flow=fields)
        print('F5 parallax control', name, fields.shape, flush=True)
