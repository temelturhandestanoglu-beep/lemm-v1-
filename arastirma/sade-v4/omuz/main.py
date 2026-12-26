"""Emit positive 3.00 research branches into a disposable shader tree."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D.parent/'yuvarlak/fifth.py'))
emit,block,light,head,tail=[g[k]for k in ('emit','block','light','head','tail')]
single="""
    room=clamp(room-vec3(.60/255.),vec3(0.),vec3(LIMIT/255.));
    vec3 y=sign(d)*min(abs(d),room);
"""
finish=single+"""
    vec3 reach=min(base,1.-base);
    return base+clamp(y,-reach,reach);"""
def add(name,formula,limiter=finish):
    ctx=emit.__globals__
    original=ctx['finish']
    try:
        ctx['finish']=head+limiter+tail
        emit(name,formula,14)
    finally:ctx['finish']=original
add('channel',block+light,single+'    return base+y;')
add('aligned',block+light,single+'    return base+clamp(y,min(base-x,vec3(0.)),max(base-x,vec3(0.)));')
add('shoulder',block+light)
