"""Run the original frozen-domain evaluator on the two shared-meter exports."""
from pathlib import Path
import gzip,sys
import torch
from identity import sha,encode
from . import audit
from .fit import PARENTS,r


def evaluate(root):
    paths=[root/k/"model.lnr" for k in ("r35","r36")]
    weights=[torch.nn.utils.parameters_to_vector(r.load(path).measure.parameters()) for path in paths]
    if not torch.equal(*weights):raise ValueError("different meters")
    old=audit.PARENTS
    try:
        audit.PARENTS=dict(zip(("r35","r36"),PARENTS.values()))
        data=audit.audit(root)
    finally:
        audit.PARENTS=old
    for mode in data["results"].values():
        for rows in mode.values():
            if rows["r35"]!=rows["r36"]:raise ValueError("development difference")
    for group in data["games"].values():
        for row in group["examples"]:
            s=row["scores"]
            if s["r35"]["gate"]!=s["r36"]["gate"]:raise ValueError("game gate")
    data["retain_audit"]=sha(__file__)
    return data


if __name__=="__main__":
    result=evaluate(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("xb") as f:
        f.write(gzip.compress(encode(result),mtime=0))
