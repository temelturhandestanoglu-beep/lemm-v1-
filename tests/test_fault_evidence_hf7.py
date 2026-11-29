#!/usr/bin/env python3
"""Exercise the production prepare call boundary and both reports on real recorder bytes.

Portable cases always run. For the separate historical replay supply all three
optional inputs: the directory of both HF6 captures, original reports and bridge log.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HASHES = {4716: "840e6a12f3b2c8306f1d9b8300bf3e29d30f7ad63c18f4a595e30a22464a1594",
          5060: "4e9f5fc420ada9bf30c29f820671a36a35763b3236205ed4d7ad605fa519faba"}


def decode(capture, dest, bridge=None):
    cmd = [sys.executable, "-B", ROOT/"tools/read-fault-evidence.py", capture, "--out", dest]
    if bridge:
        cmd.extend(["--bridge-log", bridge])
    subprocess.run(cmd, check=True)
    return json.loads((dest/"Rapor.json").read_text()), (dest/"SONUC.txt").read_text()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    for name in ("captures", "previous", "bridge-log"):
        parser.add_argument("--"+name, type=Path)
    a = parser.parse_args()
    if any((a.captures, a.previous, a.bridge_log)) and not all((a.captures, a.previous, a.bridge_log)):
        parser.error("historical replay requires --captures --previous --bridge-log")
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    src = (ROOT/"OptiScaler/dlssnr/backend/LmxxfBackend.cpp").read_text()
    prepare = src.index("Live::Preparation LmxxfBackend::Prepare(")
    boundary = src[src.index("    const bool ready=", prepare):src.index("\n}", prepare)]
    fixture = (ROOT/"tests/fault_evidence_hf7.cpp.in").read_text()
    cpp = out/"fixture.cpp"
    cpp.write_text(fixture.replace("// @MODEL_PREPARATION_BOUNDARY@", boundary))
    exe = out/"fixture"
    subprocess.run(["c++", "-std=c++20", "-O1", "-pthread", "-Wall", "-Wextra", "-Werror",
                    "-I"+str(ROOT/"OptiScaler"), cpp, "-o", exe], check=True)
    results = {}
    def check(name, condition):
        results[name] = bool(condition)
        print(name, "PASS" if condition else "FAIL")

    for mode in ("pending", "failures", "history", "unwind"):
        dest = out/mode
        dest.mkdir(exist_ok=True)
        subprocess.run([exe, mode, dest], check=True)
        report, offline = decode(dest/"snapshot.lmvd", dest)
        native = (dest/"native.txt").read_text()
        probes = json.loads((dest/"probes.json").read_text())
        returns = sorted((r for r in report["retained_returns"] if r["site"]=="MochiPrepareModel"),
                         key=lambda r:r["correlation"].get("frame", 0))
        if mode=="pending":
            check("all-28-pending", len(returns)==28 and all((r["outcome"],r["raw"])==("Deferred",4) for r in returns))
            check("first-real-error", [r["site"] for r in report["first_errors"]]==["DanielWorker"]
                  and report["coverage"]["dropped"]==0)
            check("pending-call-behaviour", all(not r["ready"] and r["reads"]==1 and r["refreshes"]==r["frame"] for r in probes))
        elif mode=="unwind":
            ended = [r for r in report["retained_returns"] if r["outcome"]=="Unwound"]
            copies = [r for r in report["history"] if r["outcome"]=="Unwound"]
            check("unwind-wire", sorted(r["invocation"] for r in ended)==[29,30] and
                  [(r["parent"],r["invocation"]) for r in copies]==[(30,31)] and not report["first_errors"])
            for label, text in (("offline",offline),("native",native)):
                for origin in (29,30):
                    lines=[ln for ln in text.splitlines() if "DanielPrepareStage" in ln and f"çağrı {origin} |" in ln]
                    check(f"{label}-unwind-{origin}", len(lines)==1 and "Unwound" in lines[0] and
                          "Failed" not in lines[0] and ("olay 31" in lines[0])==(origin==30))
        elif mode=="failures":
            expect = ["Deferred","Failed","Deferred"]+["Failed"]*9+["Returned","Failed"]
            check("strict-reasons", [r["outcome"] for r in returns]==expect)
            check("raw-preserved", [r["raw"] for r in returns]==[4]*12+[0,5])
            check("admission-preserved", [r["ready"] for r in probes]==[False]*12+[True,False])
            check("query-only-actual-four", [r["reads"] for r in probes]==[1]*11+[0,0,0])
        else:
            for label, text in (("offline",offline),("native",native)):
                def has(name, value):
                    check(label+"-"+name, value in text)
                has("access-denied","Win32 5 (ERROR_ACCESS_DENIED)")
                has("sharing-violation","Win32 32 (ERROR_SHARING_VIOLATION)")
                has("global-file","hedef global");has("game-file","hedef oyun");has("fingerprint","parmak izi ")
                has("held-object","mutex 4660");has("held-role","işlem etiketi 2")
                for phase in ("emeklilik","taşıyıcı","bağlam","çıktı","staging","dönüşüm","Fast"):
                    has("stage-"+phase,"aşama "+phase)
                has("slot-zero","slot 0");has("exception","diğer C++ istisnası");has("identity","geçersiz moduleId/contextId")
                workers=[line for line in text.splitlines() if "DanielWorker" in line]
                check(label+"-dedup",len(workers)==2 and all("Failed" in ln and "HRESULT" not in ln for ln in workers))
                check(label+"-first-copy",sum("MochiPrepareModel" in ln for ln in text.splitlines())==16)
            check("history-control",len(report["first_errors"])==16 and report["coverage"]["dropped"]>0)
    if a.captures:
        for pid, digest in HASHES.items():
            (capture,) = a.captures.glob(f"Lemmylevni-{pid}-*.lmvd")
            check(f"{pid}-sha256",hashlib.sha256(capture.read_bytes()).hexdigest()==digest)
            report, text = decode(capture,out/str(pid),a.bridge_log)
            previous=json.loads((a.previous/str(pid)/"Rapor.json").read_text())
            check(f"{pid}-all-old-json",report==previous)
            check(f"{pid}-bridge",report["bridge"]["verified"] is False)
            if pid==4716:
                check("4716-auxiliary","Win32 5 (ERROR_ACCESS_DENIED)" in text)
            else:
                rows=[ln for ln in text.splitlines() if "DanielWorker" in ln and "çağrı 64937" in ln]
                check("5060-worker-origin",len(rows)==1 and "64939" in rows[0] and "Failed" in rows[0] and "HRESULT" not in rows[0])
    (out/"results.json").write_text(json.dumps({"boundary_sha256":hashlib.sha256(boundary.encode()).hexdigest(),
        "historical_replay":bool(a.captures),"results":results},ensure_ascii=False,indent=2)+"\n")
    return int(not all(results.values()))


if __name__=="__main__":
    raise SystemExit(main())
