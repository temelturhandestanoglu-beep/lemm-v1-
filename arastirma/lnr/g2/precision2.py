"""H1. Matched sRGB8 transfer on previously examined captures. Diagnostic only."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path

if __name__ == "__main__":
    for var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[var] = "1"

import numpy as np
from game.proof import codes, floats

NAMES = ("game_color","game_refit","game_pixel","A1","local25","F_float")
METRICS = ("mae","clip","texture")
COUNT = 8


def transfer(output):
    if not np.isfinite(output).all() or output.min()<0 or output.max()>1:
        raise ValueError("Expected finite clamped RGB")
    return floats(codes(output))


def verify_pair(x,y,model):
    if x.dtype!=np.uint8 or y.dtype!=np.uint8 or x.shape!=y.shape or x.shape[-1]!=3:
        raise ValueError("Expected matching RGB8")
    source = floats(x)
    if not np.array_equal(codes(source),x) or not np.array_equal(codes(floats(y)),y):
        raise ValueError("Code round-trip mismatch")
    prediction = codes(model(source[None]))[0]
    if prediction.shape!=y.shape:
        raise ValueError("Output shape mismatch")
    delta = abs(prediction.astype("i2")-y)
    if delta.max()>1:
        raise ValueError("Live output differs by more than one code")
    return dict(n=int(y.size),changed=int(np.count_nonzero(delta)),max=int(delta.max()))


def paired(by_level,a,b):
    """Reproduce the original level order, RNG and percentile definition."""
    if len(by_level)!=COUNT:
        raise ValueError("No partial observations")
    out = {}
    for key in METRICS:
        delta = {k:row[a][key]-row[b][key] for k,row in by_level.items()}
        d = np.array(list(delta.values()))
        if not np.isfinite(d).all():
            raise ValueError("Missing observation")
        draws = np.random.default_rng(2027).choice(d,(4000,COUNT)).mean(1)
        ci = np.percentile(draws,[2.5,97.5])
        out[key] = dict(n=COUNT,mean=float(d.mean()),ci=ci.tolist(),delta=delta,
                        worst=min(delta,key=delta.get),min=float(d.min()),
                        highest=max(delta,key=delta.get),max=float(d.max()))
    return out


def reduced(score):
    return {name:{metric:v[metric] for metric in METRICS} for name,v in score.items()}


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def audit_frames(folder,new,old,model):
    if len(new)!=3 or len(old)!=3:
        raise ValueError("Expected three paired observations")
    check = []
    for row,original in zip(new,old):
        for field in ("valid","size","pixels","frame","tick","hashes","rgb8_max","edge_n"):
            if row[field]!=original[field]:
                raise ValueError("Capture mismatch in "+field)
        if row["size"]!=[320,180] or not row["valid"] or row["rgb8_max"].get("presented")!=0:
            raise ValueError("Expected valid presented 320x180 RGB8")
        for name in ("X","live",*NAMES,"F_RGB8"):
            for metric in METRICS:
                if row["scores"][name][metric]!=original["scores"][name][metric]:
                    raise ValueError("Original score mismatch "+name+" "+metric)

        def load_image(tag):
            data = (folder/(str(row["frame"])+tag+".rgba")).read_bytes()
            if sha(data)!=original["hashes"][tag]:
                raise ValueError("Wrong source")
            return np.frombuffer(data,"u1").reshape(180,320,4)[::-1,:,:3]

        paired_codes = verify_pair(load_image("X"),load_image("Y"),model)
        if paired_codes["max"]!=original["expected_max"]:
            raise ValueError("Unexpected live discrepancy")
        check.append(paired_codes)
    return check


def run():
    import torch
    import holdout
    import game_target

    torch.set_num_threads(1)
    lock = holdout.verify()
    reference = (holdout.ROOT/"evidence/exam-game.json.gz").read_bytes()
    original = json.loads(gzip.decompress(reference))
    source = holdout.ROOT/".work/blind"
    if (not original["valid"] or original["evaluated"]!="live"
            or list(original["levels"])!=list(holdout.LEVELS) or len(holdout.LEVELS)!=COUNT):
        raise ValueError("Unexpected previous evaluation")
    folders = {"L"+str(i):source/("L"+str(i)) for i in range(COUNT)}
    controls = holdout.game_controls()
    # The target remains the original linear area average. No second encoding of live Y.
    controls_both = {k:controls[k] for k in NAMES}
    mapped = {k:("F_RGB8" if k=="F_float" else k+"_RGB8") for k in NAMES}
    for k,name in mapped.items():
        controls_both[name] = lambda x,fn=controls[k]: transfer(fn(x))
    data = game_target.aggregate(folders,controls_both)
    if not data["valid"]:
        raise ValueError("Incomplete level group")
    checks = {}
    for tag,level in zip(folders,holdout.LEVELS):
        checks[tag] = audit_frames(folders[tag],data["levels"][tag],
                                  original["levels"][level],controls["F_float"])
    per_level = {k:reduced(row) for k,row in data["per_level"].items()}
    summary = reduced(data["mean"])
    versus_live = {k:paired(per_level,k,"live") for k in ("X",*mapped.values())}
    if versus_live["X"]["mae"]["ci"]!=original["paired_vs_selected"]["X"]["mae"]["ci"]:
        raise ValueError("Different paired sampling")
    return dict(scope="post_selection_seen_gameplay_diagnostic",decision_changed=False,
                original=sha(reference),script=sha(Path(__file__).read_bytes()),
                lock=sha((holdout.ROOT/"evidence/exam-lock.json").read_bytes()),
                model=lock["files"][lock["game_model"]],original_frames_verified=COUNT*3,
                size=[320,180],pixels=COUNT*3*320*180,channels=COUNT*3*320*180*3,
                bootstrap=dict(seed=2027,draws=4000,percentiles=[2.5,97.5],unit="level"),
                expected_minus_live_codes=checks,mean=summary,per_level=per_level,
                rgb8_minus_live=versus_live,
                rgb8_minus_F_RGB8={k:paired(per_level,k,"F_RGB8") for k in ("X",*mapped.values())},
                float_minus_F_float={k:paired(per_level,k,"F_float") for k in ("X",*NAMES)},
                rgb8_minus_float={k:paired(per_level,v,k) for k,v in mapped.items()})


if __name__ == "__main__":
    import holdout
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path,help="new file under G2 .work")
    out = parser.parse_args().output.resolve()
    if not out.is_relative_to(holdout.ROOT/".work") or out.exists():
        parser.error("Choose an unused file under .work")
    stats = run()
    payload = json.dumps(stats,allow_nan=False,separators=(",",":")).encode()
    with out.open("xb") as f:
        f.write(gzip.compress(payload,mtime=0))
