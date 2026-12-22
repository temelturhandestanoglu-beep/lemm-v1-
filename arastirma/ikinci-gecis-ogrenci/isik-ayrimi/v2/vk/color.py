"""Replay frozen balanced.refine on object clips, using both cached Sade phases.
source v2/env.sh
OPENBLAS_NUM_THREADS=1 taskset -c 8 python -B v2/vk/color.py >v2/vk/color.csv

CPU local_style is the local input. Verify robust + transported age independently
against motion.comp before passing them into the colour replay. Motion stress on
40 keeps the exact saved Sade baseline fixed. This tests numerical parity only.
"""
from pathlib import Path
import csv
import sys
import cv2
import numpy as np

from alternating.scenes import scene as legacy
from holdout import scene
from gate import track, local_style
from inputs import vector
from motion import robust
from balanced import refine
from verify import device, HERE, SHAPE

SCENES = (26,27,43,45,47,40,41,42,44,46)


def check(out, k, case, phase, cpu, vk, age, motion_errors):
    assert vk.shape == cpu.shape == (*SHAPE,3)
    assert np.isfinite(vk).all() and vk.min() >= 0 and vk.max() <= 1
    a,b = cpu.astype('f2'), vk.astype('f2')
    assert np.array_equal(a,cpu) and np.array_equal(b,vk)
    # One adjacent half-precision step on active samples; exact elsewhere.
    # Treat either signed zero as numeric zero before measuring the distance.
    steps = np.abs(np.abs(a).view('u2').astype('i') - np.abs(b).view('u2').astype('i'))
    active = ((age == 1) | (age == 2))[...,None]
    over = np.count_nonzero(steps > active)
    maximum = float(np.abs(cpu-vk).max())
    out.writerow([k,case,phase,motion_errors,cpu.size,int(active.sum())*3,
                  np.count_nonzero(steps),maximum,int(steps.max()),1,over])
    sys.stdout.flush()
    return over + motion_errors


def main():
    cv2.setNumThreads(1)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['scene','motion','phase','motion_age_errors','rgb_scalars','active_scalars',
                  'different','max_abs','max_fp16_steps','active_tolerance_steps','over_tolerance'])
    motion_stages = [(0,0,10), (1,1,9)] + [(2,t,1) for t in range(1,10)]
    color_stages = [(0,t,1) for t in range(10)]
    failures = 0
    with device(HERE/'motion.comp', (5,3,0,4), motion_stages) as motion_vk, \
         device(HERE/'color.comp', (12,0,3,3), color_stages) as color_vk:
        pairs = [(k,'exact') for k in SCENES] + [(40,'noise'),(40,'half')]
        for k,case in pairs:
            c = scene(k) if k >= 40 else legacy(k,repo=Path('.'))
            path = Path('lab/cache' if k >= 40 else 'bol/live') / f'obj{k}.npz'
            with np.load(path) as z:
                baselines = z['frames'][:,1,:10].astype('f')
            x = c['x']
            mv = vector(c,k,case)
            hit,filtered = robust(x,mv)
            age = track(hit,filtered)
            raw = motion_vk(x,mv)
            errors = sum(np.count_nonzero(a!=b) for a,b in [
                (raw[:2].view('f').transpose(1,2,3,0),filtered),
                (raw[2],hit), (raw[3],age)])
            del raw
            for phase,sade in enumerate(baselines):
                local = local_style(x,filtered,sade,age)
                cpu = refine(x,filtered,sade,age,local)
                vk = color_vk(x,filtered,sade,age[...,None].astype('u4'),local)
                vk = vk.view('f').transpose(1,2,3,0)
                failures += check(out,k,case,phase,cpu,vk,age,errors)
                del local,cpu,vk
    if failures:
        raise SystemExit('motion or colour parity failed')


if __name__ == '__main__':
    main()
