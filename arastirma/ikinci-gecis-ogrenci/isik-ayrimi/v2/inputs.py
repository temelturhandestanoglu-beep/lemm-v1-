"""Motion stress is deterministic, independent of any network prediction."""
import cv2,numpy as np
from stress import _flow,_resample

def vector(c,k,case):
    mv=_flow(c)
    if case=='noise':
        jitter=np.random.default_rng(210151+k).uniform(-.75,.75,mv.shape).astype('f')
        jitter[0]=0
        mv+=jitter
    elif case=='half':mv=_resample(mv,2,cv2.INTER_LINEAR)
    elif case!='exact':raise ValueError(case)
    return mv.astype('f2').astype('f')
