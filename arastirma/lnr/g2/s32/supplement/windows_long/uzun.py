"""Optional Windows sidecar for one immutable G32 package, no game modifications."""
from __future__ import annotations

import argparse
import csv
import ctypes
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from array import array

PKG='9209c7f897ac714fc4e7d64eff99b56882423b420528a432d6b05f7c26259da6'
SHA='6d1486568826a21e54b4f2e0cd16f349b11158f278bf8927685f654833756afe'
WIN='38d9511a7c515dd425621e471f13849f40bcf21c4fab78fdf3d79fb533fa58c6'
WIDTH, HEIGHT = 2560,1440
# Neverball 1.6.0, ball/game_common.h, UPS=90
UPS=90
MEMORY=3072*1024*1024
SLOTS={'surekli':(2,1860),'dongu':(4,1950),'restart':(2,12)}
HEADER='frame,tick,w,h,play,on,applied,inputs,rssKiB,x,y,z,end,ms,cpu,copy,features,compose'


def verify_bytes(data,expected):
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('Frozen G32 hash mismatch')


def environment(mode):
    route,duration=SLOTS[mode]
    return dict(G2_MODEL='../active/weights.g2',G2_KEY='F3',G2_SECONDS=str(duration),
                G2_MIN='0',G2_FULL='0',G2_ROUTE=str(route),G2_CAPTURE='0',G2_TIMING='0',
                G2_TARGET='0',G2_DEADLINE='180' if mode=='restart' else '4800',
                G2_WIDTH=str(WIDTH),G2_HEIGHT=str(HEIGHT))


def evaluate(stream, log, mode):
    """Bounded CSV reader. Credit adjacent gameplay intervals and physical steps only."""
    if mode not in SLOTS:
        raise ValueError('Unknown mode')
    reader=csv.DictReader(stream)
    if reader.fieldnames!=HEADER.split(','):
        raise ValueError('Unexpected recorder schema')
    n=play=expected=applied=off=unique=0
    bad_resolution=missed=after_off=toggles=reentry=resize=0
    dt_sum=step_sum=credit=segment_wall=segment_ticks=0.
    old_play=False
    old_on=first_on=first_eval=0
    old_size=None
    old_tick=old_input=-1
    old_end=0.
    previous_credit=False
    first_pos=None
    moved=restored=False
    rss=[]
    next_minute=0
    max_ms=0.
    spikes=clusters=streak=longest=excluded=0
    hist=array('Q',[0])*100002
    for row in reader:
        if None in row or any(v is None or not math.isfinite(float(v)) for v in row.values()):
            raise ValueError('Corrupt telemetry')
        n+=1
        tick,w,h,playing,on,used,inputs,memory=(int(row[k]) for k in
            ('tick','w','h','play','on','applied','inputs','rssKiB'))
        end,ms=float(row['end']),float(row['ms'])
        if (int(row['frame'])!=n or tick<old_tick or inputs<old_input or end<old_end or ms<0
                or w<=0 or h<=0 or end>4900 or n>30000000
                or any(v not in (0,1) for v in (playing,on,used))):
            raise ValueError('Discontinuous frame, time, state or physics counter')
        dt=end-old_end
        if n>1 and abs(dt*1000-ms)>.1:
            raise ValueError('Conflicting frame clocks')
        size=(w,h)
        if n==1:
            first_size=size
        if old_size is not None and size!=old_size:
            resize+=1
            restored |= size==(WIDTH,HEIGHT)
        if size!=(WIDTH,HEIGHT):
            bad_resolution+=1
        if on!=old_on:
            toggles+=1
        if on and not first_on:
            first_on=n
        if first_on and not on:
            after_off+=1
        if used and not first_eval:
            first_eval=n
        if end>=next_minute and memory>0:
            rss.append(dict(second=round(end,3),KiB=memory))
            next_minute=end+60
        missed+=int(used!=int(playing and on))
        if playing:
            play+=1
            if not old_play and play>1:
                reentry+=1
            expected+=on
            applied+=used
            off+=1-on
            unique+=int(tick>0 and tick!=old_tick)
            pos=tuple(float(row[k]) for k in ('x','y','z'))
            if first_pos is None:
                first_pos=pos
            moved |= pos!=first_pos
            max_ms=max(ms,max_ms)
            hist[min(100001,round(ms*100))]+=1
            if ms>16.667:
                spikes+=1
                clusters+=int(streak==0)
                streak+=1
                longest=max(streak,longest)
            else:
                streak=0
        else:
            streak=0
        active=bool(playing and (used or mode=='dongu'))
        if active and previous_credit and dt<=1:
            segment_wall+=dt
            segment_ticks+=tick-old_tick
            dt_sum+=dt
            step_sum+=tick-old_tick
        else:
            excluded+=int(active and previous_credit and dt>1)
            credit+=min(segment_wall,segment_ticks/UPS)
            segment_wall=segment_ticks=0.
        previous_credit=active
        old_size,old_tick,old_input,old_end,old_play,old_on=size,tick,inputs,end,playing,on
    credit+=min(segment_wall,segment_ticks/UPS)
    if not n or not play:
        raise ValueError('Empty run')
    def percentile(q):
        count=0
        for index,freq in enumerate(hist):
            count+=freq
            if count>=math.ceil(q*play):
                return index/100 if index<100001 else None
        raise ValueError('Histogram mismatch')
    ends=re.findall(r'^frames (\d+) play (\d+) seconds [0-9.eE+-]+ tick (\d+) initMs [0-9.eE+-]+ errors (\d+)\s*$',log,re.M)
    loaded=re.findall(r'^LNR loaded ([0-9a-f]{64}) g32 32 10243\s*$',log,re.M)
    evaluated=re.findall(r'^LNR evaluated ([0-9a-f]{64}) (\d+)\s*$',log,re.M)
    errors=log.count('G2 error:')
    driver=next((s for s in log.splitlines() if s.startswith('GL ')),None)
    software=bool(re.search(r'llvmpipe|lavapipe|WARP|GDI Generic|SwiftShader|softpipe|software',
                             driver or '',re.I))
    log_toggles=len(re.findall(r'^toggle \d+ [01]\s*$',log,re.M))
    correct_log=(len(ends)==1 and tuple(map(int,ends[0]))==(n,play,old_tick,0)
                 and loaded==[SHA] and evaluated==[(SHA,str(first_eval))]
                 and log_toggles==toggles and driver is not None and errors==0)
    minimum=8 if mode=='restart' else 1800
    sampled=bool(rss) and (mode=='restart' or len(rss)>=25)
    passing=(correct_log and credit>=minimum and not missed and expected==applied and applied>0
             and first_size==(WIDTH,HEIGHT) and sampled and moved and old_input>0 and not software and first_eval>0)
    if mode=='dongu':
        passing &= bool(off and toggles>=2 and reentry and resize>=2 and restored and old_size==(WIDTH,HEIGHT))
    else:
        passing &= bool(not bad_resolution and not after_off and off<=1 and toggles==1)
    return dict(mode=mode,credited=credit,minimum=minimum,adjacent_seconds=dt_sum,physics_seconds=step_sum/UPS,
                first_resolution=first_size,final_resolution=old_size,active_rss_samples=sampled,
                present=n,play=play,enabled_expected=expected,enabled_actual=applied,missed=missed,off=off,
                toggles=toggles,off_after_enable=after_off,first_eval=first_eval,resizes=resize,
                restored=restored,other_resolution_frames=bad_resolution,reentries=reentry,unique_steps=unique,
                drift_gaps=excluded,driver=driver,software=software,identity_and_log=correct_log,
                rss_minute=rss,rss_last_five_sample_delta_KiB=rss[-1]['KiB']-rss[-5]['KiB'] if len(rss)>=5 else None,
                p50_ms=percentile(.5),p95_ms=percentile(.95),p99_ms=percentile(.99),maximum_ms=max_ms,
                over_16_667_ms=spikes,clusters=clusters,longest_cluster=longest,over_1s=hist[-1],
                reported_errors=errors,trace_checks=bool(passing),native_acceptance=None,
                black_frames=None,menu_proof=None,allocation_counts=None,physical_gpu=None,vram=None,
                physical_presentation=None,latency=None,client_telemetry='vector with external process limit')


class ProcessBudget:
    """One Windows Job Object, restricted to this launcher-created game process."""
    def __init__(self):
        from ctypes import wintypes as w
        if os.name!='nt' or ctypes.sizeof(ctypes.c_void_p)!=8:
            raise RuntimeError('Windows x64 required')
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        self.k=k
        k.CreateJobObjectW.argtypes=(w.LPVOID,w.LPCWSTR)
        k.CreateJobObjectW.restype=w.HANDLE
        k.SetInformationJobObject.argtypes=(w.HANDLE,ctypes.c_int,w.LPVOID,w.DWORD)
        k.SetInformationJobObject.restype=w.BOOL
        k.AssignProcessToJobObject.argtypes=(w.HANDLE,w.HANDLE)
        k.AssignProcessToJobObject.restype=w.BOOL
        k.CloseHandle.argtypes=(w.HANDLE,)
        k.CloseHandle.restype=w.BOOL
        class Extended(ctypes.Structure):
            _fields_=[('time',ctypes.c_int64*2),('flags',w.DWORD),('ws',ctypes.c_size_t*2),
                      ('active',w.DWORD),('affinity',ctypes.c_size_t),('priority',w.DWORD),
                      ('scheduler',w.DWORD),('io',ctypes.c_uint64*6),('commit',ctypes.c_size_t),
                      ('other',ctypes.c_size_t*3)]
        if ctypes.sizeof(Extended)!=144 or Extended.commit.offset!=112:
            raise RuntimeError('Unexpected x64 job layout')
        self.handle=k.CreateJobObjectW(None,None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        cap=Extended()
        cap.flags=0x100|0x2000
        cap.commit=MEMORY
        if not k.SetInformationJobObject(self.handle,9,ctypes.byref(cap),ctypes.sizeof(cap)):
            error=ctypes.get_last_error()
            self.close()
            raise ctypes.WinError(error)

    def wait(self,process,timeout):
        try:
            if not self.k.AssignProcessToJobObject(self.handle,int(process._handle)):
                raise ctypes.WinError(ctypes.get_last_error())
            return process.wait(timeout=timeout)
        except BaseException:
            if process.poll() is None:
                process.terminate()
                process.wait()
            raise

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle=None


def trial(win,mode,level):
    home=win.PRIVATE
    record=win.audit(home,win.ACTIVE,PKG,SHA)
    win.audit(home,win.BASE,PKG,SHA)
    if shutil.disk_usage(home).free<4*1024**3:
        raise RuntimeError('Insufficient space for test records')
    config=environment(mode)
    profile=Path(tempfile.mkdtemp(prefix='long-'+mode+'-',dir=home))
    settings=win.directory(profile/'Neverball')
    win.deposit(settings/'neverballrc',b'width 2560\nheight 1440\nfullscreen 0\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    local=win.isolated(profile)
    local.update(config)
    args=dict(run=profile.name,installation=record['installation'],candidate=SHA,package=PKG,
              config=config,level=level,private_commit_cap=MEMORY,source=win.filehash(Path(__file__)))
    win.deposit(profile/'request.json',win.canonical(args))
    print(mode,profile.name,flush=True)
    start=time.monotonic()
    try:
        with (profile/'run.log').open('xb') as log:
            job=ProcessBudget()
            try:
                process=subprocess.Popen([home/win.ACTIVE/'neverball.exe','-d','../stock/data',
                                          '-l','map-easy/'+level+'.sol'],
                                         env=local,cwd=profile,stdout=log,stderr=subprocess.STDOUT)
                code=job.wait(process,int(config['G2_DEADLINE'])+90)
            finally:
                job.close()
        if code:
            raise RuntimeError('Game exit '+str(code))
        csvfile=profile/'frames.csv'
        logfile=profile/'run.log'
        args.update(frames=win.filehash(csvfile),log=win.filehash(logfile),elapsed=time.monotonic()-start)
        if logfile.stat().st_size>16*1024*1024:
            raise ValueError('Unexpected log size')
        with csvfile.open('r',encoding='ascii',newline='') as f:
            stats=evaluate(f,logfile.read_text('utf8',errors='replace'),mode)
        if args['elapsed']<stats['minimum']:
            raise ValueError('Insufficient process lifetime')
        if record!=win.audit(home,win.ACTIVE,PKG,SHA):
            raise ValueError('Active program changed')
        win.audit(home,win.BASE,PKG,SHA)
        win.deposit(profile/'result.json',win.canonical(dict(args,summary=stats)))
        return dict(run=profile.name,seconds=stats['credited'],trace_checks=stats['trace_checks'])
    except BaseException as failure:
        win.deposit(profile/'incomplete.json',win.canonical(dict(reason=type(failure).__name__,
                                                                 elapsed=time.monotonic()-start)))
        raise


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('core',type=Path)
    parser.add_argument('mode',choices=['iki','surekli','dongu'])
    args=parser.parse_args()
    if os.name!='nt' or ctypes.sizeof(ctypes.c_void_p)!=8:
        raise SystemExit('Windows x64 required')
    core=args.core.resolve(strict=True)
    verify_bytes((core/'package.json').read_bytes(),PKG)
    verify_bytes((core/'win.py').read_bytes(),WIN)
    module=importlib.util.spec_from_file_location('lnr_g32_port',core/'win.py')
    win=importlib.util.module_from_spec(module)
    module.loader.exec_module(win)
    meta=win.package(core,PKG)
    if meta['candidate']['name']!='g32' or meta['candidate']['sha256']!=SHA:
        raise ValueError('Wrong candidate')
    modes=('surekli','dongu') if args.mode=='iki' else (args.mode,)
    bundle=[]
    with win.lock(win.PRIVATE):
        for mode in modes:
            info=trial(win,mode,'easy')
            bundle.append(info)
            if mode=='dongu':
                bundle.append(trial(win,'restart','fence'))
        report=dict(runs=bundle,mode=args.mode,physical_proof=None,native_acceptance=None)
        win.deposit(win.PRIVATE/('plan-'+bundle[0]['run']+'.json'),win.canonical(report))
    print(json.dumps(report,indent=2))
    if not all(r['trace_checks'] for r in bundle):
        raise SystemExit('Trace requirements failed. Inspect local results.')


if __name__=='__main__':
    main()
