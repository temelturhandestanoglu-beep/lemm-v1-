"""The centre-only term still inherited a max-RGB gate. Test the same gate on a single luma component."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'flex.py'))
s,eq,make,reduce=[g[k]for k in ('s','eq','make','reduce_colour')]
emit=s['add'].__globals__['emit']
ctx=emit.__globals__
original=ctx['prefix']
search='ridge=1.-.65*smoothstep(.05,.18,v4_abs(m-x));'
alt='ridge=1.-.65*smoothstep(.05,.18,abs(dot(m-x,vec3(.2126,.7152,.0722))));'
assert original.count(search)==1
try:
    ctx['prefix']=original.replace(search,alt)
    make('lightequal',eq)
    make('lightreserve',eq,reduce('.32*(1.-smoothstep(8./255.,25./255.,spread))'))
    make('prism',eq,reduce('.36*(1.-smoothstep(10./255.,20./255.,spread))'))
    # Second-smallest absolute difference. Two matching neighbours suppress
    # the edge response to an isolated third or fourth sample.
    line=[z for z in original.splitlines() if 'm=.25*(colour_at(' in z][0]
    val="""
        const vec3 luma=vec3(.2126,.7152,.0722);
        float l=abs(dot(colour_at(c-1u)-x,luma)),r=abs(dot(colour_at(c+1u)-x,luma));
        float up=abs(dot(colour_at(line_at(row-1)+col)-x,luma));
        float down=abs(dot(colour_at(line_at(row+1)+col)-x,luma));
        float second=min(max(min(l,r),min(up,down)),min(max(l,r),max(up,down)));
    """
    ctx['prefix']=original.replace(line,val).replace(search,'ridge=1.-.65*smoothstep(.05,.18,second);')
    make('shield',eq,reduce('.36*(1.-smoothstep(10./255.,20./255.,spread))'))
finally:ctx['prefix']=original
