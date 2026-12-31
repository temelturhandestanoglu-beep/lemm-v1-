"""Deterministic WGL diagnostics. No capture in the timed performance route."""
from array import array
import hashlib
import math
from pathlib import Path
import subprocess


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parity(x,y):
    require(len(x)==len(y) and len(x)%4==0,'RGBA size')
    return dict(raw=x==y,rgb=all(x[c::4]==y[c::4] for c in range(3)),alpha=x[3::4]==y[3::4])


def sample_indices(play):
    """Choose using events and play ordinal alone, before opening a single pixel."""
    n = len(play)
    require(n>=160,'Insufficient diagnostic length')
    picks = {3,24,60,160,n}
    states = []
    previous = tick = 0
    for i,r in enumerate(play,1):
        frame = int(r['frame'])
        require(frame>previous and r['tick']>=tick and r['on'] in (0,1) and
                r['on']==r['applied'] and r.get('play',1)==1,'Broken gameplay')
        if not states or states[-1]!=r['on']:
            if states:
                picks.add(i)
            states.append(r['on'])
        previous,tick = frame,r['tick']
    require(states[:4]==[0,1,0,1] and not play[2]['on'] and all(
        play[i-1]['on'] for i in (24,60,160,n)),'Missing startup, toggle or steady state')
    require(len({play[i-1]['tick'] for i in picks if play[i-1]['on'] and
                 play[i-1]['tick']>0})>=4,'Repeated physics')
    return picks


def cpu_reference(folder, player, env, width, height, x, y):
    """GL rows are bottom first. The CPU consumes top-first linear RGB."""
    codes = [i/255. for i in range(256)]
    lut = [u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4 for u in codes]
    indexes = range(height-1,-1,-1)
    packed = array('f',(lut[x[4*(j*width+i)+c]] for j in indexes
                        for i in range(width) for c in range(3)))
    result = subprocess.run([player/'g2cpu.exe',player/'weights.lnr',str(width),str(height)],
                            cwd=folder,env=env,input=packed.tobytes(),
                            stdout=subprocess.PIPE,check=True,timeout=240)
    data = array('f')
    data.frombytes(result.stdout)
    require(len(data)==width*height*3,'CPU size')
    def code(v):
        require(math.isfinite(v) and 0<=v<=1,'CPU range')
        return round(255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055))
    return max(abs(code(data[3*(j*width+i)+c])-y[4*((height-1-j)*width+i)+c])
               for j in range(height) for i in range(width) for c in range(3))


def verify_frames(folder, player, env, play, *, reference=cpu_reference):
    picks = sample_indices(play)
    rows = []
    redraws = 0
    for index,r in enumerate(play,1):
        f,w,h = (int(r[k]) for k in ('frame','w','h'))
        if index not in picks and not (folder/f'{f}X.rgba').is_file():
            continue
        require(w>0 and h>0 and w*h<=4096*2160,'size')
        hashes = {}
        def load(key):
            p = folder/f'{f}{key}.rgba'
            require(p.is_file() and not p.is_symlink(),f'missing {f}{key}')
            expected = w*h*(16 if key in 'TU' else 4)
            require(p.stat().st_size==expected,f'bad size {f}{key}')
            data = p.read_bytes()
            require(len(data)==expected,'truncated')
            hashes[key] = hashlib.sha256(data).hexdigest()
            return data
        x,y,z,p = [load(k) for k in 'XYZP']
        active = bool(r['applied'])
        require(any(max(x[c::4]) for c in range(3)),f'black input {f}')
        checks = {}
        def compare(key,a,b,unchanged=True):
            status = parity(a,b)
            checks[key] = status
            require(status['alpha'],f'alpha {key} {f}')
            if unchanged:
                require(status['rgb'] and status['raw'],f'RGB {key} {f}')
        compare('XY',x,y,not active)
        compare('ZP',z,p)
        if index in (24,60,160) or (folder/f'{f}D.rgba').is_file():
            compare('XD',x,load('D'))
            compare('XB',x,load('B'))
            compare('TU',load('T'),load('U'))
            redraws += 1
        cpu_max = visible = None
        if active and index in picks:
            cpu_max = reference(folder,player,env,w,h,x,y)
            require(0<=cpu_max<=1,f'CPU mismatch {f}')
            visible = 0
            for j in range(h//4,h-h//4):
                for i in range(w//4,w-w//4):
                    k = (j*w+i)*4
                    visible += int(x[k:k+3]!=y[k:k+3] and y[k:k+3]==z[k:k+3])
            require(visible>=64,f'center ROI {f}')
        rows.append(dict(id=f,ordinal=index,active=active,tick=int(r['tick']),hashes=hashes,
                         parity=checks,visible_center=visible,cpu_max_code=cpu_max))
    return dict(method='WGL GL_FRONT after SDL_GL_SwapWindow',frames=rows,
                reference_repeats=redraws,selected=sorted(picks),alpha_preserved=True,
                desktop_compositor=None,monitor=None,external_cpu=reference is cpu_reference)
