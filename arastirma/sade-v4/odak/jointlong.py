"""Dondurulmuş uzun kamera sınavını tekrarla veya kayıtlı denetimleri oku."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
import longrun as lr

HERE = lr.HERE
OUT = HERE / "evidence/long_jointfit.json"
PIN = "6cad77a065b36c963f71342c44257642e0a263ba"
# Bu sürümdeki 21 dosyanın, adlarıyla birlikte sıralanmış SHA-256 listesi.
PIN_SHA = "80f4a5c6478954076650a51d8df8ef63a21a4992724afd463c5e8028137bfbad"
CANDIDATES = ("plane", "facet", "rivet", "relief")
ARCHIVES = ("evidence/longrun.json", "evidence/longrun_residual.json", "evidence/longrun_recovery.json")
EXTRA = ("jointmodel.py","jointfit.py","echomodel.py","jointsolve.py",
         "evidence/jointmoments.json","evidence/jointweights.json")
CUTS = ("exact","degraded")


def canonical(z):
    return json.dumps(z, sort_keys=True, separators=(",",":"), allow_nan=False).encode()


def bind():
    def sha(f):
        return hashlib.sha256(f.read_bytes()).hexdigest()
    paths = (*lr.INPUTS,*EXTRA,*ARCHIVES)
    hashes = {k:sha(HERE/k) for k in paths}
    assert hashlib.sha256(canonical(hashes)).hexdigest()==PIN_SHA
    hashes["jointlong.py"] = sha(Path(__file__))
    return hashes


def controls(record):
    # Gözlem dizilerinin yalnız yöntem boyutunu kes. İçteki x,y çiftleri korunur.
    assert tuple(record["names"][:6])==lr.METHODS and len(record["names"])==10
    def select(row):
        out = {}
        for k,v in row.items():
            if isinstance(v,list):
                assert len(v)==10
                out[k] = v[:6]
            else:
                assert k in ("n","temporal_n","stable") and type(v) is int
                out[k] = v
        return out
    cases = {key:{tag:select(row) for tag,row in parts.items()} for key,parts in record["cases"].items()}
    groups = {tag:{col:select(row) for col,row in group.items()} for tag,group in record["groups"].items()}
    return canonical(dict(cases=cases,groups=groups))


def audit(record):
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    hashes = bind()
    assert tuple(record["names"])==(*lr.METHODS,*CANDIDATES)
    assert record["sha256"]==lr.digests([HERE/"jointmodel.py"])
    assert record["frames"]==43200 and record["seconds_per_case"]==24
    assert len(record["cases"])==32 and len(record["groups"])==20
    assert canonical(record["groups"])==canonical(lr.aggregate(record["cases"]))
    for key,case in record["cases"].items():
        hz=int(key.split("/")[1])
        assert set(case)==set(record["groups"])
        for mode in CUTS:
            all_rows=case[mode+"/all"]
            assert all_rows["n"]==12*hz-hz//5 and all_rows["temporal_n"]==all_rows["n"]-1
            for k in ("n","temporal_n","stable","new_over1"):
                assert all_rows[k]==lr.np.sum([case[mode+"/"+g][k] for g in lr.GROUPS],axis=0).tolist()
            assert all_rows["new_over1"][0]==0 and all(0<=v<=all_rows["stable"] for v in all_rows["new_over1"])
    snapshot = controls(record)
    for path in ARCHIVES:
        old = json.loads((HERE/path).read_text())
        assert set(record)==set(old)
        for k in set(old)-{"names","sha256","cases","groups"}:
            assert record[k]==old[k], (path,k)
        assert all(old["sha256"][k]==hashes[k] for k in lr.INPUTS)
        assert controls(old)==snapshot, f"Kontrol uyuşmazlığı {path}"
    return dict(commit=PIN, sha256=hashes, controls=lr.METHODS, archives=ARCHIVES,
                control_digest=hashlib.sha256(snapshot).hexdigest(),
                record_digest=hashlib.sha256(canonical(record)).hexdigest())


def save(path):
    data = json.loads(path.read_text())
    data["joint_check"] = audit(data)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


def verify():
    data = json.loads(OUT.read_text())
    saved = data.pop("joint_check")
    assert canonical(audit(data))==canonical(saved)
    print("32 koşul, 43.200 kare, 3 eski kayıt, 6 ortak yöntem, tüm kontroller eşit.")
    for tag in ("exact/all","degraded/all","exact/stop","degraded/stop"):
        g=data["groups"][tag]
        print(tag, [(n,round(g["temporal"]["mean"][i],5),g["temporal"]["worse"][i],
                     sum(case[tag]["new_over1"][i] for case in data["cases"].values()))
                    for i,n in enumerate(data["names"]) if n=="V3" or n in CANDIDATES])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rerun",action="store_true",help="Ölçümü baştan yap ve doğruladıktan sonra kaydet")
    parser.add_argument("--jobs",type=int,choices=(1,2),default=2)
    args=parser.parse_args()
    if not __debug__:
        parser.error("Python -O kullanmayın")
    if args.rerun:
        before=bind()
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"motion.json"
            subprocess.run([sys.executable,"-B",HERE/"longrun.py","--candidate",HERE/"jointmodel.py",
                            "--jobs",str(args.jobs),"--out",dest],cwd=HERE,check=True)
            assert bind()==before
            save(dest)
    verify()
