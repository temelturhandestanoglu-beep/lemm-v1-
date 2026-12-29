"""Optional Windows hardware-only microbenchmark. Values in us, not game timings."""
import argparse
import json
from pathlib import Path
import re
import statistics
import sys
import tempfile

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import dispatch, dump, require
from scenes import bench

MODES = {'reference': (1,False), 'compact2':(2,False), 'compact4':(4,False),
         'exact2':(2,True), 'exact4':(4,True)}


def order():
    # Two rotations per position and direction. No per-mode warm/cold bias.
    modes = list(MODES)
    for k in range(len(modes)):
        row = modes[k:]+modes[:k]
        yield row
        yield row[::-1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('exe', type=Path)
    p.add_argument('report', type=Path)
    args = p.parse_args()
    require(not args.report.exists(),'choose an unused output path')
    data={'unit':'dispatch_us', 'source':'procedural, no game, no NR, no FG', 'trials':[]}
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for w,h in ((2560,1440),(3840,2160)):
            dump(folder/'in.bin',w,h,5,bench(w,h))
            for i,sequence in enumerate(order()):
                for label in sequence:
                    k,flag = MODES[label]
                    path,log = dispatch(args.exe.resolve(),folder,k,hardware=True,lossless=flag)
                    device = next(x for x in log.splitlines() if x.startswith('device='))
                    require(device==data.setdefault('adapter',device),'adapter changed')
                    raw = re.findall(r'frame=(\d+) continuous=(\d) dispatch_us=([0-9.]+)',log)
                    require([(int(t),int(c)) for t,c,_ in raw]==[(0,0),(1,1),(2,1),(3,1),(4,1)],'missing frames')
                    require(path.stat().st_size==w*h*8*5,'output truncated')
                    timings=[float(v) for _,_,v in raw]
                    require(all(np.isfinite(t) and t>0 for t in timings),'bad timestamp')
                    # The same direct queue times only the dispatch. Reset + first
                    # history use are always excluded, not selected post hoc.
                    data['trials'].append(dict(height=h,run=i,order=sequence,variant=label,
                        dispatch_us=timings,median_us=statistics.median(timings[2:])))
                    print(h,i,label,timings,flush=True)
    for h in (1440,2160):
        for label in MODES:
            samples=[r['median_us'] for r in data['trials'] if r['height']==h and r['variant']==label]
            print(h,label,'median of 10 trial medians (us)',statistics.median(samples))
    with args.report.open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2)


if __name__=='__main__':
    main()
