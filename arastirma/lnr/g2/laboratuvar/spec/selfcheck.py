"""Small arithmetic and harness checks. No model, time readings or scene data."""
import numpy as np
from experiment import edge_cases, features

x=edge_cases()
assert x.shape==(6,133,37,3) and x.dtype.name=="float32"
assert x.max()<=1 and x.min()>=0 and np.array_equal(x[0],x[-1])
limits={"p99":1e-5,"max":5e-5}
y=x.copy()
y[1,0,0,0]-=.0002
a=features([x]*4,[x,x,x,y],limits)
assert a["gate"]["passed"] and not a["y"]["passed"]
assert a["y"]["p99"]==0 and a["y"]["maximum"]>limits["max"]
b=features([x]*4,[x,x,x+2e-5,x],limits)
assert not b["delta"]["passed"] and b["delta"]["maximum"]<limits["max"]
print("Shape, range, replay, single outlier and p99 sensitivity passed.")
