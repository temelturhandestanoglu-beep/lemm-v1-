"""Private Xvfb-only lifecycle check. No frame capture or performance comparison."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

import game_deps
from game import proof
from identity import WORK, candidate, sha
import package32
import trials


def require(condition,message):
    if not condition:
        raise ValueError(message)


def inspect(trace,switches,titles):
    f=trace["frame"]
    require(len(f)>0 and np.array_equal(f,np.arange(1,len(f)+1)),"Incomplete trace")
    require([s for _,s in switches]==[1,0,1,0,1,0,1,0,1],"Toggle order")
    on=np.zeros(len(f),bool)
    last=-1
    for marker,state in switches:
        require(last<marker<len(f),"Toggle marker")
        on[marker:]=bool(state)
        last=marker
    play=trace["play"]==1
    active=trace["applied"]==1
    require(np.array_equal(on,trace["on"]) and np.array_equal(on&play,active),"Missing application")
    sizes=np.stack((trace["w"],trace["h"]),axis=1)
    changes=sizes[np.r_[True,np.any(np.diff(sizes,axis=0)!=0,axis=1)]]
    require(np.array_equal(changes,[[320,180],[384,216],[320,180]]),"Unexpected resize")
    pauses=[]
    recovery=[]
    seen=0
    require(len(titles)==2,"Missing titles")
    for (start,_),(end,_),title,shape in zip(switches[1::4],switches[4::4],titles,[(384,216),(320,180)]):
        before=f[(f>seen)&(f<=start)&active]
        require(len(before)>0 and before[-1]==title,"No active new frame before pause")
        require(tuple(sizes[title-1])==shape,"Wrong resolution before pause")
        interval=(f>start)&(f<=end)
        require(not play[interval].any() and not np.ptp(trace["tick"][interval]),"Pause did not stop play")
        resumed=f[(f>end)&play]
        require(len(resumed)>0 and active[int(resumed[0])-1],"First resumed frame was skipped")
        recovery.append(int(resumed[0]))
        seen=end
        pauses.append(end-start)
    tail=(f>seen)&active
    require(tail.sum()>=3 and np.ptp(trace["tick"][tail])>0,"No recovery")
    return dict(frames=len(trace),applied=int(active.sum()),pauses=pauses,
                toggles=switches,last_before_pause=titles,first_resumed=recovery,final_play=int(tail.sum()),
                sizes=changes.astype(int).tolist(),final_tick=int(trace["tick"][-1]))


def exclusive_blocked():
    try:
        with package32.lock(True):
            pass
    except BlockingIOError:
        return True
    raise RuntimeError("Package exclusive lock unexpectedly acquired")


def drive(display,record,game,home):
    def x(*args):
        return subprocess.check_output(["xdotool",*args],env=display,timeout=8).decode().strip()

    def focus(target):
        x("windowfocus","--sync",target)
        require(x("getwindowfocus","-f")==target,"Focus mismatch")

    def resize(w,h):
        x("windowsize","--sync",win,str(w),str(h))
        geometry=x("getwindowgeometry","--shell",win).splitlines()
        require(f"WIDTH={w}" in geometry and f"HEIGHT={h}" in geometry,"Resize not observed")

        # The X11 server changes geometry before SDL drains its event queue.
        # Await the filter's resize message before sending the pause trigger.
        deadline=time.monotonic()+8.
        marker=f"LNR resize {w} {h}"
        while marker not in (home/"run.log").read_text().splitlines():
            require(time.monotonic()<deadline,"No resize acknowledgement")
            time.sleep(.03)

    def title(enabled):
        deadline=time.monotonic()+60.
        while time.monotonic()<deadline:
            if game.done():
                game.result()
                raise RuntimeError("Game ended before input check")
            caption=x("getwindowname",win)
            label="LNR "+record["name"]+" "+record["sha256"][:12]
            match=re.fullmatch(r"Neverball \| "+re.escape(label)+r" (OFF|ON) \| frame (\d+) \| loaded \| F3",caption)
            if match and (match[1]=="ON")==enabled:
                return int(match[2])
            time.sleep(.04)
        raise RuntimeError("Selected candidate title mismatch")

    def pause_probe():
        # Title frame stores the most recent processed frame. It must stay fixed throughout.
        row=[]
        for active in (False,True,False,True):
            x("key","F3")
            row.append(title(active))
            if len(row)==2:
                time.sleep(.23)
        require(min(row)>0 and len(set(row))==1,"No stable pause frame")
        x("key","Escape")
        return row[0]

    other=x("search","--sync","--onlyvisible","--name","^LNR-Focus-Probe$").splitlines()[0]
    win=x("search","--sync","--onlyvisible","--name","Neverball").splitlines()[0]
    focus(win)
    start=title(False)
    require(start==0,"Default should be off")
    title(True)
    denied=exclusive_blocked()
    time.sleep(.30)
    resize(384,216)
    time.sleep(.36)
    focus(other)
    time.sleep(.32)
    require(x("getwindowfocus","-f")==other,"Lost alternate focus")
    focus(win)
    first=pause_probe()
    time.sleep(.44)
    resize(320,180)
    time.sleep(.40)
    x("key","Escape")
    time.sleep(.32)
    second=pause_probe()
    require(second>first,"No recovery after focus")
    # A low-cadence renderer can miss the bridge's short forward-input window.
    # Inject an independent lateral input after the second return in both levels.
    x("keydown","Left")
    try:
        time.sleep(1.25)
    finally:
        x("keyup","Left")
    return dict(exclusive_blocked=denied,lateral_input="Left",focus=["game","other","game"],
                pause_triggers=["focus-loss","Escape"],titles=[first,second],default_off=True)


def session(home,level,display,receipt):
    record=receipt["spec"]["candidate"]
    pack=package32.location(record["name"])
    # Existing route 5 starts gameplay, enables F3 once and eventually quits cleanly.
    # Diagnostic readback and GPU timing are both disabled.
    with ThreadPoolExecutor(max_workers=1) as pool, redirect_stdout(io.StringIO()):
        future=pool.submit(trials.run,pack/"neverball-s32",pack/"weights.g2",home,5,
                           (320,180),seconds=4,minimum=30,level="map-easy/"+level,
                           sdk=package32.SDK,private_display=display,capture=False,deadline=90)
        events=drive(display,record,future,home)
        status=future.result()
    identity=package32.check_run(home,status,receipt)
    require(not status["run"]["capture"] and not any(home.glob("*.rgba")),"Unexpected capture")
    require(not status["errors"] and not status["counts"]["missed"],"Rendering errors")
    log=(home/"run.log").read_text()
    toggles=[(int(i),int(v)) for i,v in re.findall(r"^toggle (\d+) ([01])$",log,re.M)]
    dimensions=re.findall(r"^LNR resize (\d+) (\d+)$",log,re.M)
    require(dimensions==[("384","216"),("320","180")],"Filter did not resize")
    analysis=inspect(proof.rows(home),toggles,events["titles"])
    movement=max(status["x_range"],status["z_range"])
    require(status["inputs"]>0 and movement>.01,"No play motion")
    return dict(level=level,events=events,trace=analysis,identity=identity,errors=status["errors"],
                init_ms=status["init_ms"],inputs=status["inputs"],movement=movement,
                trace_sha=sha(home/"frames.csv"),clean_exit=True)


def run(name,out):
    record,_=candidate(name)
    pack=package32.location(name)
    require(pack.is_dir() and (WORK/"client.lock").is_file(),"Install the model first")
    out=game_deps.private(out)
    out.mkdir(mode=0o700,exist_ok=False)
    result=dict(model=name,sha256=record["sha256"],test="lifecycle only",capture=False,
                private_xvfb=True,sessions=[])
    with game_deps.display(game_deps.env(package32.SDK,out/"server"),out/"xvfb",960,640) as display:
        display["LP_NUM_THREADS"]="1"
        helper=("import tkinter as t; w=t.Tk(); w.title('LNR-Focus-Probe'); "
                "w.geometry('96x64+2+2'); w.mainloop()")
        target=subprocess.Popen([sys.executable,"-c",helper],env=display,cwd=out)
        try:
            with package32.lock(False):
                receipt=package32.audit(name)
                for level in ("easy","fence"):
                    result["sessions"].append(session(out/level,level,display,receipt))
                require(package32.audit(name)==receipt,"Package changed during test")
        finally:
            if target.poll() is None:
                target.terminate()
            target.wait(timeout=5)
    result["package_unchanged"]=True
    result["tool_sha256"]=sha(Path(__file__))
    with (out/"lifecycle32.json").open("x") as fp:
        json.dump(result,fp,indent=2,allow_nan=False)
        fp.write("\n")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(run(args.model,args.out),allow_nan=False))
