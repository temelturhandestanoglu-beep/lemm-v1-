"""Salt okunur Drift 31 raporu. Tam zaman ayrımı için --traces ile ham dizini verin."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import driftrun31 as r
import harborread29 as base

B, require = r.B, r.require
SHOW = ("V3", "shuttle", "pinion")
NAMES = (*r.CONTROL, "pinion")
TAGS = tuple(net+"/"+case for net in r.NETS for case in B.CASES)
GROUPS = ("during", "straddle", "at_stop", "after")
COUNTS = ("n", "transitions", "changed", "mae_units", "squared", "moving", "chroma")
PEAKS = ("peak", "opponent_peak")
EVENTS = ("scene_colour", "halo")
LOCAL = r.bind(base.local, h=r, SHOW=SHOW)
PAIRS = [(None, name) for name in SHOW]+[(ref, name) for j, name in enumerate(SHOW) for ref in SHOW[:j]]
locations = r.bind(base.locations, PAIRS=PAIRS, local=LOCAL)


def checked(docs, pins):
    prep, capture, spec, methods, doc = (docs[k] for k in ("prepared", "record", "input", "methods", "score"))
    require(doc["names"] == list(NAMES) and methods == prep["methods"] == doc["methods"]
            and r.json_pin(methods[:-1]) == r.history.BASE["manifest"], "Pinion and controls")
    require(capture == dict(**prep, prepared_sha256=pins["prepared"], files=doc["files"]), "capture identity")
    require(all(doc[k] == prep[k] for k in ("host", "sources", "manifest_sha256"))
            and prep["manifest_sha256"] == pins["methods"] and prep["generated"]["input.json"] == pins["input"]
            and prep["generated"]["manifest.json"] == pins["methods"]
            and prep["generated"]["surface.cpp"] == spec["sha256"]["host"], "source identity")
    for m in methods:
        for key, pin in {"v.comp": m["source_sha256"], **m["spv_sha256"]}.items():
            require(prep["generated"]["methods/"+m["name"]+"/"+key] == pin, "method identity")
    require(r.verify(doc, spec, pins["prepared"], pins["record"], pins["input"]), "Drift verification")
    return doc, spec


def load(record_sha, score_sha):
    files = ("record", "score", "methods", "input", "prepared")
    pins, docs = {}, {}
    for key in files:
        raw = (r.D/"evidence"/("drift31_"+key+".json")).read_bytes()
        pins[key] = sha256(raw).hexdigest()
        if key in ("record", "score"):
            require(pins[key] == (record_sha if key == "record" else score_sha), key+" SHA")
        docs[key] = json.loads(raw)
    return (*checked(docs, pins), pins)


def window_sum(values):
    values = list(values)
    fields = (*COUNTS, *EVENTS) if "halo" in values[0] else COUNTS
    return {**{k: sum(v[k] for v in values) for k in fields},
            **{k: max(v[k] for v in values) for k in PEAKS}}


def windows(data):
    """No duplicate first stopped sample. Each transition belongs to its second frame."""
    data = list(data)
    out = {k: window_sum(d[k] for d in data) for k in r.PERIODS}
    require(out["post"] == window_sum((out["stop"], out["after"])), "post = stop + after")
    out["all"] = window_sum((out["moving"], out["post"]))
    for z in out.values():
        n, steps = z["n"], z["transitions"]
        require(0 <= z["changed"] <= n and 0 <= steps <= n, "window counts")
        z["means"] = dict(mae=z["mae_units"]/(3*n) if n else None,
                          rms=(z["squared"]/(3*n))**.5 if n else None,
                          chroma=(z["chroma"]/(2*n))**.5 if n else None,
                          temporal=(z["moving"]/(3*steps))**.5 if steps else None)
    return out


def cohorts(rec, name, info):
    # Group sums are by age, not absolute frame. Keep all straddling trajectories separate.
    groups = rec["groups"]
    require({k: g["n"] for k, g in groups.items()} == info["groups"], "cohort identity")
    out = {}
    for label in GROUPS:
        g = groups[label]
        n, sums = g["n"], g["sums"][name]
        out[label] = dict(n=n, sums={metric: base.counts(sums[key], ages, n*limit, label)
                                    for metric, (key, _, ages, _, limit) in base.METRICS.items()})
    for group in out.values():
        group["means"] = base.means(group["sums"], group["n"]) if group["n"] else None
    require(sum(v["n"] for v in out.values()) == rec["n"], "cohort coverage")
    for key, total in rec["scores"][name]["all"].items():
        cells = (groups[label]["sums"][name][key] for label in GROUPS)
        require([sum(col) for col in zip(*cells, strict=True)] == total, "age partition "+key)
    return out


def cohort_summary(data):
    data = list(data)
    result = {}
    for key in GROUPS:
        n = sum(g[key]["n"] for g in data)
        sums = {k: sum(g[key]["sums"][k] for g in data) for k in base.METRICS}
        result[key] = dict(n=n, means=base.means(sums, n) if n else None)
    return result


def phase_events(pixels, xyz, masks):
    """Reuse the original thresholds. Halo is a 3×3 luminance check on RGB8."""
    i, patch = r.geometry(xyz)["box"][3]
    result = {}
    for name, pair in pixels.items():
        colour = abs(r.S.opponent(np.diff(pair[0].astype(np.int32), axis=0))).max(2)
        event, wall = pair.astype(np.int32) @ np.array([2126, 7152, 722], np.int32)
        nearby = wall[:, patch]
        excess = np.maximum(event[:, i]-nearby.max(2), nearby.min(2)-event[:, i]) > 10000
        if name == "V3":
            steady, safe = colour == 0, ~excess
        jumps, halo = (colour > 1) & steady, excess & safe
        result[name] = {key: dict(scene_colour=int((jumps & mask[1:]).sum()),
                                  halo=int((halo & mask[:, i]).sum())) for key, mask in masks.items()}
    return result


def absolute_trace(rec, pixels, xyz, groups, path):
    """Recompute the three-method subset and every signed movement energy from raw RGB8."""
    rebuilt = r.analyse(xyz, pixels, groups)
    require(r.history.replay.unchanged(rebuilt, rec), "raw score mismatch")
    masks = r.periods(xyz[:, 2]+np.arange(B.AGES)[:, None], B.LAST_MOVING[path])
    events = phase_events(pixels, xyz, masks)
    result = {}
    for name, pair in pixels.items():
        error = pair[0].astype(np.int32)-pair[1]
        stats = r.phase_stats(error, masks)
        for key in r.PERIODS:
            stats[key].update(events[name][key])
        z = windows([stats])["all"]
        totals = rec["scores"][name]["all"]
        require(z["n"] == rec["n"]*6 and z["transitions"] == rec["n"]*5 and
                all(z[k] == sum(totals[src]) for k, src in (("mae_units", "absolute"), ("moving", "movement"),
                    ("squared", "squared"), ("chroma", "chroma"))) and
                all(z[k] == rec["regressions"][name]["new"][k] for k in EVENTS), "raw phase totals")
        result[name] = stats
    return result


def read_blocks(raw, info, spec, names):
    """Bounds and SHA on the whole stream and every single method, including the other controls."""
    require(sha256(raw).hexdigest() == info["trace"], "trace SHA")
    require(len(raw) == len(names)*spec["bytes_per_method"], "trace length")
    offset = 0
    for key in B.CASES:
        n = spec["cases"][key]["n"]
        count = n*36*len(names)
        a = np.frombuffer(raw, np.uint8, count=count, offset=offset).reshape(len(names), 2, 6, n, 3)
        offset += count
        require({name: r.S.digest(v) for name, v in zip(names, a, strict=True)} == info["cases"][key],
                "trace block "+key)
        yield key, {name: a[names.index(name)] for name in SHOW}
    require(offset == len(raw), "trailing trace")


def trace_network(raw, net, doc, spec):
    data = {}
    coords = {}
    values = {}
    for case, pixels in read_blocks(raw, doc["files"][net], spec, doc["names"]):
        tag = net+"/"+case
        xyz, groups = r.alignment(case, spec["cases"][case])
        coords[case], data[case] = xyz, pixels
        values[tag] = absolute_trace(doc["records"][tag], pixels, xyz, groups, B.parts(case)[1])
    for row, (left, right) in r.paired_rows(doc["twins"][net]):
        require(np.array_equal(coords[left], coords[right]), "world addresses")
        last = B.LAST_MOVING[B.parts(left)[1]]
        masks = r.periods(coords[left][:, 2]+np.arange(6)[:, None], last)
        for name in SHOW:
            age, time = r.twins(data[left][name], data[right][name], masks)
            require(age == row["scores"][name] and time == row["windows"][name], "trace twin mismatch")
    return values


def worst(rows):
    def rank(hit):
        return Fraction(hit["delta"], hit.get("count", 1))
    template = next(iter(rows.values()))["worst"]
    return {label: {metric: {size: max((row["worst"][label][metric][size] for row in rows.values()), key=rank)
                             for size in base.SIZES} for metric in entries} for label, entries in template.items()}


def totals(rows, times):
    n = sum(row["n"] for row in rows.values())
    out = {}
    for name in SHOW:
        values = [row["values"][name] for row in rows.values()]
        sums = {key: sum(z["sums"][key] for z in values) for key in base.METRICS}
        events = {key: sum(z["new"][key] for z in values) for key in EVENTS}
        lost = [tag for tag, row in rows.items() if row["values"][name]["higher"]]
        stats = {}
        for key in base.METRICS:
            pairs = [(row["values"][name]["means"][key], row["values"]["V3"]["means"][key])
                     for row in rows.values()]
            stats[key] = dict(wins=sum(a < b for a, b in pairs), ties=sum(a == b for a, b in pairs),
                              losses=sum(a > b for a, b in pairs))
        item = out[name] = dict(means=base.means(sums, n), sums=sums, new=events,
                                losses=len(lost), loss_cases=lost, versus_V3=stats,
                                cohorts=cohort_summary(v["cohorts"] for v in values))
        if times is not None:
            periods = item["windows"] = windows(times[tag][name] for tag in rows)
            require(all(item["means"][k] == periods["all"]["means"][k] for k in base.METRICS),
                    "pooled absolute totals")
    return dict(n=n, conditions=len(rows), methods=out, worst=worst(rows))


def sensitivity(twins):
    result = {}
    for mode in B.TWINS:
        pairs = {}
        for net in r.NETS:
            for row, (left, right) in zip(twins[net][mode], B.TWINS[mode], strict=True):
                require((row["left"], row["right"]) == (left, right), "twin order")
                pairs[net+"/"+right] = row
        def pooled(subset):
            return {m: {s: windows(t["windows"][m][s] for t in subset) for s in r.SIGNALS} for m in SHOW}
        result[mode] = dict(methods=pooled(pairs.values()),
            pairs={tag: dict(left=row["left"], right=row["right"], first_stopped=row["first_stopped"],
                             unmatched_bare=row["unmatched_bare"], methods=pooled([row]))
                   for tag, row in pairs.items()})
    return result


def summary(doc, spec, traces=None, brief=False):
    require(tuple(doc["records"]) == TAGS, "12 cases")
    times = None
    if traces is not None:
        times = {}
        for net in r.NETS:
            times.update(trace_network((Path(traces)/(net+".bin")).read_bytes(), net, doc, spec))
    rows = {}
    for tag, rec in doc["records"].items():
        info = spec["cases"][tag.split("/", 1)[1]]
        require(rec["n"] == info["n"] == sum(info["starts"]) and rec["patches"] > 0, "case n")
        vals = {name: base.measure(rec, name) for name in SHOW}
        for name, value in vals.items():
            value["higher"] = [k for k in base.METRICS if value["means"][k] > vals["V3"]["means"][k]]
            require(value["higher"] == [k for k in rec["regressions"][name]["higher"] if k in base.METRICS],
                    "regressions")
            value["cohorts"] = cohorts(rec, name, info)
            if times is not None:
                value["windows"] = windows([times[tag][name]])
        rows[tag] = dict(n=rec["n"], patches=rec["patches"], values=vals,
                         worst=locations(tag, rec, info["starts"], vals))
    modes = {mode: totals({tag: row for tag, row in rows.items() if tag.split("/")[1] == mode}, times)
             for mode in B.SURFACES}
    result = dict(candidate="pinion", reference="V3", names=list(SHOW), strength=doc["strength"],
                  frames=doc["frames"], traces_verified=times is not None,
                  absolute_time="all_samples" if times is not None else "opening_cohorts_only",
                  overall=totals(rows, times), by_mode=modes, sensitivity=sensitivity(doc["twins"]))
    if brief:
        for mode in result["sensitivity"].values():
            del mode["pairs"]
    else:
        result["records"] = rows
    return result


def report(record_sha, score_sha, traces=None, brief=False):
    doc, spec, pins = load(record_sha, score_sha)
    return dict(sha256=pins, **summary(doc, spec, traces, brief))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record-sha", required=True)
    p.add_argument("--score-sha", required=True)
    p.add_argument("--traces", type=Path, help="base.bin ve alt.bin içeren dizin")
    p.add_argument("--brief", action="store_true", help="Koşul başına ayrıntıları kaldır")
    args = p.parse_args()
    print(json.dumps(report(**vars(args)), indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
