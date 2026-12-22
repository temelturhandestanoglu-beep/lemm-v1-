"""Separate two-stream diagnostic. No change to the frozen single-stream rule."""
import time
import numpy as np
import measure as M
from gate import detect,track
from stress import _flow
orig=M.fast

def dual(k,mode,c,ph):
    base=orig(k,mode,c,ph)
    a=base['Sade']
    extra=M.control(k,mode,c)['Extra']
    mv=_flow(c)
    age=track(detect(c['x'],mv),mv)
    take=(age>0)&(age<=2)
    result=np.where(take[...,None],extra,a).astype('f2').astype('f')
    assert np.array_equal(result[~take],a[~take])
    return {'Sade':a,'CiftAkis':result}

def main():
    M.fast=dual
    for k in M.KEYS:
        while not (M.CACHE/f'zero_twin{k}.npz').exists():time.sleep(5)
        print(time.strftime('%T'),k,flush=True)
        rows=[z for ph in (0,1) for z in M.measure(k,ph)]
        M.write(M.Path('lab/rows')/f'dual{k}.csv',rows)

if __name__=='__main__':main()
