"""Validate both cohort-dependent empty V3 peak coordinates without modifying either record."""
from copy import deepcopy
import json,sys
import numpy as np
import lockpaired as paired
from summary import E,read,sha

def empty(doc):
    # veil.events calls extrema only when a method has an added event in this case.
    # V3 itself has none. argmax of its all-zero column takes the first masked pixel.
    assert doc['names'][0]=='V3'
    rows=[v['fp16_rgb8']['off2']['new_step'] for v in doc['cases'].values()]
    assert all(t[0]==0 and len(t)==len(doc['names'])for t in rows)
    i=next(j for j,t in enumerate(rows)if any(t))
    name=list(doc['cases'])[i].split('/')
    w,h=map(int,name[0].split('x'))
    scene=paired.glint.G.layers(w,h,int(name[1]))
    mask=paired.glint.light_masks(scene[-1],scene[2])['off2']
    t,y,x=map(int,np.argwhere(mask)[0])
    return [0.,0.,0.,i,t,x,y]

def check(doc):
    old=read('glint')
    current,former=empty(doc),empty(old)
    assert current==[0,0,0,2,12,24,7] and former==[0,0,0,4,12,24,7]
    projection=deepcopy(doc)
    for key in ('new_step','new_step_growth'):
        def get(obj):return obj['peaks']['fp16_rgb8']['off2_steps'][key]
        assert get(doc)[0]==current and get(old)[0]==former
        get(projection)[0]=former
    paired.check('glint',projection)
    assert get(doc)[0]==current

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    path=E/'glint_lock.json'
    if '--rerun' in sys.argv:
        d=paired.run('glint')
        check(d)
        path.write_text(json.dumps(d,separators=(',',':'),allow_nan=False)+'\n')
    check(read('glint_lock'))
    assert sha(path)=='c7aaa7d97b0105905861a9089e7d37fc59020fc014edb53c3c9f24c5a100eefc'
