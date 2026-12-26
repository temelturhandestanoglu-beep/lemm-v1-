"""Test the four-neighbour contribution and the input colour independently."""
import runpy
from pathlib import Path
g=runpy.run_path(str(Path(__file__).with_name('second.py')))
emit,shield,change,light=[g[k] for k in ('emit','shield','change','light')]
# If the centre is recently uncovered, A can still have a foreground neighbour.
# Never replace the centre, its reconstruction or the pulse term.
start="""
    float omit=age*(1.-gap);
"""
aa="""
    n=mix(n,a,omit);
"""
xx="""
    m=mix(m,x,omit);
    if(in_group())ridge=1.-.65*smoothstep(.05,.18,v4_abs(m-x));
"""
for key,pre in [('aclean',aa),('xclean',xx),('bothclean',aa+xx)]:
    emit(key,start+pre+shield+change+light,14)
# Uncovered age is a property of a centre. A neighbouring pixel may hit an edge before that.
# Keep small differences fully active and saturate large ones in a single RGB direction.
limit="""
    float localA=v4_abs(n-a);
    float localX=v4_abs(m-x);
    float similarity=(1.-smoothstep(4./255.,18./255.,localX))*(1.-smoothstep(1.5/255.,7./255.,localA));
    float omit=1.-similarity;
"""
emit('similar',limit+aa+xx+shield+change+light,14)
