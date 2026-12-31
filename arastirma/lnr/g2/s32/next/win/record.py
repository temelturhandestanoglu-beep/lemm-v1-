"""Private Windows recorder. Analysis only after the game process has exited."""
import csv
import ctypes as c
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import uuid

import windows_audit as audit
from verify_frames import verify_frames


def diagnose(folder,player,env,text,spec):
    sha=spec['sha256']
    loaded=f"LNR loaded {sha} {spec['name']} {spec['width']} {spec['params']}"
    if ([v for v in text.splitlines() if v.startswith('LNR loaded ')]!=[loaded] or
            any(v in text for v in ('G2 error:','LNR front','Reference failure:'))):
        raise ValueError('Model, front buffer or reference')
    with (folder/'frames.csv').open(encoding='ascii',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=audit.HEADER.split(','):
            raise ValueError('Trace format')
        rows=[]
        frames=0
        for frames,r in enumerate(reader,1):
            if int(r['frame'])!=frames or (int(r['w']),int(r['h']))!=(320,180):
                raise ValueError('Frame discontinuity or size change')
            if int(r['play']):
                rows.append({k:int(r[k]) for k in ('frame','tick','w','h','applied','on','inputs')})
    first=next((r['frame'] for r in rows if r['applied']),None)
    ended=re.findall(r'^frames (\d+) play (\d+) seconds [\deE.+-]+ tick \d+ initMs [\deE.+-]+ errors 0$',text,re.M)
    if (not first or [v for v in text.splitlines() if v.startswith('LNR evaluated ')]!=
            [f'LNR evaluated {sha} {first}'] or ended!=[(str(frames),str(len(rows)))] or
            rows[-1]['inputs']<=rows[0]['inputs']):
        raise ValueError('Evaluation, movement or termination')
    info=verify_frames(folder,player,env,rows)
    return dict(model=sha,first_evaluation=first,front=info,frames=frames)


def dxgi(luid):
    """Match the LUID actually queried on the active WGL context to IDXGIAdapter1."""
    if not luid or int(luid,16)==0:
        return None
    class Desc(c.Structure):
        _fields_=[('description',c.c_wchar*128),('pci',c.c_uint32*4),
                  ('memory',c.c_uint64*3),('luid',c.c_uint64),('flags',c.c_uint32)]
    if c.sizeof(Desc)!=312:
        raise RuntimeError('DXGI_ADAPTER_DESC1 layout')
    P=c.c_void_p
    def call(ptr,index,*types):
        vt=c.cast(ptr,c.POINTER(c.POINTER(P)))[0]
        return c.WINFUNCTYPE(c.c_int32,P,*types)(vt[index])
    create=c.WinDLL('dxgi.dll').CreateDXGIFactory1
    create.argtypes=[P,c.POINTER(P)]
    create.restype=c.c_int32
    iid=c.create_string_buffer(uuid.UUID('770aae78-f26f-4dba-a829-253c83d1b387').bytes_le)
    factory=P()
    if create(iid,c.byref(factory))<0:
        return None
    try:
        for i in range(128):
            adapter=P()
            if call(factory,12,c.c_uint32,c.POINTER(P))(factory,i,c.byref(adapter))<0:
                break
            try:
                d=Desc()
                if (call(adapter,10,c.POINTER(Desc))(adapter,c.byref(d))>=0
                        and f'{d.luid:016x}'==luid):
                    return dict(adapter_luid=luid,adapter=d.description,
                                physical=not bool(d.flags & 3))
            finally:
                call(adapter,2)(adapter)
    finally:
        call(factory,2)(factory)
    return None


def renderer(log):
    lines=re.findall(r'^GL (.+) / (.+) vsync 0$',log,re.M)
    if len(lines)!=1:
        raise ValueError('Expected active GL renderer and VSync off')
    name,driver=lines[0]
    ids=re.findall(r'^WGL adapter ([a-f0-9]{16})$',log,re.M)
    return dict(renderer=name+' / '+driver,driver=driver,
                adapter_luid=ids[0] if len(ids)==1 else '0'*16)


def settings(width,height):
    return (f'width {width}\nheight {height}\nfullscreen 0\nvsync 0\nonline 0\n'
            'music_volume 0\nsound_volume 0\n').encode()


def run(win,folder,job,plan=None):
    w,h,route=job['width'],job['height'],job['route']
    role=job['role']
    config=win.directory(folder/'Neverball')
    win.deposit(config/'neverballrc',settings(w,h))
    env=win.isolated(folder)
    bench=role in ('A','B')
    seconds={'probe':1,'A':130,'B':130,'continuous':1950,'cycle':2100,'restart':15}[role]
    deadline=4800 if seconds>1800 else 960 if bench else 180
    env.update(G2_MODEL='../active/weights.lnr',G2_ROUTE=str(route),G2_KEY='F3',
               G2_WIDTH=str(w),G2_HEIGHT=str(h),G2_SECONDS=str(seconds),
               G2_MIN='0',G2_FULL=str(int(bench)),G2_TIMING=str(int(bench)),
               G2_CAPTURE='0',G2_TARGET='0',G2_DEADLINE=str(deadline))
    if plan:
        win.deposit(folder/'run.json',audit.canonical(audit.request(plan,job)))
        env.update(LNR_SESSION=folder.name,LNR_PLAN=audit.digest(plan))
    print('Session',folder.name,role,w,h,flush=True)
    command=[win.PRIVATE/win.ACTIVE/'neverball.exe','-d','../stock/data',
             '-l','map-easy/'+job['level']+'.sol']
    with (folder/'run.log').open('xb') as stream:
        start=time.monotonic_ns()
        proc=subprocess.Popen(command,cwd=folder,env=env,stdout=stream,stderr=subprocess.STDOUT)
        try:
            code=proc.wait(timeout=deadline+90)
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
            raise
        stop=time.monotonic_ns()
    if code:
        raise RuntimeError('Game exit '+str(code))
    text=(folder/'run.log').read_text('utf8',errors='replace')
    graphics=renderer(text)
    if not plan:
        return graphics
    luid=graphics.pop('adapter_luid')
    graphics.update(dxgi(luid) or {})
    monitored=dict(graphics,session=folder.name,pid=proc.pid,start_ns=start,wgl_luid=luid,
                   api='WGL',capture=False,readback=False,heavy_diagnostics=False,fg=False)
    events=re.findall(r'^LNR telemetry (\d+) (\d+) (\d+) (\d+) (\d+)$',text,re.M)
    if len(events)==1:
        monitored.update(zip(('camera_changes','direction_changes','focus_loss',
                              'focus_restore','menu'),map(int,events[0])))
    # External timing or allocation measurements cannot be inferred from RAM or logs.
    source=folder/'independent.json'
    if source.exists():
        side=audit.json_file(source)
        if side['session']!=folder.name or side['pid']!=proc.pid or side['plan']!=audit.digest(plan):
            raise ValueError('Collector binding')
        for key in ('training','build','other_game','gpu_errors','black_frames','freezes',
                    'resource_leaks','load','reentry','vram_allocations','input_to_display_ms',
                    'latency_method','gpu_ms','queue_ms'):
            if key in side:
                monitored[key]=side[key]
        monitored['collector']=audit.file_sha(source)
    win.deposit(folder/'monitor.json',win.canonical(monitored))
    return proc.pid,start,stop,code


def measure(win,meta,pkg,level,kind):
    home=win.PRIVATE
    spec=meta['candidate']
    def validate():
        win.audit(home,win.BASE,pkg,spec['sha256'])
        return win.audit(home,win.ACTIVE,pkg,spec['sha256'])
    install=validate()
    if shutil.disk_usage(home).free<4*1024**3:
        raise RuntimeError('Need 4 GiB for local logs')
    probe=Path(tempfile.mkdtemp(prefix='probe-',dir=home))
    graphics=run(win,probe,dict(width=1920,height=1080,level=level,route=1,role='probe'))
    campaign=kind+'-'+secrets.token_hex(8)
    setup=dict(graphics,installation=install['installation'],binary=install['files']['neverball.exe'],
               shader=meta['shader'],runtime=meta['runtime'],route_script=meta['files']['game/bridge.cpp'],
               level=level,fg=False,window='windowed',vsync=0,fps_cap=0,
               graphics=audit.digest([settings(*size).decode() for size in audit.SIZES]))
    plan=audit.make_plan(spec,pkg,setup,campaign,kind,'windows-x64')
    win.deposit(home/(campaign+'-plan.json'),audit.canonical(plan))
    for job in plan['sessions']:
        if validate()!=install:
            raise ValueError('Installation changed')
        folder=home/job['session']
        folder.mkdir()
        details=run(win,folder,job,plan)
        if validate()!=install:
            raise ValueError('Installation changed')
        audit.seal(folder,*details)
    report=audit.audit_suite(home,plan)
    win.deposit(home/(campaign+'-report.json'),audit.canonical(report))
    return dict(report=campaign+'-report.json',sessions=len(plan['sessions']),
                readable=report['readable'],valid=report['valid'],targets=report['targets'],
                native=report['native'],independent_review_required=True)
