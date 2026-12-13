"""Frozen ROI definitions for the XeFG extremes experiment. Scores depend on reference geometry, never test output."""
from pathlib import Path
import csv
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extremes import s, cross, NAME, digest


def half_project(t, labels, endpoint):
    """Project a half-step visible point into an endpoint. Nearest surface ID, screen entry separated."""
    pose = s.pose
    a, b = pose(NAME, t-1), pose(NAME, t)
    yaw = np.deg2rad((s.YAW[t-1] + s.YAW[t])*.5)
    ch, sh = np.float32(np.cos(yaw)), np.float32(np.sin(yaw))
    xh, zh = (a[2]+b[2])*.5, (a[3]+b[3])*.5
    c, sn, x0, z0 = pose(NAME, endpoint)
    ids = s.labels(NAME, endpoint)
    # -3 screen exterior, -2 HUD, 0..3 scene layers.
    hit = np.full_like(labels, -3)
    for i, z in enumerate(s.WORLD):
        depth = (np.float32(z)-zh) / (ch-sh*s.X)
        x = xh + (ch*s.X+sh)*depth - x0
        if i == 2:
            x += s.actor(endpoint)-s.actor(t-.5)
        zz = np.float32(z)-z0
        d = sn*x+c*zz
        u = np.floor((c*x-sn*zz)*s.F/d+s.W/2).astype('i')
        v = np.floor(s.Y*depth*s.F/d+s.H/2).astype('i')
        select = labels == i if i < 2 else labels >= 2
        valid = select & (u >= 0) & (u < s.W) & (v >= 0) & (v < s.H)
        hit[valid] = ids[v[valid], np.broadcast_to(u, labels.shape)[valid]]
    return hit


def spread(arr, radius, fn):
    out = arr.copy()
    for axis in (0, 1):
        x, y = np.moveaxis(out, axis, 0), np.moveaxis(out.copy(), axis, 0)
        for k in range(1, radius+1):
            fn(x[k:], y[:-k], out=x[k:])
            fn(x[:-k], y[k:], out=x[:-k])
    return out


def masks(t, ids, target, images):
    left, right = half_project(t, ids, t-1), half_project(t, ids, t)
    scene = ids >= 0
    revealed = scene & (left >= 0) & (left != ids) & (right == ids)
    covered = scene & (right >= 0) & (right != ids) & (left == ids)
    border = scene & (left == -3) & (right == ids)
    low = spread(ids, 4, np.minimum)
    high = spread(ids, 4, np.maximum)
    boundary = (low >= 0) & (low != high)
    moving = boundary & (high >= 2)
    # Ghost proxy: away from the true edge on a locally flat half-step surface, an endpoint has a
    # different, high-contrast surface here. Count errors reaching halfway toward that obsolete layer.
    flat = (low == high) & scene & ((spread(target, 2, np.maximum)-spread(target, 2, np.minimum)) <= 12)
    delta = np.zeros_like(ids, dtype='i2')
    for k in (t-1, t):
        frame_ids = s.labels(NAME, k)
        d = images[k].astype('i2')-target
        take = flat & (frame_ids >= 0) & (frame_ids != ids) & (np.abs(d) >= 32) & (np.abs(d) > np.abs(delta))
        delta[take] = d[take]
    regions = dict(all=slice(None), boundary=boundary, moving_edge=moving, revealed=revealed,
                   covered=covered, entering=border, trail=delta != 0, HUD=ids == -2,
                   panel=ids == 2, thin=ids == 3, common=(left == ids) & (right == ids) & scene)
    assert not (revealed & (border | covered)).any()
    return regions, delta


def score(folder, output, history=None):
    cross.setup()
    with np.load(folder/'truth.npz') as ref:
        inputs, targets, labels = (ref[k] for k in ('inputs','target','labels'))
    data = {}
    for key in ['geometry', 'zero', 'opposite', 'f5']:
        row = json.loads((folder/(key+'.json')).read_text())
        data[key] = np.load(folder/(key+'.npz'))['frames']
        assert row['inputs'] == digest(inputs) and row['target'] == digest(targets)
        assert row['output'] == digest(data[key]) and data[key].shape == targets.shape
    if history:
        old = np.load(history/'reference.npz')
        assert np.array_equal(targets,old['frames']) and np.array_equal(labels,old['labels'])
        assert np.array_equal(inputs,np.stack(list(s.render(NAME))))
        for key in ['f5-raw','f5-guarded','ffx64-raw','ffx64-guarded']:
            data[key] = np.load(history/(key+'.npz'))['frames']
    with output.open('w',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['t','region','source','n','abs_sum','gt20','trail_hits','vs_zero_changed','vs_zero_abs_sum','vs_zero_better','vs_zero_worse'])
        for t,(ids,truth) in enumerate(zip(labels,targets),1):
            regions, delta = masks(t,ids,truth,inputs)
            zero = data['zero'][t-1].astype('i2')
            referr = np.abs(zero-truth)
            for name,frames in data.items():
                frame = frames[t-1].astype('i2')
                err = np.abs(frame-truth)
                change = np.abs(frame-zero)
                hit = (delta != 0) & (2*(frame-truth)*np.sign(delta) >= np.abs(delta))
                for region,mask in regions.items():
                    dif, e, ez = change[mask],err[mask],referr[mask]
                    writer.writerow([t,region,name,e.size,int(e.sum()),int((e>20).sum()),
                                     int(hit.sum()) if region == 'trail' else '',int((dif>0).sum()),int(dif.sum()),
                                     int((e<ez).sum()),int((e>ez).sum())])
    print('Verified',folder,len(data),'inputs',digest(inputs),flush=True)


if __name__ == '__main__':
    score(*map(Path, sys.argv[1:]))
