"""Compare pinned Neverball SOL v9 geometry and local RGB capture identities."""
import csv
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

import game_target


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def geometry(blob):
    # Layout follows the pinned revision's share/solid_base.c and base_config.h.
    if len(blob)<92 or blob[:8]!=b"\xafSOL\x09\0\0\0":
        raise ValueError("Expected SOL v9")
    text, pairs, materials, count = struct.unpack_from("<4I",blob,8)
    at = 92 + text + 8*pairs
    for _ in range(materials):
        if at+136>len(blob):
            raise ValueError("Incomplete SOL material")
        flags, = struct.unpack_from("<I",blob,at+68)
        at += 136 + 8*bool(flags & (1<<9))
    if not count or at+12*count>len(blob):
        raise ValueError("Incomplete SOL geometry")
    xyz = np.frombuffer(blob,"<f4",count*3,at).reshape(-1,3).astype("d")
    if not np.isfinite(xyz).all() or np.max(abs(xyz))>1e6:
        raise ValueError("Malformed SOL geometry")
    grid = np.rint((xyz-xyz.min(0))*10000).astype("<i8")
    unique = np.unique(grid,axis=0)
    return dict(vertex_count=len(unique), geometry_sha256=sha(unique.tobytes()))


def audit(data, groups):
    """groups maps a split to (directory, ordered level identifiers)."""
    seen = {k:set() for k in ("sol","geometry","X","T")}
    def record(key,digest):
        if digest in seen[key]:
            raise ValueError(f"Repeat of {key}")
        seen[key].add(digest)
        return digest

    results = {}
    for name,(root,levels) in groups.items():
        cases = []
        for i,level in enumerate(levels):
            folder = root/f"L{i}"
            blob = (data/(level+".sol")).read_bytes()
            desc = geometry(blob)
            record("geometry",desc["geometry_sha256"])
            desc.update(level=level,sol_sha256=record("sol",sha(blob)))
            if (folder/"measure.json").exists():
                info = json.loads((folder/"measure.json").read_text())
                if (not info["valid"] or info["level"]!=level or
                        info["sha256"]!=desc["sol_sha256"] or info["exit_code"]):
                    raise ValueError(f"Level mismatch in {name} L{i}")
            with (folder/"frames.csv").open() as f:
                play = [r for r in csv.DictReader(f) if int(r["play"])==1]
            rows = game_target.assess(folder)
            if len(rows)!=3 or len({r["tick"] for r in rows})!=3:
                raise ValueError("Invalid timeline")
            samples = []
            for index,row in zip((24,60,160),rows):
                state = play[index-1]
                if (int(state["frame"])!=row["frame"] or int(state["inputs"])<=0 or
                        not row["valid"] or "presented" not in row["rgb8_max"] or
                        row["size"]!=[320,180]):
                    raise ValueError(f"Invalid registration in {name} L{i}")
                sample = dict(frame=row["frame"], tick=row["tick"], rgb8_max=row["rgb8_max"])
                for k,scale in (("X",1),("T",2)):
                    raw = (folder/f"{row['frame']}{k}.rgba").read_bytes()
                    if sha(raw)!=row["hashes"][k]:
                        raise ValueError("Capture changed")
                    rgb = np.frombuffer(raw,"u1").reshape(180*scale,320*scale,4)[::-1,:,:3]
                    sample[k] = record(k,sha(rgb.tobytes()))
                samples.append(sample)
            desc.update(samples=samples)
            cases.append(desc)
        results[name] = cases
    return dict(unique={k:len(v) for k,v in seen.items()},groups=results)


if __name__=="__main__":
    import argparse
    import game_deps as g
    parser = argparse.ArgumentParser()
    parser.add_argument("train",type=Path)
    parser.add_argument("dev",type=Path)
    args = parser.parse_args()
    result = audit(g.ROOT/"stock/data",{"train":(g.private(args.train),game_target.TRAIN),
                                       "dev":(g.private(args.dev),game_target.LEVELS)})
    manifest = json.loads((args.train/"captures.json").read_text())
    result.update(game_revision=g.REV,train_binary=manifest["binary"],train_model=manifest["model"],
                  pre_registration=sha(Path("docs/aa-on-kayit.md").read_bytes()))
    print(json.dumps(result,allow_nan=False,indent=2))
