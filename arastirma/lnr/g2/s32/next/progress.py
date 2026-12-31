"""Transfer the verified paired-illumination intervention to the natural-scene R32 meter."""
from contextlib import contextmanager
import json
import intervention as it
import pipeline as queue
from train import digest

# Frozen parent. Train only film. R40 changes the paired loss, R41 adds null pairs.
TRIALS={'r40':(.6,0.),'r41':(.6,2.)}
ORDER=[(name,seed) for seed in (391,947,2027) for name in TRIALS]

@contextmanager
def recipe():
    prev=it.PARENT,it.JOBS,it.SOURCES
    try:
        it.PARENT=it.r.HERE/'models/r32.lnr'
        it.JOBS=TRIALS
        it.SOURCES=[*it.SOURCES,'pipeline.py','progress.py']
        yield
    finally:it.PARENT,it.JOBS,it.SOURCES=prev

def run(one=False):
    with recipe():
        work=it.r.WORK/'paired'/it.key()
        rows=[]
        while True:
            result=queue.advance(work,queue=ORDER)
            rows.append(result)
            if one or result['status']!='measured':break
        return dict(recipe=it.key(),jobs=rows,accepted=False,
                    external=['verified R/R2','Windows x64 RX 9070 XT','independent physical session logs'])
