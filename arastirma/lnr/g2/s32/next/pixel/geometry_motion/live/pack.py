"""Reproducible Windows source package for one LGM1 model. No binary payload."""
import inspect, argparse, json
from pathlib import Path
from gplay import ROOT,N,G,P,HERE,WORK,geo_sources,instrument,encode,digest,unique
from engine import windows as old
import gmformat

def adapt_verify(s):
    s=unique(s,"player/'weights.lnr'","'../active/weights.lnr'")
    s=unique(s,'{3,24,60,160,n}','{1,2,3,24,60,160,n}')
    s=unique(s,'def cpu_reference(folder, player, env, width, height, x, y):',
             'def cpu_reference(folder, player, env, width, height, x, y, geometry):')
    s=unique(s,'input=packed.tobytes(),','input=packed.tobytes()+geometry,')
    s=unique(s,'cpu_max = reference(folder,player,env,w,h,x,y)',"""geo = bytearray()
            for suffix in ('now','prev'):
                source=folder/f'{f}.{suffix}'
                require(source.is_file() and not source.is_symlink(),'missing geometry')
                raw=source.read_bytes()
                require(len(raw)==16*w*h,'geometry length')
                hashes[suffix]=hashlib.sha256(raw).hexdigest()
                for j in range(h-1,-1,-1):
                    geo.extend(raw[16*w*j:16*w*(j+1)])
                fields=array('f')
                fields.frombytes(raw)
                require(all(math.isfinite(v) for v in fields),'invalid geometry')
                if suffix=='now':
                    require(any(v>0 for v in fields[::4]),'missing D')
                    if play[index-2]['on']:
                        require(any(v>0 for v in fields[3::4]),'missing MV')
                    else:
                        require(not any(fields[3::4]),'stale MV')
            cpu_max = reference(folder,player,env,w,h,x,y,geo)""")
    return s

def audit(s):
    s=unique(s,"spec['format']=='LNG3' and spec['version'] in (15,17,18,19,20,21)",
             "spec['format']=='LGM1' and spec['version']==31 and spec['flags']&3==3")
    s=unique(s,"spec['history'] is False","spec['history']==bool(spec['flags']&4)")
    return s.replace('pixel-1','geometry-motion-1')

def files_for(model,name):
    data=model.read_bytes()
    spec=gmformat.parse(data,name)
    if spec['flags']&3!=3:raise ValueError('full geometry only')
    prev=ROOT/'s32/windows'
    generated=old.port.port(geo_sources(model,name),instrument())
    files={k:v.encode() for k,v in generated.items()}
    port=(prev/'port.h').read_text()
    port=unique(port,'X(Uniform1i) X(Uniform1iv)','X(Uniform2f) X(UniformMatrix4fv) X(Uniform1i) X(Uniform1iv)')
    files['port.h']=(port+'\n#define glUniform2f winport::pUniform2f\n#define glUniformMatrix4fv winport::pUniformMatrix4fv\n').encode()
    for k in ('offline.c','pins.json'):files[k]=(prev/k).read_bytes()
    files['pixel_audit.py']=audit((P/'engine/pixel_audit.py').read_text()).encode()
    files['KULLANIM.md']=(HERE/'KULLANIM.md').read_bytes()
    files['model_id.py']=(G/'gmformat.py').read_bytes()
    files['record.py']=old.recorder((N/'win/record.py').read_text()).encode()
    files['game_deps.py']=(ROOT/'game_deps.py').read_bytes()
    files['selected.lnr']=data
    files['windows_audit.py']=(N/'audit/windows_audit.py').read_bytes()
    files['verify_frames.py']=adapt_verify((N/'audit/verify_frames.py').read_text()).encode()
    platform=old.port.cut((prev/'platform_build.py').read_text(),'    cpu = tree/', 'def objects(', '\n\n')
    files['platform_build.py']=unique(platform,"'-O1', '-s'","'-O1', '-s', '-ffp-contract=off'").encode()
    launcher=old.legacy.adapt_launcher((prev/'win.py').read_text())
    files['win.py']=unique(launcher,'lnr-windows-lng3-1','lnr-windows-lgm1-1').encode()
    if model.read_bytes()!=data or spec['sha256'].encode() not in files['game/pin.h']:
        raise ValueError('Model changed during export')
    for key,value in files.items():
        if key.endswith('.py'):compile(value,key,'exec')
    checks={k:digest(v) for k,v in files.items()}
    meta=dict(fmt='lnr-windows-lgm1-1',platform='windows-x86_64',candidate=spec,
              files=checks,pin=checks['game/pin.h'],shader=checks['game/filter.h'],
              runtime=checks['runtime/model.h'],api='SDL2/WGL 3.3 compatibility',precision='FP32')
    files['package.json']=encode(meta)
    package=digest(files['package.json'])
    files['LNR.ps1']=old.legacy.powershell((prev/'LNR.ps1').read_text('ascii'),package)
    return files,meta

def make(model,label,out):
    from stride.p17d3 import isolate
    copy=isolate(old)
    copy.files_for=files_for
    return copy.make(model,label,out)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('label')
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    print(encode(make(a.model,a.label,a.out)).decode())
