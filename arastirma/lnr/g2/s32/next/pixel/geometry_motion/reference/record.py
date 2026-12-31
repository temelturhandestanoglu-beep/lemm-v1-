"""Local R1 development capture. Each role has its own child, DLL session and files."""
import argparse
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import struct
import subprocess
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent
if not __package__:
    sys.path[:0]=[str(p) for p in (HERE.parent,*HERE.parents[1:5])]
from reference import geometry
from silver import r1pair as r

LICENSED=geometry.WORK/'licensed'
CONTROL_SIZE=624
NAMES=('info_size','optimized','pass_path','depth_path','frame_calls','model_w','model_h',
       'history_consumed_pct','current_silver','dispatches','network','experimental','renodx')


def controls(data):
    """Read the exact accepted settings buffer for the pinned x64 ABI. No UI inference."""
    r.need(len(data)==CONTROL_SIZE,'controls size')
    def at(n,fmt='I'):
        return struct.unpack_from('<'+fmt,data,n)[0]
    for k,val in {0:624,44:1,48:1,176:1,180:1,532:1,536:4,580:0,592:2,596:2,600:1,604:0,620:3}.items():
        r.need(at(k)==val,'wrong controls offset '+str(k))
    r.need(at(616,'f')==2.,'wrong Sade power')
    return dict(r.FIXED,tone=at(192,'f'),person=False,skin=at(200,'f'),exposure='per-frame',
                sharpness=0,protection=False,boiling=False,filter503=False,frame_reuse=False,
                scale=at(356,'f'),other=dict(history_precision=at(524),source_encoding=at(464),
                reno_intensity=at(184,'f'),mvec=[at(512,'f'),at(516,'f')],reno_style=at(188),
                reno_look_mode=at(368),controls_sha256=hashlib.sha256(data).hexdigest()))


def license_paths(pins):
    r.need(sys.platform=='win32' and c.sizeof(c.c_void_p)==8,'physical Windows x64 required')
    files=[geometry.private(LICENSED/name) for name in ('MochizukiNrRuntime.dll','lnr_capture.dll')]
    r.need(all(p.is_file() and r.checksum(h) and r.sha(p)==h for p,h in zip(files,pins,strict=True)),
           'independent host pin mismatch')
    weights=geometry.private(LICENSED/'dlssnr-amd/dlssnr.bin')
    folder=geometry.private(LICENSED/'dlssnr-amd/aco/optimized')
    r.need(weights.is_file() and folder.is_dir(),'licensed Optimized assets unavailable')
    return files


def library(pins):
    runtime,host=license_paths(pins)
    mod=c.WinDLL(str(host))
    U,P,W=c.c_uint32,c.c_void_p,c.c_wchar_p
    mod.gm_profile.argtypes=[W,P]
    mod.gm_begin.argtypes=[W,W,U,U,P,P]
    mod.gm_frame.argtypes=[c.c_uint64,U,c.c_float,P,P,P,P]
    mod.gm_end.argtypes=[]
    return mod,str(runtime)


def invoke(fn,*args):
    line=fn(*args)
    r.need(line==0,'D3D12 recorder failed at capture.cpp line '+str(line))


def profile(pins):
    mod,path=library(pins)
    buf=c.create_string_buffer(CONTROL_SIZE)
    invoke(mod.gm_profile,path,buf)
    return dict(settings=controls(buf.raw),runtime_sha256=pins[0],recorder_sha256=pins[1])


def telemetry(values,expected,frame):
    info=dict(zip(NAMES,values,strict=True))
    effective=(info['network']==0 and info['optimized']==1 and not info['experimental'] and
               info['renodx']==1 and info['dispatches']>0 and info['info_size']>=376)
    r.need(effective and info['frame_calls']>0 and info['depth_path'] in (0,1,2),'not effective Quality')
    r.need([info['model_w'],info['model_h']]==expected,'actual model dimensions')
    reset=frame['phase'] in geometry.CUT
    r.need(0<=info['history_consumed_pct']<=100 and info['current_silver'] in (0,1),'history telemetry')
    history=bool(info['current_silver'])
    r.need(not (reset and history),'history across reset')
    if frame['phase']=='steady':
        r.need(history and info['history_consumed_pct']>0 and info['pass_path']==7,'missing active pair')
    # In the pinned runtime a successfully installed RDNA4 Optimized model requires
    # ACO. Only infer that fact after obtaining the active network, never from flags.
    return dict(frame,**info,history=history,aco=bool(effective),fallback=not effective,model_size=expected)


def record(dest,pins):
    started=time.time_ns()
    dest=geometry.private(dest)
    folder=dest.parent
    meta=r.read(folder/'source.json')
    r.nonfake(meta)
    r.plan(meta,'dev')
    r.input_data(folder,meta)
    pair=meta['pair']
    req=r.read(dest/'request.json')
    role=dest.name
    r.need(role in ('r','repeat') and pair['stage']=='pre_sr' and not pair['hud_included'],
           'only development pre-SR pre-HUD captures')
    r.need(pins==(meta['runtime_sha256'],meta['recorder_sha256']),'untrusted source')
    r.request_check(meta,role,req)
    seq=geometry.open_sequence(folder,meta)
    gsha=r.sha(folder/'geometry.json')
    r.need(all(row['phase']!='skipped' for row in meta['timeline']),'use a continuous source for this recorder')
    mod,path=library(pins)
    raw=c.create_string_buffer(CONTROL_SIZE)
    adapter=(c.c_uint32*4)()
    size=pair['width'],pair['height']
    invoke(mod.gm_begin,path,str(LICENSED),*size,raw,adapter)
    actual=controls(raw.raw)
    r.need(r.encoded(actual)==r.encoded(pair['settings']),'profile mismatch')
    x=seq['arrays']['x']
    target=dest/(role+'.npy')
    r.need(not target.exists(),'never reuse a session')
    marker=dest/'started.json'
    r.write_once(marker,dict(request_sha256=r.digest(req),pid=os.getpid(),started_ns=started))
    rgb=np.lib.format.open_memmap(target,mode='w+',dtype=np.float32,shape=x.shape)
    rgba=np.ones((*x.shape[1:3],4),'f')
    y=np.empty_like(rgba)
    metrics=(c.c_uint32*len(NAMES))()
    rows=[]
    for j,frame in enumerate(meta['timeline']):
        reset=frame['phase'] in geometry.CUT
        rgba[...,:3]=x[j]
        # Live, jitter-inclusive backward flow only. R1 mv.npy remains an evaluator label.
        flow=np.ascontiguousarray(seq['arrays']['v'][j])
        r.need(frame['id']>0 and np.isfinite(frame['exposure']) and frame['exposure']>0,
               'nonzero ID and measured exposure required')
        invoke(mod.gm_frame,frame['id'],int(reset),frame['exposure'],rgba.ctypes.data,
               flow.ctypes.data,y.ctypes.data,metrics)
        row=telemetry(metrics,pair['model_size'],frame)
        r.need(np.isfinite(y).all(),'invalid reference')
        row['outside_sdr']=int(np.count_nonzero((y[...,:3]<0)|(y[...,:3]>1)))
        rgb[j]=np.clip(y[...,:3],0,1)
        rows.append(row)
    rgb.flush()
    del rgb
    invoke(mod.gm_end)
    license_paths(pins)
    r.need(geometry.open_sequence(folder,meta)['seal']==seq['seal'] and gsha==r.sha(folder/'geometry.json'),
           'geometry changed during capture')
    log=dict(pid=os.getpid(),session=secrets.token_hex(32),synthetic=False,clean_start=True,
             started_ns=started,finished_ns=time.time_ns(),rgb_sha256=r.sha(target),rows=rows,
             runtime_sha256=pins[0],recorder_sha256=pins[1],request_sha256=r.digest(req),pair=pair,
             adapter=list(adapter),effective_family=actual['family'],effective_settings=actual,
             geometry_sha256=gsha,controls_hex=raw.raw.hex(),controls_sha256=actual['other']['controls_sha256'])
    r.session(meta,log,req,r.sha(target))
    r.write_once(dest/(role+'.json'),log)


def collect(source,out,pins):
    license_paths(pins)
    source,out=map(geometry.private,(source,out))
    r.need(not out.exists(),'fresh capture destination required')
    meta=r.prepare(source,out,'dev')
    r.need(pins==(meta['runtime_sha256'],meta['recorder_sha256']),'recorder pins')
    seq=geometry.open_sequence(source,meta)
    for name in (*geometry.FILES,'geometry.json'):
        with (source/name).open('rb') as a,(out/name).open('xb') as b:
            shutil.copyfileobj(a,b)
    r.need(geometry.open_sequence(out,meta)['seal']==seq['seal'],'changed staged geometry')
    for role in ('r','repeat'):
        r.need(r.collect(source,out,'dev',0)==role,'unexpected hand-off')
        proc=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'session',*pins,
                               '--input',str(out/role)],cwd=out/role)
        try:
            code=proc.wait(timeout=600+30*len(meta['timeline']))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        r.need(code==0 and r.read(out/role/(role+'.json'))['pid']==proc.pid,'capture process')
    r.need(r.collect(source,out,'dev',0) is None,'missing R/R2')
    return dict(capture=r.sha(out/'capture.json'),geometry=r.sha(out/'geometry.json'),
                sessions=2,split='dev')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['profile','collect','session'])
    parser.add_argument('runtime_sha256')
    parser.add_argument('recorder_sha256')
    parser.add_argument('--input',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    pins=(args.runtime_sha256,args.recorder_sha256)
    if args.action=='session':
        record(args.input,pins)
    else:
        result=profile(pins) if args.action=='profile' else collect(args.input,args.out,pins)
        print(json.dumps(result,allow_nan=False,indent=2))
