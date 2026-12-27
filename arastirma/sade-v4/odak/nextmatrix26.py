"""Keep the earlier matrix source digest stable when adding new groups of candidates."""
from types import FunctionType
import sys
import matrix26 as m
from summary import D,sha
EXTRA={'rb26d':{'crest26':('pike','crest','filament')},
       'rb26e':{'link26':('link','couple','oath')}}


def collect(group):
    x=FunctionType(m.collect.__code__,dict(vars(m),SERIES=EXTRA))(group)
    for k in ('nextmatrix26.py','test_nextmatrix26.py'):x['sources'][k]=sha(D/k)
    return x


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    for a in sys.argv[1:]:
        m.save(D/'evidence'/(a+'_matrix.json'),collect(a))
