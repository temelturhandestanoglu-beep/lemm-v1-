"""Drive the unmodified interactive launcher via physical-key events on a private Xvfb."""
import json
import re
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path
import game_deps as deps
import installer


def close_private_window(win,e):
    # No window manager on Xvfb. Deliver a standard WM_DELETE_WINDOW client message.
    source = """
import ctypes as c,sys
lib=c.CDLL('libX11.so.6')
v=c.c_void_p
n=c.c_ulong
def fn(name,res,*args):
    f=getattr(lib,name)
    f.argtypes=args
    f.restype=res
    return f
class Event(c.Structure):
    _fields_=[('type',c.c_int),('serial',n),('send',c.c_int),('display',v),
              ('window',n),('protocol',n),('format',c.c_int),('words',c.c_long*5),('padding',c.c_long*16)]
d=fn('XOpenDisplay',v,c.c_char_p)(None)
if not d:raise RuntimeError('display')
atom=fn('XInternAtom',n,v,c.c_char_p,c.c_int)
m=Event()
m.type=33
m.display=d
m.window=int(sys.argv[1])
m.protocol=atom(d,b'WM_PROTOCOLS',1)
m.format=32
m.words[0]=atom(d,b'WM_DELETE_WINDOW',1)
if not m.protocol or not m.words[0]:raise RuntimeError('protocol')
if not fn('XSendEvent',c.c_int,v,n,c.c_int,c.c_long,v)(d,m.window,0,0,c.byref(m)):raise RuntimeError('close')
fn('XCloseDisplay',c.c_int,v)(d)
"""
    sp.run([sys.executable,'-c',source,win],check=True,env=e,timeout=8)


def run(key='F3',level='easy'):
    package=installer.audit()
    root=Path(tempfile.mkdtemp(prefix='input-',dir=deps.WORK))
    result=dict(key=key,level=level,files=package['files'],observed=[])
    with deps.display(deps.env(deps.ROOT,root/'private'),root/'xvfb',1024,768) as e:
        with (root/'launcher.log').open('xb') as log:
            proc=sp.Popen([sys.executable,'g2.py','play','--offline','--key',key,'--level',level],
                          env=e,cwd=deps.G2,stdout=log,stderr=sp.STDOUT)
            def send(*args):
                return sp.check_output(['xdotool',*args],env=e,timeout=25).decode().strip()
            def state(active,previous=-1):
                deadline=time.monotonic()+15
                while time.monotonic()<deadline:
                    name=send('getwindowname',win)
                    match=re.fullmatch(r'Neverball \| G2-F ([0-9a-f]{8}) (ON|OFF) \| frame ([0-9]+) \| loaded \| (F[123])',name)
                    if match and match[4]==key and match[2]==active and int(match[3])>previous:
                        result['observed'].append(name)
                        return int(match[3])
                    time.sleep(.15)
                raise ValueError(name)
            try:
                win=send('search','--sync','--onlyvisible','--name','Neverball').splitlines()[0]
                send('windowfocus',win)
                state('OFF')
                result['size']=send('getwindowgeometry','--shell',win).splitlines()
                if 'WIDTH=800' not in result['size'] or 'HEIGHT=600' not in result['size']:
                    raise ValueError('unexpected size')
                result['size']=[800,600]
                time.sleep(.5)
                send('key','Return')
                time.sleep(2)
                send('keydown','Up')
                time.sleep(.4)
                send('keyup','Up')
                send('keydown','d')
                send('key',key)
                first=state('ON',0)
                send('keyup','d')
                send('key',key)
                last=state('OFF')
                send('key',key)
                state('ON',max(first,last))
                close_private_window(win,e)
                if proc.wait(timeout=25)!=0:raise RuntimeError('interactive launcher failed')
            finally:
                if proc.poll() is None:proc.terminate()
                proc.wait(timeout=10)
    if 'isolated session closed' not in (root/'launcher.log').read_text():raise ValueError('missing exit')
    result['closed']=True
    with (root/'proof.json').open('x') as dst:json.dump(result,dst,indent=2)
    print(root.name,flush=True)
    return result

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--key',choices=['F1','F2','F3'],default='F3')
    p.add_argument('--level',choices=['easy','fence'],default='easy')
    args=p.parse_args()
    print(json.dumps(run(args.key,args.level),indent=2))
