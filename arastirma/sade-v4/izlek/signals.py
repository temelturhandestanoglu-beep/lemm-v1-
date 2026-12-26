"""Keep the historical negative controls on the same data as the candidate."""
import sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'omuz'))
import axis,candidates
around=axis.around
def pic(*args,**kw):
    y=axis.pic(*args,**kw)
    kw.pop("second",None)
    ref=candidates.pic(*args,**kw)
    for n in ('guarded','channel','shoulder','relative','gentle','unguarded'):
        if n in ref:y[n]=ref[n]
    return y
