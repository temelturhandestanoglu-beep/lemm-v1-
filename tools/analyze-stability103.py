#!/usr/bin/env python3
"""Analyze and seal-scope an actual Windows capture. Unknowns remain null."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("previous", HERE/"analyze-stability102.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
require, distribution, recorded_file = base.require, base.distribution, base.recorded_file
GAMES = ["Warhammer", "Resynced", "AC IV x86"]
METRICS = "ipcSendMs ipcWaitMs hostSdkCallMs queueDrainMs providerDestroyMs swapchainReleaseMs presentMs fenceWaitMs".split()
TYPES = {"application":"real","intel xefg":"generated","intel xess-fg":"generated","amd afmf":"generated",
         "repeated":"repeated"}
def matrix_plan():
    spec = json.loads((HERE/"stability103/matrix.json").read_text())
    result = []
    for i, (case, game, nr, motion, fg, multiple) in enumerate(spec["cases"]):
        for entry in GAMES if game=="each" else [game]:
            for mode in spec["modes"]:
                # Rotate version order across scenarios. Cold and restart are separate sessions.
                versions=spec["versions"]
                for version in versions[i%3:]+versions[:i%3]:
                    result.append(dict(case=case,game=entry,nr=nr,motion=motion,fg=fg,multiplier=multiple,
                                       version=version,mode=mode,seconds=3600 if case=="G13" else 600 if case=="G12" else 120))
    return result

def one_frame(rows):
    excluded = Counter()
    eligible = unexpected = total = 0
    for reason, generated_displayed in rows:
        total += 1
        if reason in {"scene-cut","user-bypass"}:
            excluded[reason]+=1
        else:
            eligible+=1
            unexpected+=int(generated_displayed==0)
    return dict(all_rendered=total,eligible=eligible,unexpected_single=unexpected,excluded=dict(excluded),
                rate=unexpected/eligible if eligible else None,
                below_one_percent=(100*unexpected<eligible) if eligible else None)

def integer(x, name, minimum=0):
    require(type(x) is int and x>=minimum,"Invalid "+name)
    return x

def addr(x):
    value=int(str(x),0)
    require(value>0,"Missing swapchain")
    return value

def stage_record(spans, obj, file, start, end):
    """Real call spans have their own process/thread scope, never an inferred render key."""
    qpc=integer(obj["qpcStart"],"stage qpcStart",1)
    if qpc<start or qpc>end:return
    phase=obj.get("phase")
    require(phase in {"running","returned","exception","not-returned"},"Invalid stage phase")
    require(obj.get("metric") in METRICS and isinstance(obj.get("site"),str) and 0<len(obj["site"])<=63,
            "Invalid stage identity")
    thread=integer(obj["threadId"],"stage threadId",1)
    key=(file,integer(obj["spanId"],"stage spanId",1))
    owner=int(str(obj["owner"]),0);require(owner>=0,"Invalid stage owner")
    first=obj.get("firstUse")
    require(first is None or type(first) is bool,"Invalid first-use classification")
    signature=(obj["pid"],thread,obj["metric"],obj["site"],owner,qpc,obj["resultDomain"],first)
    require(obj["resultDomain"] in {"XeFG","FFX","NGX","Win32Wait","COM-refcount","HRESULT"},"Unknown native result domain")
    row=spans.setdefault(key,dict(signature=signature,begin=None,finish=None))
    require(row["signature"]==signature,"Conflicting stage span")
    require(len(spans)<=2_000_000,"Stage span limit exceeded")
    if phase=="running":
        require(row["begin"] is None and row["finish"] is None,"Duplicate or late stage begin")
        require(all(obj.get(k) is None for k in ("qpcEnd","durationMs","nativeResult","success")),
                "Running stage has fabricated completion")
        row["begin"]=obj
    else:
        finish=integer(obj["qpcEnd"],"stage qpcEnd",1)
        require(finish>=qpc,"Negative stage duration")
        base.number(obj["durationMs"],"stage durationMs")
        if phase=="returned":
            integer(obj["nativeResult"],"nativeResult")
            require(type(obj.get("success")) is bool,"Missing native return outcome")
        else:require(obj.get("nativeResult") is None and obj.get("success") is None,"Unreturned stage has a native result")
        require(row["finish"] is None,"Duplicate stage completion")
        if finish<=end:row["finish"]=obj

def summarize_stages(spans):
    groups={}
    for (file,_),span in spans.items():
        pid,thread,metric,site,owner,_,domain,first=span["signature"]
        key=(file,pid,thread,metric,site,owner,domain)
        row=groups.setdefault(key,dict(file=file,pid=pid,thread_id=thread,metric=metric,site=site,owner=hex(owner),
            result_domain=domain,spans=0,open_at_capture_end=0,missing_begin=0,returned_failures=0,
            phases=Counter(),native_results=Counter(),durations=[],first_use=[],subsequent_use=[],use_unknown_spans=0))
        row["spans"]+=1
        row["missing_begin"]+=span["begin"] is None
        row["use_unknown_spans"]+=first is None
        finish=span["finish"]
        if finish is None:
            row["open_at_capture_end"]+=1;row["phases"]["running"]+=1
        else:
            row["phases"][finish["phase"]]+=1;row["durations"].append(float(finish["durationMs"]))
            if first is True:row["first_use"].append(float(finish["durationMs"]))
            elif first is False:row["subsequent_use"].append(float(finish["durationMs"]))
            if finish["phase"]=="returned":
                row["returned_failures"]+=not finish["success"]
                row["native_results"][str(finish["nativeResult"])]+=1
    for row in groups.values():
        row["duration_ms"]=distribution(row.pop("durations"))
        row["first_use_duration_ms"]=distribution(row.pop("first_use"))
        row["subsequent_use_duration_ms"]=distribution(row.pop("subsequent_use"))
        row["phases"]=dict(row["phases"]);row["native_results"]=dict(row["native_results"])
        row["scope"]="native-call; no inferred swapchain or render-frame attribution"
    return list(groups.values())

def summarize_copy_memory(frames):
    """Observed owned copies only; never a total-VRAM or proprietary-model estimate."""
    samples=[]
    fields="bytes activeBytes retiredBytes peakBytes peakRetiredBytes resourcesObserved replacementsPublished refusals".split()
    for chain in frames.values():
        for frame in chain.values():
            value=frame.get("copyMemory")
            if value is None:continue
            require(isinstance(value,dict) and value.get("scope")=="process-owned-copies","Invalid memory scope")
            row={key:integer(value[key],key) for key in fields}
            require(row["bytes"]==row["activeBytes"]+row["retiredBytes"] and
                    row["peakBytes"]>=row["bytes"] and row["peakRetiredBytes"]>=row["retiredBytes"] and
                    row["peakBytes"]>=row["peakRetiredBytes"] and
                    row["resourcesObserved"]>=row["replacementsPublished"],"Inconsistent copy memory snapshot")
            samples.append(row)
    if not samples:return None
    return dict(scope="process-owned-copies; excludes vendor caches, model weights and untracked allocations",
        samples=len(samples),max_observed_bytes=max(x["bytes"] for x in samples),
        lifetime_peak_bytes=max(x["peakBytes"] for x in samples),
        lifetime_retired_peak_bytes=max(x["peakRetiredBytes"] for x in samples),
        counters={key:dict(min=min(x[key] for x in samples),max=max(x[key] for x in samples))
                  for key in ("resourcesObserved","replacementsPublished","refusals")})

def parse_log_records(root, meta, target, start, end):
    logs=meta.get("logs",[])
    complete=bool(logs) and not meta.get("log_errors") and all(not x.get("truncated") and not x.get("rotated") for x in logs)
    frames=defaultdict(dict)
    raw=defaultdict(dict)
    seals={}
    timings=defaultdict(list)
    contextual_timings=defaultdict(list)
    diagnostics=Counter()
    stages={}
    for record in logs:
        path=recorded_file(root,record)
        require(path.stat().st_size<=2*1024**3,"Log size limit")
        with path.open(encoding="utf-8-sig",errors="replace") as stream:
            for line in stream:
                lower=line.lower()
                for token in ("dxgi_error_device_hung","dxgi_error_device_reset","dxgi_error_device_removed"):
                    if token in lower: diagnostics[token]+=1
                # Legacy host measurements lack an exact shared PID/QPC or cover more than one
                # process. Preserve their own scope instead of attaching them to an ETW frame.
                if "session=" in line:
                    for key,value in re.findall(r'\b('+'|'.join(METRICS)+r')=([0-9]+(?:\.[0-9]+)?)',line):
                        contextual_timings[(record["file"],key)].append(base.number(value,key))
                for marker in ("dred enabled before d3d12 device creation","dred configuration unavailable",
                               "dred breadcrumb","dred page fault","dred existing allocation","dred freed allocation"):
                    if marker in lower: diagnostics[marker]+=1
                match=re.search(r'\bLEMMYLEVNI_(FRAME|DISPLAY|SCOPE|STAGE)103 (\{.*\})\s*$',line)
                if not match:continue
                kind=match[1]
                obj=json.loads(match[2])
                require(obj.get("schema")==1,"Unknown event schema")
                if obj["pid"]!=target: continue # separate host PID; never mix
                if kind=="STAGE":
                    stage_record(stages,obj,record["file"],start,end)
                    continue
                chain=addr(obj["swapchain"])
                qpc=integer(obj["qpcStart"],"qpcStart")
                if qpc<start or qpc>end:continue
                if kind=="FRAME":
                    finish=integer(obj["qpcEnd"],"qpcEnd")
                    if finish>end: continue
                    require(finish>=qpc,"Negative duration")
                    # An observed native call may have no source token. Keep its
                    # zero identity as unknown rather than fabricating a frame.
                    minimum_identity=0 if obj.get("exact") is False else 1
                    key=tuple(integer(obj[k],k,0 if k=="viewportId" else minimum_identity)
                              for k in ("sessionGeneration","swapchainGeneration","viewportId","renderFrameId","presentId"))
                    require(key not in frames[chain],"Duplicate runtime identity")
                    frames[chain][key]=obj
                    if "presentDurationUs" in obj:
                        timings[(chain,"presentMs")].append(base.number(obj["presentDurationUs"],"presentDurationUs")/1000)
                    for name in METRICS:
                        if name!="presentMs" and obj.get(name) is not None:
                            timings[(chain,name)].append(base.number(obj[name],name))
                elif kind=="DISPLAY":
                    # Exact OS coordinates and explicit group key from a raw ETW adapter. The
                    # collector must not fabricate group closure from FrameId or timestamp order.
                    key=tuple(integer(obj[k],k) for k in ("cpuStartQpc","vidPnSourceId","layerIndex","osPresentId"))
                    require(key not in raw[chain],"Duplicate raw display key")
                    raw[chain][key]=obj
                else:
                    require(chain not in seals,"Conflicting raw evidence coverage")
                    seals[chain]=obj
    return frames,raw,seals,timings,contextual_timings,diagnostics,complete,summarize_stages(stages)

def analyze(root, minimum=300):
    require(minimum>=2,"At least two samples required")
    manifest=root/"capture.json"
    require(not manifest.is_symlink() and (root/"capture.sha256").read_text().strip()==hashlib.sha256(manifest.read_bytes()).hexdigest(),
            "Capture manifest seal mismatch")
    m=json.loads(manifest.read_text(encoding="utf-8-sig"))
    require(m.get("schema")==103 and m.get("os")=="Windows" and m.get("capture_completed") is True
            and m.get("presentmon_exit_code")==0 and m.get("timed_out") is False,"Incomplete capture")
    start,end,frequency,target=(integer(m[k],k,1) for k in ("qpc_start","qpc_end","qpc_frequency","process_id"))
    require(start<end and bool(m["process_start_utc"]),"Invalid process/time identity")
    for field in ("adapter_inventory","windows_events"):
        if field in m:recorded_file(root,m[field])
    pm_warnings=[]
    for item in m.get("diagnostics",[]):
        log=recorded_file(root,item)
        for line in log.read_text(encoding="utf-8-sig",errors="replace").splitlines():
            if re.search(r"\b(?:lost|dropped)\s+(?:etw\s+)?(?:events|buffers)\b|\b(?:events|buffers)\s+lost\b",line,re.I):
                pm_warnings.append(line[:512])
    frames,raw,seals,timings,legacy,diagnostics,logs_complete,stages=parse_log_records(root,m,target,start,end)
    path=recorded_file(root,m["csv"])
    require(path.stat().st_size<=2*1024**3,"CSV size limit")
    chains={}
    total=0
    with path.open(encoding="utf-8-sig",newline="") as stream:
        reader=csv.DictReader(stream)
        names=reader.fieldnames or []
        require(len(names)==len(set(names)) and {"ProcessID","SwapChainAddress","CPUStartQPC"}<=set(names),"Missing or duplicate identity columns")
        for row in reader:
            require(None not in row and all(v is not None for v in row.values()),"Malformed row")
            require(int(row["ProcessID"])==target,"Foreign PID")
            chain=addr(row["SwapChainAddress"])
            qpc=int(row["CPUStartQPC"])
            require(start<=qpc<=end,"QPC outside capture")
            grp=chains.setdefault(chain,dict(first=qpc,last=qpc,counts=Counter(real=0,generated=0,repeated=0),
                    seen=set(),grouped=defaultdict(Counter),durations=[],unknown=0,not_displayed=0,unverified_raw=0,modes=Counter(),rows=0))
            require(qpc>=grp["last"],"Backward swapchain QPC")
            if qpc==grp["last"] and grp["rows"]:
                require(all(str(row.get(k,"")).isdigit() for k in ("VidPnSourceId","LayerIndex","PresentId")),
                        "Repeated QPC without distinct OS output coordinates")
            grp["last"]=qpc;grp["rows"]+=1
            total+=1;require(total<=2_000_000,"CSV row limit exceeded")
            tag=TYPES.get(str(row.get("FrameType","")).strip().lower())
            duration=row.get("DisplayedTime")
            grp["modes"][row.get("PresentMode","unknown")]+=1
            if not tag or duration in (None,""):grp["unknown"]+=1
            if duration=="NA":grp["not_displayed"]+=1
            elif duration not in ("",None):
                value=base.number(duration,"DisplayedTime")
                if value>0:
                    grp["durations"].append(value)
                    if tag:grp["counts"][tag]+=1
                else:grp["unknown"]+=1
            else: continue
            fields=("VidPnSourceId","LayerIndex","PresentId")
            if all(str(row.get(k,"")).isdigit() for k in fields):
                key=(qpc,*(int(row[k]) for k in fields))
                require(key not in grp["seen"],"Duplicate OS output key")
                grp["seen"].add(key)
                witness=raw[chain].get(key)
            else:witness=None
            if not witness or tag is None or witness.get("kind")!=tag or witness.get("displayed") is not (duration!="NA"):
                grp["unverified_raw"]+=1
            elif duration!="NA" and tag in ("real","generated"):
                group=tuple(witness.get("renderKey",[]))
                if group in frames[chain]:grp["grouped"][group][tag]+=1
    require(total>=minimum,"Insufficient samples")
    rows=[]
    for chain,g in chains.items():
        events=frames[chain]
        records=list(events.values())
        seal=seals.get(chain,{})
        # Stock CSV can relabel unspecified/repeated frames as Application. Verify exact raw
        # evidence and complete coverage before using it to decide a frame-type-dependent gate.
        closed=(not pm_warnings and logs_complete and m.get("process_continuous") is True and seal.get("source")=="raw-etw"
                and seal.get("processStartUtc")==m["process_start_utc"]
                and type(seal.get("lostEvents")) is int and type(seal.get("lostBuffers")) is int
                and seal["lostEvents"]==seal["lostBuffers"]==0
                and seal.get("rawOutputs")==g["rows"]==len(raw[chain]) and g["rows"]>=minimum
                and not g["unknown"] and not g["unverified_raw"] and bool(g["durations"]))
        grouped=(closed and bool(records) and seal.get("groupClosure")=="explicit"
                 and seal.get("renderedGroups")==len(records)
                 and all(x.get("groupClosed") is True and g["grouped"][key]["real"]==1 for key,x in events.items())
                 and sum(n["generated"] for n in g["grouped"].values())==g["counts"]["generated"]
                 and sum(n["real"] for n in g["grouped"].values())==g["counts"]["real"])
        def summed(k):
            if not records or any(type(x.get(k)) is not int or x[k]<0 for x in records):return None
            return sum(x[k] for x in records)
        def observed(k):
            if not records or any(type(x.get(k)) is not bool for x in records):return None
            return sum(x[k] for x in records)
        def reason(x):
            explicit=x.get("intentionalFallback") is True
            return x.get("fallbackReason") if explicit and x.get("fallbackReason") in ("scene-cut","user-bypass") else None
        values={k:distribution(timings[(chain,k)]) for k in METRICS}
        requested,completed=summed("generatedRequested"),summed("generatedCompleted")
        verified=dict(g["counts"]) if closed else None
        eligible=[(reason(x),g["grouped"][key]["generated"]) for key,x in events.items()]
        reset=Counter(str(x["resetReason"]) for x in records if x.get("resetReason") not in (None,0,"none"))
        fallbacks=Counter(str(x["fallbackReason"]) for x in records if x.get("fallbackReason"))
        rows.append(dict(identity=hex(chain),samples=g["rows"],observed_seconds=(g["last"]-g["first"])/frequency,
            first_qpc=g["first"],last_qpc=g["last"],present_modes=dict(g["modes"]),csv_displayed=dict(g["counts"]),
            undisplayed_rows=g["not_displayed"],unknown_rows=g["unknown"],displayed_verified=verified,
            raw_etw_verified=closed,raw_groups_closed=grouped,displayed_time_ms=distribution(g["durations"]),
            generated_requested=requested,generated_completed=completed,
            generated_drop_fraction=(requested-verified["generated"])/requested if grouped and requested
                                       and verified["generated"]<=requested else None,
            unexpected_one_frame=one_frame(eligible) if grouped else None,
            lifecycle_records=len(records),lifecycle_observed_counts={k:observed(k) for k in
                ("exact","stateValid","producerOrdered","producerCompleted","activeIdentityMismatch","staleUsed","unexpectedReset",
                 "completeInputsMissingExact","ipcHang","blockedSecond","resizeCrash","deadlock","deviceRemoved","tdr")},
            durations_ms=values,reset_reasons=dict(reset),fallback_reasons=dict(fallbacks),
            f5_degraded_ms=summed("f5DegradedUs")/1000 if summed("f5DegradedUs") is not None else None,
            confidence_fallbacks=observed("confidenceFallback"),late_drops=observed("lateDrop"),
            daniel_failures=[x["danielFailure"] for x in records if x.get("danielFailure")],
            scope=seal if closed else None))
    return dict(schema=103,decision="INCONCLUSIVE",process_id=target,process_start_utc=m["process_start_utc"],
                total_samples=total,swapchains=rows,manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                internal_logs_complete=logs_complete,diagnostic_lines=dict(diagnostics),presentmon_loss_diagnostics=pm_warnings,
                legacy_timing_by_log=[dict(file=f,metric=k,ms=distribution(v)) for (f,k),v in legacy.items()],
                stage_timings=stages,copy_memory=summarize_copy_memory(frames),
                collector_mode=m.get("mode"),capture_continuous=m.get("process_continuous"),
                physical_gpu_identity_verified=False,product_stability_verified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--capture",type=Path,required=True)
    p.add_argument("--min-samples",type=int,default=300)
    a=p.parse_args()
    try: report=analyze(a.capture,a.min_samples)
    except (ValueError,KeyError,TypeError,OSError,csv.Error) as e:
        report=dict(schema=103,decision="INVALID",error=str(e),product_stability_verified=False)
    (a.capture/"analysis.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(report["decision"])
    return int(report["decision"]=="INVALID")

if __name__=="__main__":raise SystemExit(main())
