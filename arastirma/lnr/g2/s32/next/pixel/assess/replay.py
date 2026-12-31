"""Reproduce a set of model.lnr jobs, or inspect already generated records."""
import argparse
from pathlib import Path

from .quick import batch, base, GROUPS, m


def row(path):
    d = base.load(Path(path))
    for mode in m.MODES:
        a = d["sets"]["ray2_"+mode]
        b = d["sets"]["light32_"+mode]
        powers = [a["paired"]["Y"][k]["K"] for k in ("all","moving","static","mat4","mat5")]
        errors = [b["summary"]["Y"]["values"][k]["mean"]
                  for k in ("all","ghost2","reverse2","ghost3_6","ghost7p")]
        lost = sum(not v["passes90"] for k,v in a["paired"]["Y"].items() if k in GROUPS and v["reliable"])
        trails = sum(len(v["flags"]["trails"]) for v in (a,b))
        yield [path.name.split(".")[0],mode,*powers,*errors,lost,trails]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, help="contains one subfolder per named run")
    parser.add_argument("out", type=Path)
    parser.add_argument("jobs", nargs="+")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    if len(set(args.jobs))!=len(args.jobs) or any(k!=Path(k).name or k in (".","..") for k in args.jobs):
        parser.error("expected unique run names")
    files = {args.root/k/"model.lnr":args.out/(k+".json.gz") for k in args.jobs}
    if not args.report:
        if any(p.exists() for p in files.values()):
            raise FileExistsError("output exists")
        for path,item in batch(list(files)).items():
            base.save(files[path],item)
    print("job signal K K_mov K_static K_metal K_stone LightMAE G2 R2 G3_6 G7p K90_fail G32_fail")
    for path in files.values():
        for fields in row(path):
            print(*(f"{n:.8g}" if isinstance(n,float) else n for n in fields))


if __name__=="__main__":
    main()
