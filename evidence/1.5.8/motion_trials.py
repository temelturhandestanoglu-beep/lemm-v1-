"""Evaluate an optional endpoint-only motion estimate before considering production integration."""
import argparse
import json
from pathlib import Path
import runpy
import sys
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

p = argparse.ArgumentParser()
p.add_argument('--scenes', type=Path, required=True)
p.add_argument('--outputs', type=Path, required=True)
args = p.parse_args()
scenes = args.scenes.resolve()
outputs = args.outputs.resolve()

for line in (outputs/'res-ghost.log').read_text().splitlines():
    row=json.loads(line)
    case,dx=row['case'],row['step_px']
    if case=='no-motion': continue
    path=outputs/f'out-{case}-{dx}-normal-2-0.5.bin'
    sys.argv=[str(scenes),'score','--case',case,'--dx',str(dx),'--out',str(path)]
    import contextlib,io
    with contextlib.redirect_stdout(io.StringIO()):
        state=runpy.run_path(str(scenes),run_name="__main__")
    frames=[state['frame'](t)[1][:,:,0] for t in (0,1)]
    # A horizontal 15x15 block search, appropriate for the horizontal test scenes.
    # All estimation samples and search limits are fixed across images.
    def find_translation(left, right, x, y):
        radius, extent = 7, 64
        patch = left[y-radius:y+radius+1,x-radius:x+radius+1].astype(np.int16)
        region = right[y-radius:y+radius+1,x-extent-radius:x+extent+radius+1]
        options = sliding_window_view(region,2*radius+1,axis=1)
        costs = np.abs(options.astype(np.int16)-patch[:,None,:]).mean(axis=(0,2))
        best = int(costs.argmin())
        separated = np.abs(np.arange(len(costs))-best) > 1
        margin = costs[separated].min()-costs[best]
        return best-extent, margin>=2 and costs[best]<=12
    fg = state['frame'](0)[0]
    eligible_fg = eligible_bg = bad_fg = bad_bg = total_fg = 0
    for y in range(365,716,19):
        for x in range(680,981,9):
            dx0,ok=find_translation(frames[0],frames[1],x,y)
            dx1,back_ok=find_translation(frames[1],frames[0],x+dx0,y)
            is_fg=bool(fg[y,x]);total_fg+=is_fg
            if not(ok and back_ok and abs(dx0+dx1)<=1): continue
            eligible_fg+=is_fg;eligible_bg+=not is_fg
            error=abs(dx0-(dx if is_fg else 0))>1
            bad_fg+=is_fg and error;bad_bg+=(not is_fg) and error
    print(json.dumps(dict(case=case,dx=dx,eligible_foreground=eligible_fg,total_foreground=total_fg,
                          bad_foreground=bad_fg,eligible_background=eligible_bg,bad_background=bad_bg)),flush=True)
