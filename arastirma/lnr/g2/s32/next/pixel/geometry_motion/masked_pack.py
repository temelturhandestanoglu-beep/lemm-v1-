"""One optional experimental Windows source archive with the mirror occluder. Not the frozen D16."""
from pathlib import Path
import sys
import masked
from stride.p17d3 import isolate
import pack
from gplay import unique

def instrument():
    text=pack.instrument()
    marker='    append_geometry(src)'
    key='            game_refl_all (&rend, gd);'
    patched='            geo_group(-1);\n            geo_group(1000000);\n'+key+'\n            geo_group(-2);'
    repl=marker+f"""
    f=src/'ball/game_draw.c'
    s=f.read_text()
    if s.count({key!r})!=1:raise ValueError('mirror tap')
    f.write_text(s.replace({key!r},{patched!r}))"""
    return unique(text,marker,repl)

def builder():
    new=isolate(pack)
    new.instrument=instrument
    return new

def export():
    g=masked.g
    name='D37'
    target=g.HERE/'models/D37.lnr'
    result=builder().make(target,name,g.WORK/'game/D37-win.zip')
    print(pack.encode(result).decode())

if __name__=='__main__':export()
