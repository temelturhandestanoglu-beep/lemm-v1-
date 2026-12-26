import numpy as np
def batch(t):
    x,a,b=t[:3]
    side=(np.roll(x,1,1)+np.roll(x,-1,1))*.5
    return {'paired':b,'intentional_leak':.875*b+.125*side}
