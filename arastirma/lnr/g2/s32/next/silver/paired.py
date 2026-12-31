"""Offline LNR-R1 intake and paired evaluation. No external runtime is invoked."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
sys.path[:0]=[str(ROOT/"s32"/"next"),str(ROOT/"s32"),str(ROOT)]
if __package__:
    from . import look, r1pair as r
else:
    import look
    import r1pair as r
import numpy as np


def doctor():
    look.check_pins()
    return dict(platform=platform.system(),machine=platform.machine(),
                previous_entry=dict(split=True,lock=False),previous_standalone=dict(split=True,lock=True),
                native_capture=False,local_handoff=True,protocol="LNR-R1",
                requirement="Authorized independent recorder and two clean runtime sessions",
                required_inputs=list(r.BASE),returned_streams=["r","repeat"],
                fixed=r.FIXED,appearance=look.NONE,closer=look.NONE)


def identity(model):
    import torch
    import radiance
    look.check_pins()
    model=Path(model)
    r.need(model.is_file() and not model.is_symlink(),"missing model")
    before=r.sha(model)
    module=radiance.load(model)
    r.need(r.sha(model)==before,"model changed")
    files={name:r.sha(HERE/name) for name in ("paired.py","look.py","r1pair.py")}
    for name in ("s32/next/radiance.py","s32/next/projection.py","s32/next/contextnet.py","s32/next/frame.py","s32/next/photometry.py","spatial.py","s32/next/ON-KAYIT.md"):
        file=ROOT/name
        if file.is_file():
            files[name]=r.sha(file)
    return dict(model=before,architecture=module.version,dependencies={**look.PINS,**files},
                torch=str(torch.__version__),numpy=str(np.__version__),
                seed=2027,samples=4000,minimum_families=8,minimum_pixels=64)


def entries(paths,source=False):
    key="source.json" if source else "capture.json"
    return [r.sha(r.private(Path(p)/key)) for p in paths]


def fingerprints(meta):
    pair=meta["pair"]
    return [r.digest([tag,val.strip().casefold()]) for tag,val in
            (("X",pair["x_sha256"]),("family",meta["scene_family"]),
             ("scene",pair["scene"]),("recipe",meta["recipe_sha256"]))]


def freeze(paths,model,lock,source=False,exclude=()):
    """Freeze metadata without opening an exam output stream."""
    r.need(paths and lock,"need inputs and a lock destination")
    reserved=set()
    for path in exclude:
        folder=r.private(path)
        file="source.json" if (folder/"source.json").exists() else "capture.json"
        record=r.read(folder/file)
        r.need(record["split"] in ("dev","train"),"invalid exclusion source")
        reserved.update(fingerprints(record))
    pins=identity(model)
    manifests=entries(paths,source)
    for path in paths:
        meta=r.read(r.private(path)/("source.json" if source else "capture.json"))
        r.nonfake(meta)
        r.plan(meta,"exam")
        ids=fingerprints(meta)
        r.need(not reserved.intersection(ids),"repeated input, source or family")
        reserved.update(ids)
    r.need(manifests==entries(paths,source),"changed pre-registration")
    document=dict(format="LNR-Silver-2",split="exam",source=source,pins=pins,
                  manifests=manifests,exclusions=len(exclude),unique=sorted(reserved))
    r.write_once(Path(lock),document)
    return dict(frozen=r.digest(document),source=source,model=pins["model"],families=len(paths))


def check_lock(paths,model,split,lock,source=False):
    r.need(split in ("dev","exam"),"split")
    if split=="dev":
        r.need(lock is None,"exam lock not permitted for dev")
        return None
    r.need(lock and paths,"exam requires explicit lock and sources")
    plan=r.read(r.private(lock))
    r.need(plan["format"]=="LNR-Silver-2" and plan["split"]==split
           and plan["source"] is source and plan["pins"]==identity(model)
           and plan["manifests"]==entries(paths,source),"mismatched exam lock")
    return r.digest(plan)


def empty():
    return dict(closer=look.NONE,appearance=look.NONE,measured=0,
                requirement="Two authorized, independent LNR-R1 sessions per family")


def score(paths,model,split,seal,pins):
    if not paths:
        return dict(empty(),split=split,model=pins["model"] if pins else None)
    r.need(pins is not None,"new model required")
    r.need(split=="dev" or (split=="exam" and seal),"missing lock")
    runners=look.inference(model)
    ids=set()
    results=[]
    for index,path in enumerate(paths):
        folder=r.private(path)
        before=r.sha(folder/"capture.json")
        meta,sessions=r.validate(folder,split)
        markers=fingerprints(meta)+[r.digest(["session",s]) for s in sessions]
        r.need(not ids.intersection(markers),"repeated session, source or family")
        ids.update(markers)
        data={key[:-4]:np.load(folder/key,mmap_mode="r",allow_pickle=False)
              for key in r.R1 if key.endswith(".npy")}
        signals={s:look.measure(data,meta,runners,s) for s in look.SIGNALS}
        r.need(r.sha(folder/"capture.json")==before and r.hashes(folder,r.R1)==meta["sha256"],
               "input changed during evaluation")
        results.append(dict(index=index,manifest=before,transfers=signals,
                            identical_reference_files=meta["sha256"]["r.npy"]==meta["sha256"]["repeat.npy"]))
    r.need(identity(model)==pins,"changed dependencies or weights")
    by_signal={}
    for signal in look.SIGNALS:
        rows=[v["transfers"][signal] for v in results]
        exact=all(row["max_input_rounding"]==0 for row in rows)
        eligible=split=="exam" and len(rows)>=8 and exact
        summary=look.summarize(rows,eligible)
        summary["same_X"]=exact
        if not exact:
            # The 8-bit side is a diagnostic if the actual Silver input was not that X.
            summary.update(closer=look.UNKNOWN,appearance=look.UNKNOWN)
        by_signal[signal]=summary
    return dict(split=split,model=pins["model"],pins=pins,lock=seal,
                closer=look.merge(v["closer"] for v in by_signal.values()),
                appearance=look.merge(v["appearance"] for v in by_signal.values()),
                measured=len(results),transfers=by_signal,rows=results)


def consume(lock,seal):
    if seal is not None:
        p=r.private(lock)
        r.write_once(p.with_name(p.name+".opened"),dict(lock=seal))


def evaluate(paths,model,split="dev",lock=None):
    paths=[r.private(p) for p in paths]
    seal=check_lock(paths,model,split,lock)
    pins=identity(model) if model is not None else None
    consume(lock,seal)
    result=score(paths,model,split,seal,pins)
    r.need(check_lock(paths,model,split,lock)==seal,"changed lock or capture")
    return result


def intake(paths,out,model,split,lock,wait):
    r.need(paths and out and 0<=wait<=86400,"source folders, output and finite wait required")
    seal=check_lock(paths,model,split,lock,True)
    pins=identity(model)
    folder=r.private(out)
    folder.mkdir(mode=0o700,exist_ok=True)
    session=dict(model=pins["model"],split=split,lock=seal,sources=entries(paths,True))
    if not (folder/"batch.json").exists():
        r.need(not any(folder.iterdir()),"use an empty intake directory")
        r.write_once(folder/"batch.json",session)
    r.need(r.read(folder/"batch.json")==session,"different intake")
    if seal:
        r.need(not r.private(lock).with_name(Path(lock).name+".opened").exists(),"exam already evaluated")
    completed=[]
    for index,path in enumerate(paths):
        stage=folder/f"case-{index:02d}"
        pending=r.collect(path,stage,split,wait)
        if pending:
            return dict(empty(),split=split,model=pins["model"],case=index,pending=pending)
        completed.append(stage)
    r.need(check_lock(paths,model,split,lock,True)==seal,"source lock changed")
    consume(lock,seal)
    result=score(completed,model,split,seal,pins)
    r.need(check_lock(paths,model,split,lock,True)==seal,"source changed")
    r.write_once(folder/"report.json",result)
    return result


def cli(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("doctor","prepare","lock","collect","compare"))
    p.add_argument("--input",type=Path,action="append",default=[])
    p.add_argument("--exclude",type=Path,action="append",default=[])
    p.add_argument("--out",type=Path)
    p.add_argument("--model",type=Path)
    p.add_argument("--split",choices=("dev","exam"),default="dev")
    p.add_argument("--lock",type=Path)
    p.add_argument("--source",action="store_true")
    p.add_argument("--wait",type=float,default=0.)
    a=p.parse_args(argv)
    if a.action=="doctor":
        return doctor()
    if a.action=="prepare":
        r.need(a.split=="dev" and len(a.input)==1 and a.out,"use collect with a pre-lock for exam")
        meta=r.prepare(a.input[0],a.out,a.split)
        return dict(source=r.digest(meta),split=a.split,frames=meta["pair"]["frames"])
    if a.action=="lock":
        r.need(a.split=="exam","locks require --split exam")
        return freeze(a.input,a.model,a.lock,a.source,a.exclude)
    if a.action=="collect":
        return intake(a.input,a.out,a.model,a.split,a.lock,a.wait)
    result=evaluate(a.input,a.model,a.split,a.lock)
    if a.out:
        r.write_once(a.out,result)
    return result


if __name__=="__main__":
    try:
        print(json.dumps(cli(),ensure_ascii=False,allow_nan=False,indent=2))
    except (ValueError,KeyError,OSError,TypeError,RuntimeError,AttributeError,IndexError) as e:
        # Rejections never produce a positive report, including with --split exam.
        sys.exit("Silver · "+str(e))
