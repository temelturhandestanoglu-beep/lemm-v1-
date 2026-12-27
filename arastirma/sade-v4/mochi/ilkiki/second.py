"""Unseen colour/material challenge. Same geometry, speed, stage, metrics.
Changes only three input pixel expressions in the untracked test host.
"""
import numpy as np
STRIPE=np.array([48,157,239],np.int32)
PAINT=[
 ("p[0]=stripe?240:32+(x%32);","p[0]=stripe?48:(y<112?29:(y<208?83+((x/3+y/9)%16):125+28*((x/5+y/7)%2)));"),
 ("p[1]=stripe?190:32+(y%32);","p[1]=stripe?157:(y<112?32:(y<208?67+((x/7+y/3)%16):98+23*((x/5+y/7)%2)));"),
 ("p[2]=stripe?100:32+((x^y)%32);","p[2]=stripe?239:(y<112?37:(y<208?48+((x/4+y/4)%8):73+17*((x/5+y/7)%2)));")]


def source(text):
    for before,after in PAINT:
        if text.count(before)!=1:
            raise ValueError(before)
        text=text.replace(before,after)
    return text


def wall(x,y):
    x,y=np.broadcast_arrays(x,y)
    k=(x//5+y//7)%2
    r=np.where(y<112,29,np.where(y<208,83+(x//3+y//9)%16,125+28*k))
    g=np.where(y<112,32,np.where(y<208,67+(x//7+y//3)%16,98+23*k))
    b=np.where(y<112,37,np.where(y<208,48+(x//4+y//4)%8,73+17*k))
    return np.stack([r,g,b],axis=-1).astype(np.int32)


def install_validation(depth):
    # Preserve geometry/depth and recompute the expected input for the RGBA check.
    original=depth.planes
    def planes(t,scene,guide):
        rgb,z=original(t,scene,guide)
        assert guide=='normal'
        y,x=np.ogrid[:320,:320]
        expected=wall(x,y).astype('u1')
        expected[z<.5]=STRIPE
        return expected,z
    depth.planes=planes
