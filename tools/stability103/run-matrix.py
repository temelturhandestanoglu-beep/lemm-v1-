"""Controlled Windows game launch/capture; inventory-only without a provisioned lab profile."""
import argparse
import ctypes
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import re
import zipfile
import sys
import time

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("metrics",HERE.parent/"analyze-stability103.py")
metrics=importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)
VERSIONS=json.loads((HERE/"matrix.json").read_text())["versions"]
CURRENT_VERSION=VERSIONS[-1]
def digest(path):
    with Path(path).open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()
def save(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def slug(row):return "-".join(row[k].replace(" ","_") for k in ("case","game","mode","version"))
def wait_for(test,timeout,description):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if test():return
        time.sleep(.05)
    raise TimeoutError(description)
def launch(row,profile,settings,out):
    # _winapi uses the same Windows CreateProcessW implementation as subprocess.Popen,
    # retaining the primary thread handle so first Present cannot race ETW startup.
    import _winapi
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.ResumeThread.argtypes=[ctypes.c_void_p];kernel.ResumeThread.restype=ctypes.c_uint32
    config=profile["builds"][row["version"]][row["game"]]
    exe=Path(config["exe"]).resolve()
    args=list(config.get("args",[]))
    if digest(exe)!=config["exe_sha256"]:raise ValueError("Game executable differs from pinned build")
    # Identify installed bytes against the pinned ZIP, not a directory or version label.
    package=Path(config["package"]).resolve()
    package_id=digest(package)
    if package_id!=config["package_sha256"]:raise ValueError("Release archive identity mismatch")
    if row["version"]=="1.02" and package_id!="1e723261b5bb9a8b8bc4c2104478db9f529c10ff14918a7c2cde961c9c277af3":
        raise ValueError("Wrong historical 1.02 release archive")
    if row["version"]=="1.03" and package_id!="f9c607f2e757451d92c5ea6fbab2a7d97617f838e9608b6c98de5f43b5a31090":
        raise ValueError("Wrong historical 1.03 release archive")
    if not config.get("modules"):raise ValueError("No installed mod module identities")
    with zipfile.ZipFile(package) as archive:
        for filename,member in config["modules"].items():
            with archive.open(member) as stream:expected=hashlib.file_digest(stream,"sha256").hexdigest()
            if digest(filename)!=expected:raise ValueError("Installed mod does not match package: "+filename)
    identities={str(k):digest(k) for k in config["modules"]}
    save(out/"release.json",dict(version=row["version"],package_sha256=package_id,game_sha256=config["exe_sha256"],
                                 installed_sha256=identities,presentmon_sha256=digest(profile["presentmon"])))
    capture=out/"capture"
    env=dict(os.environ,LEMMYLEVNI_STABILITY_TRACE="1",LEMMYLEVNI_CASE=row["case"],LEMMYLEVNI_VERSION=row["version"],
             LEMMYLEVNI_MODE=row["mode"],LEMMYLEVNI_EVIDENCE=str(out),LEMMYLEVNI_PHASE=row.get("phase","single"))
    def action(name,timeout):
        cmd=settings[name]
        if not isinstance(cmd,list) or not cmd or not all(isinstance(x,str) for x in cmd):raise ValueError("Expected argv: "+name)
        with (out/(name+".log")).open("wb") as log:
            subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout,check=True)
    # Prepare is a site-specific deterministic replay driver: select the save/preset, apply
    # DRED before device creation, manage cold caches when required, and reserve exact log paths.
    action("prepare",180)
    for filename,expected in identities.items():
        if digest(filename)!=expected:raise ValueError("Unexpected module after scenario preparation")
    proc,thread,pid,_=_winapi.CreateProcess(str(exe),subprocess.list2cmdline([str(exe),*args]),
        None,None,False,0x4,env,str(exe.parent),subprocess.STARTUPINFO())
    env["LEMMYLEVNI_PID"]=str(pid)
    collectors=[]
    try:
        # The capture script takes string[] log paths via splatting to avoid native -File's
        # array binding limitations on PowerShell. All dynamic arguments travel through JSON.
        processes=[("capture",{})]
        if row["game"]=="AC IV x86":
            host=Path(config["host_exe"]).resolve()
            if digest(host)!=config["host_sha256"]:raise ValueError("x64 host image mismatch")
            processes=[("game-capture",{}),("capture",dict(SpawnedHostPath=str(host)))]
        with ExitStack() as stack:
            for channel,extra in processes:
                entry=out/(channel+"-arguments.json")
                save(entry,dict(PresentMonPath=profile["presentmon"],GameProcessId=pid,DurationSeconds=row["seconds"]+15,
                                Mode=row["mode"],OutputDirectory=str(out/channel),LogPath=settings["logs"],**extra))
                child_env={**env,"LEMMYLEVNI_CAPTURE_ARGS":str(entry),
                           "LEMMYLEVNI_CAPTURE_SCRIPT":str(HERE.parent/"capture-stability103.ps1")}
                cmd=[profile.get("pwsh","pwsh"),"-NoProfile","-Command",
                     "$a=Get-Content -Raw -LiteralPath $env:LEMMYLEVNI_CAPTURE_ARGS|ConvertFrom-Json -AsHashtable; & $env:LEMMYLEVNI_CAPTURE_SCRIPT @a"]
                log=stack.enter_context((out/(channel+"-driver.log")).open("wb"))
                collectors.append(subprocess.Popen(cmd,env=child_env,stdout=log,stderr=subprocess.STDOUT))
            def ready():
                if any(c.poll() is not None for c in collectors):raise RuntimeError("PresentMon startup failed")
                return all((out/channel/"etw-ready").is_file() for channel,_ in processes)
            wait_for(ready,25,"ETW startup before game resume")
            if kernel.ResumeThread(thread)!=1:raise OSError("ResumeThread failed")
            action("drive",row["seconds"]+10)
            for c in collectors:
                if c.wait(timeout=row["seconds"]+45):raise RuntimeError("Capture incomplete")
        action("observe",30)
        # Trigger a normal in-game exit so restart tests persist actual settings. A cleanup
        # kill is only for failed lab runs and never satisfies a normal teardown gate.
        action("quit",20)
        if _winapi.WaitForSingleObject(proc,15000)!=0:raise TimeoutError("Normal game exit timed out")
        for channel,_ in processes:
            data=metrics.analyze(out/channel)
            save(out/channel/"analysis.json",data)
        analysis=metrics.analyze(capture)
        # Actual game replay instrumentation must write native observations; selected INI
        # values or pre-filled declarations cannot establish effective settings or grouping.
        return analysis
    finally:
        for collector in collectors:
            if collector.poll() is None:
                # Kill only this owned collector and its PresentMon descendant.
                subprocess.run(["taskkill.exe","/PID",str(collector.pid),"/T","/F"],capture_output=True,timeout=10)
        if _winapi.WaitForSingleObject(proc,0)==258:_winapi.TerminateProcess(proc,1)
        _winapi.CloseHandle(thread);_winapi.CloseHandle(proc)
def load_controls(file):
    controls=json.loads(file.read_text(encoding="utf-8-sig"))
    required=json.loads((HERE/"matrix.json").read_text())["controls"]
    if set(required)-set(controls) or any(controls[k] is None for k in required):raise ValueError("Incomplete effective controls")
    return {k:controls[k] for k in required}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--lab",type=Path)
    p.add_argument("--case",choices=["G%02d"%i for i in range(1,14)])
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    profile=json.loads(a.lab.read_text(encoding="utf-8-sig")) if a.lab else None
    planned=metrics.matrix_plan()
    if a.case:planned=[r for r in planned if r["case"]==a.case]
    rows=[]
    for row in planned:
        record=dict(**row,status="NOT_RUN",parts=[])
        rows.append(record)
        if os.name!="nt" or not profile:
            record["reason"]="Windows + provisioned RX 9070 XT game lab unavailable"
            continue
        try:
            cfg=profile["scenarios"][row["case"]][row["game"]]
            phases=["before-restart","after-restart"] if row["case"]=="G10" and row["version"]!="1.0" else ["single"]
            for phase in phases:
                part=out/slug(row)/phase;part.mkdir(parents=True)
                data=launch(dict(row,phase=phase),profile,cfg,part)
                # Accompany every post-run controls snapshot with capture, not a copied planned preset.
                ctl=part/"effective-controls.json"
                settings=load_controls(ctl)
                # Historical live G10 traverses both owner states in one process.
                transitions={}
                if row["case"]=="G10" and row["version"]=="1.0":
                    transitions={key:load_controls(part/(key+"-controls.json")) for key in ("before-restart","after-restart")}
                expected=dict(backend=row["nr"],motion=row["motion"],multiplier=row["multiplier"])
                if row["case"] in ("G01","G02","G03","G04","G05","G06","G07","G08","G09"):expected["provider"]=row["fg"]
                if row["case"]=="G10" and phase!="single":
                    expected["provider"]="ANR" if phase=="before-restart" else "XeFG"
                if any(v is not None and settings[k]!=v for k,v in expected.items()):
                    raise ValueError("Scenario does not match measured controls")
                if transitions and (transitions["before-restart"]["provider"]!="ANR" or transitions["after-restart"]["provider"]!="XeFG"):
                    raise ValueError("Historical live transition unobserved")
                record["parts"].append(dict(phase=phase,manifest=data["manifest_sha256"],capture=str(part.relative_to(out)),
                                            controls=settings,transitions=transitions,controls_sha256=digest(ctl)))
            record["status"]="CAPTURED"
        except (OSError,KeyError,TypeError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
            record.update(status="INCONCLUSIVE",reason=str(e))
        save(out/"matrix-progress.json",rows)
    save(out/"matrix.json",rows)
    gates=judge(out,rows)
    save(out/"acceptance.json",gates)
    print(gates["decision"],"capture count",sum(r["status"]=="CAPTURED" for r in rows),"of",len(rows))
    return 0 if gates["decision"]=="GO" else 2

def lifecycle_cycles(scope):
    counts=scope.get("completedActionCounts")
    if counts is None:return None
    required={"resize","format-only-resize","alt-tab","fullscreen"}
    if not isinstance(counts,dict) or any(type(counts.get(k)) is not int or counts[k]<0 for k in required):
        raise ValueError("Invalid independently observed lifecycle action counts")
    return required<=set(scope.get("completedActions",[])) and all(counts[k]>=50 for k in required)

def judge(root,rows):
    # Only close directly testable gates. Absence of scope witnesses is unknown even for zero counts.
    values={f"K{i:02d}":[] for i in range(1,15)}
    controls={}
    release_ids={}
    for r in rows:
        if r["status"]!="CAPTURED":continue
        for part in r["parts"]:
            ident=(r["case"],r["game"],r["mode"],part["phase"])
            if part.get("transitions"):
                for stage,ctl in part["transitions"].items():controls.setdefault((*ident[:3],stage),{})[r["version"]]=ctl
            else:controls.setdefault(ident,{})[r["version"]]=part["controls"]
            if digest(root/part["capture"]/"effective-controls.json")!=part["controls_sha256"]:
                raise ValueError("Effective settings changed since capture")
            release=json.loads((root/part["capture"]/"release.json").read_text(encoding="utf-8"))
            release_ids.setdefault(r["version"],set()).add(release["package_sha256"])
            file=root/part["capture"]/"capture"
            result=metrics.analyze(file)
            if result["manifest_sha256"]!=part["manifest"]:raise ValueError("Capture changed")
            if r["version"]!=CURRENT_VERSION:continue
            # Per-game evidence must identify an actual presentation chain; never select by FPS.
            actionable=[c for c in result["swapchains"] if c["scope"]]
            if len(actionable)!=1:continue
            c=actionable[0];s=c["scope"];counts=c["lifecycle_observed_counts"]
            gpu=s.get("adapter",{})
            inv=json.loads((file/"capture.json").read_text(encoding="utf-8-sig")).get("adapter_inventory")
            if inv:
                gpus=json.loads(metrics.recorded_file(file,inv).read_text(encoding="utf-8-sig"))
                match=any("9070 XT" in x["Name"] and x["DriverVersion"]==part["controls"]["driver"] for x in gpus)
                values["K01"].append(bool(match and gpu.get("vendorId")==0x1002 and "9070 XT" in gpu.get("description","")
                                    and gpu.get("software") is False and gpu.get("deviceLuid") and gpu.get("gameDevice") is True))
            if r["game"]=="Warhammer" and r["case"] in ("G01","G02","G03"):
                stats=c["unexpected_one_frame"]
                values["K02"].append(stats["below_one_percent"] if stats else None)
            fg_expected=r["case"] in {"G01","G02","G03","G04","G05","G07","G08"}
            fg_observed=(c["generated_requested"] or 0)>0 and (c["displayed_verified"] or {}).get("generated",0)>0
            for gate,field in [("K03","unexpectedReset"),("K04","activeIdentityMismatch"),("K05","staleUsed"),
                               ("K06","ipcHang"),("K08","completeInputsMissingExact"),("K11","blockedSecond")]:
                if gate=="K06" and r["game"]!="AC IV x86":continue
                if gate=="K08" and r["case"] not in ("G04","G05"):continue
                if gate in ("K04","K05") and fg_expected and not fg_observed:values[gate].append(None)
                elif gate=="K08" and not (counts["exact"] or 0)>0:values[gate].append(None)
                else:values[gate].append(None if counts[field] is None else counts[field]==0)
            if r["mode"]=="stability":
                if all(type(s.get(k)) is bool for k in ("dredBeforeDevice","breadcrumbs","pageFault")):
                    ev=json.loads((file/"capture.json").read_text(encoding="utf-8-sig")).get("windows_events")
                    values["K07"].append(None if not ev or counts["deviceRemoved"] is None or counts["tdr"] is None else
                        (all(s[k] for k in ("dredBeforeDevice","breadcrumbs","pageFault")) and counts["deviceRemoved"]==counts["tdr"]==0
                         and not any(k.startswith("dxgi_error_device_") for k in result["diagnostic_lines"])
                         and not any(x.get("id")==4101 or x.get("id")==1001 and re.search(r"LiveKernelEvent|VIDEO_TDR",x.get("xml",""),re.I)
                                     for x in json.loads(metrics.recorded_file(file,ev).read_text(encoding="utf-8-sig")))))
            if r["nr"]=="Daniel":
                failures=c["daniel_failures"]
                values["K09"].append(None if s.get("danielFailureCoverage")!="complete" else all(
                    x.get("stage") and (bool(x.get("exception")) or type(x.get("hresult")) is int or
                                        x.get("callState")=="NotCalled" and x.get("hresult") is None) for x in failures))
            if r["mode"]=="benchmark":
                names=["presentMs"]+(["ipcWaitMs"] if r["game"]=="AC IV x86" else [])
                stats=[c["durations_ms"][name] for name in names]
                values["K10"].append(None if s.get("normalTimingCoverage")!="complete" or any(not x for x in stats) else
                                     s.get("dredBeforeDevice") is False and all(x["max"]<100 for x in stats))
            if r["case"]=="G12":
                cycles=lifecycle_cycles(s)
                values["K12"].append(None if cycles is None or counts["resizeCrash"] is None or counts["deadlock"] is None
                    else cycles and counts["resizeCrash"]==0 and counts["deadlock"]==0)
            if r["case"]=="G13":
                values["K13"].append(None if counts["deadlock"] is None or counts["tdr"] is None else
                    c["observed_seconds"]>=3600 and result["capture_continuous"] is True and counts["deadlock"]==counts["tdr"]==0)
    for group in controls.values():
        values["K14"].append(None if set(group)!=set(VERSIONS) else all(group[v]==group[VERSIONS[0]] for v in VERSIONS))
    identities_ok=(len(release_ids)==3 and all(len(ids)==1 for ids in release_ids.values())
                   and len(set.union(*release_ids.values()))==3)
    full=(len(rows)==len(metrics.matrix_plan()) and identities_ok and all(r["status"]=="CAPTURED" for r in rows))
    counts={k:len(v) for k,v in values.items()}
    # G10 includes an extra restart session; every applicable candidate part needs a witness.
    need=dict.fromkeys(values,0)
    for r in metrics.matrix_plan():
        if r["version"]!=CURRENT_VERSION:continue
        n=2 if r["case"]=="G10" else 1
        gates=["K01","K03","K04","K05","K11"]
        if r["case"] in ("G01","G02","G03"):gates+=["K02"]
        if r["game"]=="AC IV x86":gates+=["K06"]
        if r["mode"]=="stability":gates+=["K07"]
        if r["case"] in ("G04","G05"):gates+=["K08"]
        if r["nr"]=="Daniel":gates+=["K09"]
        if r["mode"]=="benchmark":gates+=["K10"]
        if r["case"]=="G12":gates+=["K12"]
        if r["case"]=="G13":gates+=["K13"]
        for k in gates:need[k]+=n
    # G10 historical live-switch and restart phases are not equivalent session parts.
    # K14 pairs effective settings for the common initial and final provider states separately.
    need["K14"]=need["K01"]
    gates={k:"FAIL" if False in v else "PASS" if full and len(v)>=need[k] and all(x is True for x in v) else "UNMEASURED"
           for k,v in values.items()}
    return dict(decision="GO" if full and all(x=="PASS" for x in gates.values()) else "NO_GO",
                gates=gates,observations=counts,required_observations=need,all_captures_completed=full)

if __name__=="__main__":raise SystemExit(main())
