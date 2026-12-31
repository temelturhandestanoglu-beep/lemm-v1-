"""Single geometry path. Only wire the reflecting surface occluder, never draw a baseline."""
from pathlib import Path
import sys
import gmnet as g
sys.path.insert(0,str(g.HERE/'live'))
import unified,mirror

def components():
    e=unified.components()
    e.WORK=g.WORK/'masked-build'
    e.wire_local=mirror.components().wire_local
    e.SETTINGS.update(mirror=g.sha(mirror.__file__),adapter=g.sha(__file__),mode='single, mask reflective surface')
    return e
