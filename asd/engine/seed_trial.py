"""Read held-out ordinals and exercise the same C++ governor as the CPU lab.

A tick is one simulated millisecond. Only synthetic constant load is varied.
No driver execution, queue changes, FG frames, install or game timing.
"""
from itertools import product
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rogue_replay as rr


def cases(source,target):
    order=rr.plan(source,'early')
    # Freeze ranking and end of the launch window before reading target data.
    deadline=max(r.first for r in source if 0<r.first<=60)
    if not 1<=len(order)<=32:
        raise ValueError('no bounded plan')
    actual={r.identity:r.first for r in target if r.first<=60}
    arrivals=[actual.get(k,61) for k in order]
    early=sum(1<<i for i,t in enumerate(arrivals) if 0<t<=60)
    opening=sum(1<<i for i,t in enumerate(arrivals) if t==0)
    graphics=sum(1<<i for i,k in enumerate(order) if k[0]=='graphics')
    for lead,fps,cost,busy in product((0,250,500,1000),(30,60),(2,8,32),(30,60,75,90)):
        yield [len(order),lead,fps,cost,busy,deadline,*arrivals],(early,opening,graphics)


def reference(row):
    """Independent event replay for these four constant loads only."""
    n,lead,fps,cost,busy,end,*frames=row
    limit={30:6,60:3,75:1,90:0}[busy]
    demand=[lead+1000*f//fps if f<=60 else None for f in frames]
    busy_until=issued=used=late=0
    # Two valid 100ms load samples are required for the first increase.
    stop=lead+1000*end//fps
    for window in range(200,stop,100):
        for _ in range(limit):
            now=max(window,busy_until)
            if now>=window+100 or now+cost>=stop:
                break
            index=next((i for i in range(n) if not issued&(1<<i)
                        and (demand[i] is None or demand[i]>now)),None)
            if index is None:
                return issued,used,late
            issued|=1<<index
            busy_until=now+cost
            if demand[index] is not None:
                if demand[index]>busy_until:
                    used|=1<<index
                else:
                    late|=1<<index
    return issued,used,late


def trial(exe,root):
    a,b=rr.rogue_pair.load(root)
    for label,source,target in (('forward',a,b),('reverse',b,a)):
        items=list(cases(source,target))
        data=''.join(' '.join(map(str,row))+'\n' for row,_ in items)
        out=subprocess.run([exe,'replay'],text=True,input=data,capture_output=True,check=True,
                           timeout=30).stdout.splitlines()
        if len(out)!=len(items):
            raise ValueError('missing result')
        for (row,(early,opening,graphics)),line in zip(items,out):
            n,lead,fps,cost,busy,end=row[:6]
            started,used,late=map(int,line.split())
            if (started,used,late)!=reference(row):
                raise ValueError('sample-by-sample replay disagrees with window accounting')
            if (not 0<=started<1<<n or used&~started or late&~started or late&used or
                    used&~(early|opening) or busy==90 and started):
                raise ValueError('inconsistent mask')
            size=int.bit_count
            print(f'SEED {label} n={n} source_end={end} lead={lead} fps={fps} cost={cost} busy={busy}'
                  f' started={size(started)} opening={size(used&opening)} early={size(used&early)}'
                  f' graphics_early={size(used&early&graphics)} late={size(late)}'
                  f' unused={size(started&~(used|late))}')
    print('SEED PASS pairs=2 cases=192 load=synthetic ms=assumed game=0 hardware=0')


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('Expected path to compiled test_seed_window and rogue_pair input folder')
    trial(Path(sys.argv[1]).resolve(),sys.argv[2])
