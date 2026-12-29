"""Independent, deliberately broken candidates inside a positive ROI."""
import numpy as np
from halo223 import score

def exercise():
    c=np.zeros((8,10,4),dtype=np.float32)
    c[...,3]=1.
    d=np.indices(c.shape[:2])[1]-4.5
    m=np.abs(d)<2.
    u=c.copy()
    u[:,4,:3]=.1875
    b=u.copy()
    b[0,3,:3]=.0001
    k=c.copy()
    k[:,5,:3]=.0075
    brighter=c.copy()
    brighter[0,3,:3]=.0002
    results={}
    for case,array in [('perfect',c),('shifted',k),('brighter',brighter)]:
        result=score(c,u,b,array,m,d)
        print(case,'GB',result['GB'],'GU',result['GU'],'new_light',result.get('new_light'),'accepted',result['accepted'])
        results[case]=result['accepted']
    if results!={'perfect':1,'shifted':0,'brighter':0}:
        raise ValueError('A large overall reduction hid new or worsened light')

if __name__=='__main__':
    exercise()
