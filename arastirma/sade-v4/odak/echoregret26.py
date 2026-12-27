"""Replay the frozen Echo and Witness development traces at the same places and ages."""
import argparse
import json
from pathlib import Path
import numpy as np

import phaseveilscore as s
import blockrisk25 as b

D, R, P, require = s.D, s.R, s.P, s.require
OUT = D/"evidence/echoregret26.json"
PINS = {
    "local26_camera": "f7c17067b30425821e91a9bab138868ddb158c5f361866de5406eb9566f0ffb8",
    "local26_old": "852bc60d349b9fb154dddc7bcbbbf7a013806f7230fe265aab365c8d31efb9d7",
    "local26stats": "0efe953f50765cbf7f00636ae68d0e6555711144185788496c962b48d77d479c",
    "phaseveil25_score": "b4a2f8bbc2b08e92f81fc7adf534f1de0c48e7097ee2ac823e27c545952004a3",
}
METHODS = ("V3", "variance", "bridge", "cadence", "witness", "echo")
EARLIER = ("check-raw/samples/surface_orchard", "weight24", "transfer25", "relay25", "reach25")
POINT = ("x", "y", "frame", "age", "delta")


def archive():
    docs = {}
    for label, pin in PINS.items():
        path = D/("evidence/"+label+".json")
        R.verify(path, pin)
        docs[label] = R.read(path)
    for name in ("local26_camera", "local26_old", "local26stats"):
        for key, h in docs[name]["sources"].items():
            R.verify(D/key, h)
    require(docs["local26_old"]["prior"] == b.RECORDS, "previous archives")
    return docs


def traces(root, docs):
    old, current = docs["local26_old"], docs["local26stats"]
    cam, prior = docs["local26_camera"], docs["phaseveil25_score"]
    require(cam["strength"] == prior["strength"] == current["strength"] == 3., "strength")
    require(cam["purpose"] == "development" and cam["cached_files"] == prior["files"], "camera pins")
    original, new, local = root/"veil25", root/"cam26a/run", root/"local26"
    R.verify(new/"score.json", PINS["local26_camera"])
    R.verify(new/"record.json", cam["record_sha256"])
    pin = current["capture"]["generated"]["echo/v.comp"]
    R.verify(local/"echo/v.comp", pin)
    R.verify(new/"methods/echo/v.comp", pin)
    previous = b.documents()
    scene = R.read(P.RECORD)
    for net in b.wr.NETS:
        path = net+".bin"
        raw = b.wr.checked((local/path).read_bytes(), current["capture"]["files"][net]["trace"])
        ref = b.checked([root/name for name in EARLIER], previous, net)
        for (tag, xyz, controls), (case, batch) in zip(ref, b.wr.blocks(raw, 4), strict=True):
            require(tag == net+"/"+case, "old order")
            r = current["records"][tag]
            require(s.digest(batch[0]) == r["sha"]["plum"] and s.digest(batch[1]) == r["sha"]["echo"],
                    "old capture identity")
            pair = {**controls, "echo": batch[1]}
            yield tag, xyz, pair, old["records"][tag], previous["reach25stats"]["records"][tag]
        R.verify(original/path, prior["files"][net]["trace"])
        R.verify(new/path, cam["files"][net]["trace"])
        for (case, cached), (other, fresh) in zip(P.blocks(original/path, prior["names"]),
                                                   P.blocks(new/path, cam["live"]), strict=True):
            require(case == other and np.array_equal(cached[0], fresh[0]), "V3 camera control")
            tag = net+"/"+case
            xyz, _ = s.alignment(case, scene["cases"][case])
            pair = dict(zip(cam["names"], (*cached, *fresh[1:]), strict=True))
            yield tag, xyz, pair, cam["records"][tag], prior["records"][tag]


def first_turn(values):
    """First appearance of both signs, per path, ignoring zeros. -1 means never."""
    seen = np.logical_and(np.maximum.accumulate(values, axis=0) > 0,
                          np.minimum.accumulate(values, axis=0) < 0)
    return np.where(seen[-1], np.argmax(seen, axis=0), -1)


def timing(mask, starts):
    """Five transitions by opening slot, not by the slot at the end of the transition."""
    require(mask.ndim == 2 and mask.shape[1] == len(starts), "step axis")
    return [mask[:, starts % 2 == slot].sum(1).tolist() for slot in (0, 1)]


def same_pair(a, ref):
    match = (a == ref).all(-1)
    return match[1:] & match[:-1]


def jumps(delta, base):
    stable = (s.opponent(base) == 0).all(-1)
    colour = np.abs(s.opponent(delta)).max(-1)
    over = stable & (colour > 1)
    other = (delta[..., (0, 2)]*delta[..., 1:2] < 0).any(-1)
    small = np.abs(delta).max(-1) <= 1
    require(not (over & small & ~other).any(), "small step without opposing channels")
    return dict(over=over, changed=stable & (colour != 0), opposite=over & other,
                rgb_one=over & small, rgb_stationary=over & (base == 0).all(-1))


def sites(xyz, saved, previous, fields, turns, hits):
    """Use the old extremum as given, including tie location and the original age."""
    out = {}
    for key, name in s.WORST.items():
        out[key] = {}
        for size in ("pixel", "patch"):
            pt = previous["contrasts"]["V3/witness"][name][size]
            cur = saved["contrasts"]["V3/witness"][name][size]
            require(all(pt[k] == cur[k] for k in POINT), "old extremum location changed")
            x, y, t = xyz.T
            i = pt["age"]-1
            r = 2 if size == "patch" else 0
            ids = np.flatnonzero((abs(x-pt["x"]) <= r) & (abs(y-pt["y"]) <= r) & (t+i == pt["frame"]))
            require(len(ids) == (2*r+1)**2, "incomplete patch")
            age = i-int(key == "movement")
            require(age >= 0, "age")
            score = {k: int(v[key][age, ids].sum()) for k, v in fields.items()}
            require(all(score[k] == cur["scores"][k] for k in METHODS)
                    and all(score[k] == pt["scores"][k] for k in ("V3", "witness"))
                    and score["witness"]-score["V3"] == pt["delta"], "wrong fixed point values")
            peak = saved["contrasts"]["V3/echo"][name][size]
            peak_ids = np.flatnonzero((abs(x-peak["x"]) <= r) & (abs(y-peak["y"]) <= r)
                                      & (t+peak["age"]-1 == peak["frame"]))
            require(len(peak_ids) == len(ids), "incomplete Echo patch")
            u = peak["age"]-1-int(key == "movement")
            aud = {k: int(v[key][u, peak_ids].sum()) for k, v in fields.items()}
            require(all(aud[k] == peak["scores"][k] for k in METHODS)
                    and aud["echo"]-aud["V3"] == peak["delta"], "new extremum location")
            result = dict(**{k: pt[k] for k in POINT}, scores=score,
                          vs_v3=score["echo"]-score["V3"], vs_witness=score["echo"]-score["witness"],
                          echo_peak=dict(**{k: peak[k] for k in POINT}, scores=aud))
            if key == "movement":
                result["jumps_here"] = {k: int(v[age, ids].sum()) for k, v in hits.items()}
                result["turns_six_ages"] = {k: int(v[ids].sum()) for k, v in turns.items()}
                result["steps"] = {k: v[key][:, ids].sum(1).tolist() for k, v in fields.items()}
            out[key][size] = result
    return out


def peak_events(xyz, steps, saved):
    """Probe Witness's former and Echo's current largest jumps on stable V3 steps."""
    out = {}
    for metric in ("step", "colour"):
        measurements = steps if metric == "step" else {k: s.opponent(v) for k, v in steps.items()}
        out[metric] = {}
        for name in ("witness", "echo"):
            pt = saved["jumps"][name]["scene"][metric]["worst"]
            if not pt:
                out[metric][name] = None
                continue
            where = (xyz[:, 0] == pt["x"]) & (xyz[:, 1] == pt["y"])
            j, = np.flatnonzero(where)
            u = pt["age"]-2
            require(0 <= u < 5 and xyz[j, 2]+u+1 == pt["frame"], "jump age")
            values = {k: int(abs(v[u, j]).max()) for k, v in measurements.items()}
            require(values["V3"] == 0 and values[name] == pt["peak"], "jump at original location")
            out[metric][name] = dict(**pt, values=values, rgb={k: v[u, j].tolist() for k, v in steps.items()})
    return out


def diagnose(tag, xyz, pair, saved, previous):
    require(len(xyz) == saved["n"] and all(s.digest(pair[k]) == saved["sha"][k] for k in METHODS),
            "paired raw identity")
    require(all(np.array_equal(pair["variance"][1], pair[k][1]) for k in METHODS[2:]), "control equality")
    t = xyz[:, 2]
    event = {k: pair[k][0].astype(np.int32) for k in METHODS}
    steps = {k: np.diff(v, axis=0) for k, v in event.items()}
    stable = (s.opponent(steps["V3"]) == 0).all(-1)
    res, turn, hit, fields = {}, {}, {}, {}
    for k in METHODS:
        f = s.fields(pair[k])
        require(s.totals(f) == saved["scores"][k]["all"], "age totals")
        fields[k] = {metric: f[metric] for metric in s.WORST}
        err = event[k]-pair[k][1]
        step_turn = first_turn(np.diff(err, axis=0))
        turn[k] = step_turn >= 0
        flip = first_turn(err) >= 0
        rev = saved["scores"][k]["reversal"]
        require(turn[k].sum() == rev["turns"] and flip.sum() == rev["flips"], "turn check")
        jumps_by_type = jumps(steps[k], steps["V3"])
        hit[k] = jumps_by_type["over"]
        controls = saved["jumps"][k]
        require(hit[k].sum(1).tolist() == controls["scene"]["colour"]["new"] and
                stable.sum(1).tolist() == controls["scene"]["colour"]["stable"], "jump check")
        require(not any(controls["control"]["colour"]["new"]), "new control jump")
        rgb_hit = (steps["V3"] == 0).all(-1) & (abs(steps[k]).max(-1) > 1)
        require(rgb_hit.sum(1).tolist() == controls["scene"]["step"]["new"], "RGB check")
        res[k] = dict(turns=int(turn[k].sum()), flips=int(flip.sum()), rgb_jump=int(rgb_hit.sum()),
                      at=timing(np.stack([(step_turn == j).sum(-1) for j in range(5)]), t),
                      **{key: int(v.sum()) for key, v in jumps_by_type.items()}, age=timing(hit[k], t))
    echo = event["echo"]
    match = {k: same_pair(echo, event[k]) for k in METHODS[:-1]}
    candidate = hit["echo"]
    diffs = {}
    for k in METHODS[:-1]:
        old = hit[k]
        diffs[k] = dict(added=timing(candidate & ~old, t), removed=timing(old & ~candidate, t),
                        endpoints=int((candidate & match[k]).sum()),
                        both=int((candidate & old).sum()),
                        new_turns=int((turn["echo"] & ~turn[k]).sum()),
                        removed_turns=int((turn[k] & ~turn["echo"]).sum()))
    row = dict(n=len(t), stable=timing(stable, t), rgb_stable=int((steps["V3"] == 0).all(-1).sum()), methods=res, versus=diffs,
               sites=sites(xyz, saved, previous, fields, turn, hit), peaks=peak_events(xyz, steps, saved))
    if "/inlay/" in tag:
        require(s.digest(pair["plum"]) == saved["sha"]["plum"], "Plum identity")
        plum = pair["plum"][0].astype(np.int32)
        plum_hit = jumps(np.diff(plum, axis=0), steps["V3"])["over"]
        require(plum_hit.sum(1).tolist() == saved["jumps"]["plum"]["scene"]["colour"]["new"],
                "Plum jumps")
        row["inlay"] = inlay(xyz, event, hit, match, plum_hit, plum)
    return row


def inlay(xyz, event, hit, match, plum_hit, plum):
    x, y, t = xyz.T
    # Phaseveil guarantees the central 5x5 is clear throughout the six sampled ages.
    tile, labels = P.background("inlay")
    flat = np.logical_and.reduce([(tile[y+dy, x+dx] == tile[y, x]).all(1)
                                  for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))])
    echo = event["echo"]
    require(all(np.array_equal(echo[:, ~flat], event[n][:, ~flat]) for n in METHODS[1:-1]),
            "transport effect outside flat cross")
    # A useful observable check, not a decoder of hidden branch or donor identities.
    b_ok = (echo == event["bridge"]).all(-1)
    c_ok = (echo == event["cadence"]).all(-1)
    require((b_ok | c_ok).all(), "echo endpoint outside Bridge and Cadence")
    m = hit["echo"]
    extra = m & ~hit["bridge"]
    groups = dict(closed=~flat & m, flat_same_variance=flat & m & match["variance"],
                  flat_bridge=flat & m & ~match["variance"] & match["bridge"],
                  flat_changed=flat & m & ~match["variance"] & ~match["bridge"])
    require(np.array_equal(sum(groups.values()), m.astype(int)), "jump partition")
    require(not (extra & ~flat).any(), "added outside aperture")
    focus = dict(plum=plum_hit, plum_same=m & same_pair(echo, plum), echo_vs_plum=m & ~plum_hit,
                 variance_vs_plum=hit["variance"] & ~plum_hit, closed_over_plum=m & ~flat & ~plum_hit,
                 added_bridge=extra, added_cadence=extra & match["cadence"],
                 added_mixed=extra & ~match["cadence"], bridge_vs_variance=hit["bridge"] & ~hit["variance"],
                 same_bridge_above_variance=m & ~hit["variance"] & match["bridge"],
                 stayed_var=m & match["variance"] & match["bridge"], mixed=m & ~match["bridge"] & ~match["cadence"])
    return dict(flat_centers=int(flat.sum()), classes={k: int(m[:, a[y, x]].sum()) for k, a in labels.items()},
                groups={k: timing(v, t) for k, v in groups.items()},
                overlap={k: timing(v, t) for k, v in focus.items()})


def collect(root):
    docs = archive()
    pins = {k: R.digest(D/k) for k in ("echoregret26.py", "test_echoregret26.py", "wallreader.py",
                                       "gladesurface.py", "centerstats.py")}
    result = {tag: diagnose(tag, *v) for tag, *v in traces(root, docs)}
    require(len(result) == 20, "development case count")
    for k, h in pins.items():
        R.verify(D/k, h)
    return dict(sources=pins, evidence=PINS, strength=3., cases=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = json.dumps(collect(args.root), allow_nan=False, separators=(",", ":"))+"\n"
    if args.write:
        with OUT.open("x") as f:
            f.write(data)
    else:
        require(OUT.read_text() == data, "replay mismatch")
    print(R.digest(OUT))


if __name__ == "__main__":
    main()
