"""Exploratory repair using the same precomputed corrupted network records."""
import time
import numpy as np
from pathlib import Path
import evaluate as e
from subpixel import recover
from balanced import refine
from gate import track,local_style

def replacement(k,mode,case,c):
    with np.load(e.cache(k,mode,case)) as z:s=z['sade'].astype('f')
    x=c['x']
    raw=e.vector(c,k,case)
    hit,filtered=recover(x,raw)
    age=track(hit,filtered)
    result=[]
    for base in s:
        local=local_style(x,filtered,base,age)
        out=refine(x,filtered,base,age,local)
        assert not np.any(((age==0)|(age>2))&np.any(out!=base,axis=-1))
        result.append(dict(Sade=base,Recover=out))
    return result

def main():
    e.inputs=replacement
    todo=[(60,'noise'),(61,'noise'),(64,'half'),(65,'half')]
    while todo:
        for k,case in todo.copy():
            if not e.cache(k,'empty',case).exists():continue
            print(time.strftime('%T'),k,case,flush=True)
            e.write(Path(f'v2/rows/recover{k}.csv'),e.compute(k,case))
            todo.remove((k,case))
        if todo:time.sleep(3)
if __name__=='__main__':main()
