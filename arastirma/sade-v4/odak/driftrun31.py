"""Drift 30'un tek adaylı koşucusu. Yalnız run ağı yürütür."""
from hashlib import sha256
import json
import re
from types import SimpleNamespace

import numpy as np

import drift30 as B
import harborrun29 as history

H, L, S, R = history.F.H, history.L, history.S, history.F.R
D, bind, require = B.D, L.bind, L.require
CONTROL, PLAN, TWINS, NETS = history.PRIOR, B.PLAN, B.TWINS, R.NETS
PLAN_PIN = "0980e594e686a45ba2a4877c7ed6332a32e04a2fa7c17f2a690ce60b490a4c2b"
RECORD = "637c77db1361982db95ac1774121e738ed347bfde8712dc0b04f34a8160ac192"
SCORE = "532a5caa9861817ecf7bdafa8eeb4ecd17c947b4b5e64d19d04f4e11c56e4b94"
PINS = {"evidence/drift30_plan.json": PLAN_PIN, "evidence/harbor28_record.json": RECORD,
        "evidence/harbor28_score.json": SCORE,
        "harborrun29.py": "5ff99f0157a9caae53668ad2e8254e59869a7e2c39370841c9bf48206327e47d",
        "test_harborrun29.py": "2b564c4c34a76ed98f2399e6722a9256f9af9ff304951a00b8f119acede0fcbd"}
SIGNALS = ("event", "bare", "residual")
PERIODS = ("moving", "stop", "after", "post")


def plan():
    R.verify(PLAN, PLAN_PIN)
    recipe = B.plan()
    require(recipe == R.read(PLAN), "Drift recipe changed")
    return recipe


def fixed():
    """Validate the published identities only. No Harbor directory, traces or executable."""
    for path, pin in PINS.items():
        R.verify(D/path, pin)
    rows = history.fixed()
    score = R.read(D/"evidence/harbor28_score.json")
    record = R.read(D/"evidence/harbor28_record.json")
    history.check_previous(score, history.old_pins(RECORD, SCORE))
    require(record == dict(**R.read(history.PREPARED), prepared_sha256=history.BASE["prepared"],
                           files=score["files"]) and record["methods"] == rows, "Harbor controls")
    return rows


def sources():
    fixed()
    return {**history.sources(), **PINS, **plan()["sources"],
            **{k: R.digest(D/k) for k in ("driftrun31.py", "test_driftrun31.py")}}


def names_only(names):
    names = R.names_only(names)
    require(names[:-1] == CONTROL and len(names) == 12, "eleven fixed controls and one candidate last")
    return names


def validate_methods(rows):
    names_only(m["name"] for m in rows)
    require(rows[:-1] == fixed(), "control identities or order")
    last = rows[-1]
    require(set(last["spv_sha256"]) == set(R.PAIR) and
            all(re.fullmatch("[a-f0-9]{64}", v) for v in (last["source_sha256"], *last["spv_sha256"].values())),
            "candidate hashes")
    return rows


manifest = bind(H.manifest, validate_methods=validate_methods)
save_manifest = bind(H.save_manifest, fixed=fixed, sources=sources, manifest=manifest)
checked_manifest = bind(R.checked_manifest, manifest=manifest)
geometry = L.adapt(S.geometry, "t.max() <= 6", "t.max() <= P.LENGTH-P.AGES", P=B)
check_rows = L.adapt(S.check_rows, "quiet_n = 11*", "quiet_n = (P.LENGTH-1)*", P=B)
analyse = bind(S.analyse, geometry=geometry, _pool=bind(S._pool, P=B))
alignment = bind(H.alignment, B=B, _align=bind(S.alignment, P=B))
detail = bind(L.detail, B=B)
_check_log = bind(R.validate_log, P=B)


def validate_log(log, device, names, scene):
    require(tuple(scene["order"]) == B.CASES and scene["frames_per_method"] == 288, "scene order")
    _check_log(log, device, names_only(names), scene)
    for line in log.splitlines():
        if line.startswith("AROW "):
            require(float(line.split()[18]) == B.QUIET, "quiet band")


def check_input(spec, pin):
    recipe = plan()
    require(spec["manifest_sha256"] == pin and spec["plan_sha256"] == PLAN_PIN, "input binding")
    require(all(spec[k] == recipe[k] for k in ("fixture", "size", "frames", "margin", "quiet_start",
                "address", "last_moving", "frames_per_method")) and spec["paired_ages"] == B.AGES
            and spec["order"] == recipe["cases"] == list(spec["cases"]), "input layout")
    hashes = dict(host=recipe["host"], cpu=recipe["cpu"], fixture=recipe["fixture_include"],
                  scene=recipe["scene"], fast=B.L.FAST_PIN, reversal=recipe["sources"]["../denge/reversal.inc"],
                  generator=recipe["sources"]["drift30.py"], phaseveil=recipe["sources"]["phaseveil.py"],
                  blind26=recipe["sources"]["blind26.py"], harbor28=recipe["sources"]["harbor28.py"])
    require(hashes == spec["sha256"], "input source identity")
    B.check_twins(spec["cases"])
    total = 0
    for case, row in spec["cases"].items():
        last = B.LAST_MOVING[B.parts(case)[1]]
        total += row["n"]
        n = row["n"]
        g = row["groups"]
        require(len(row["starts"]) == B.LENGTH-B.AGES and min(row["starts"]) > 0
                and sum(row["starts"]) == n > 1000 and all(0 < v <= n for v in g.values()), "cohort")
        require(sum(g[k] for k in ("during", "straddle", "at_stop", "after")) == n
                and g["would_edit"]+g["moving_unedited"] == sum(row["starts"][:last])
                and g["at_stop"] == row["starts"][last], "stop cohorts")
        require(len(row["guide_support"]) == B.LENGTH and all(
            value > 0 if 0 < t <= last else value == 0 for t, value in enumerate(row["guide_support"])),
            "guide support schedule")
    require(total == spec["centers"] and spec["paired_observations"] == total*B.AGES
            and spec["bytes_per_method"] == total*36, "coverage")
    return spec


# Harbor's private runtime stages the adjusted include and binds the input pin.
# Drift restores Phaseveil's original six-case self-check instead of Harbor's four.
_runtime = L.adapt(H._runtime, 'L.adapt(R.prepare, "ACHECK 6 paired", "ACHECK 4 paired",',
                   'bind(R.prepare,', B=B, sources=sources, checked_manifest=checked_manifest,
                   alignment=alignment, validate_log=validate_log, names_only=names_only,
                   check_input=check_input, analyse=analyse, check_rows=check_rows)
ready = bind(H.ready, check_input=check_input, _runtime=_runtime)
prepare = bind(H.prepare, B=B, PLAN=PLAN, sources=sources, checked_manifest=checked_manifest,
               check_input=check_input, _runtime=_runtime)
inspect = bind(H.inspect, ready=ready)
capture = bind(H.capture, ready=ready)
verify_capture = bind(H.verify_capture, ready=ready)


def periods(frames, last):
    """One step belongs to its destination. 'post' is the union of stop and after."""
    return dict(moving=frames <= last, stop=frames == last+1, after=frames > last+1, post=frames > last)


def phase_stats(delta, masks):
    """All sums in RGB8 code units or squared units. Rows overlap only in post."""
    rgb = abs(delta)
    energy = (delta*delta).sum(2)
    movement = (np.diff(delta, axis=0)**2).sum(2)
    chroma = abs(S.opponent(delta))
    changed = (delta != 0).any(2)
    return {name: dict(n=int(mask.sum()), transitions=int(mask[1:].sum()),
                       changed=int(changed[mask].sum()), mae_units=int(rgb[mask].sum()),
                       squared=int(energy[mask].sum()), moving=int(movement[mask[1:]].sum()),
                       chroma=int((chroma[mask]**2).sum()), peak=int(rgb[mask].max(initial=0)),
                       opponent_peak=int(chroma[mask].max(initial=0))) for name, mask in masks.items()}


def twins(left, right, masks):
    # Positive means perturbed guide minus exact guide at the same world address.
    ages = L.T.effect(left, right)
    event, bare = right.astype(np.int32)-left.astype(np.int32)
    data = dict(event=event, bare=bare, residual=event-bare)
    windows = {key: phase_stats(values, masks) for key, values in data.items()}
    return ages, windows


def twin_rows(blocks, names, spec):
    B.check_twins(spec["cases"])
    out = {}
    for mode, pairs in TWINS.items():
        rows = out[mode] = []
        for left, right in pairs:
            path = B.parts(left)[1]
            info = spec["cases"][left]
            xyz = B.coordinates(left)
            require(S.digest(xyz) == info["address_sha256"] and len(xyz) == info["n"], "twin addresses")
            last = B.LAST_MOVING[path]
            masks = periods(xyz[:, 2]+np.arange(B.AGES)[:, None], last)
            scores, windows = {}, {}
            for method, a, b in zip(names, blocks[left], blocks[right], strict=True):
                require(a.shape == (2, B.AGES, len(xyz), 3), "twin block shape")
                scores[method], windows[method] = twins(a, b, masks)
            unmatched = [m for m in names if scores[m]["bare"]["peak"]]
            rows.append(dict(left=left, right=right, n=len(xyz), scores=scores, windows=windows,
                             first_stopped=last+1, unmatched_bare=unmatched))
    return out


def verify_phases(row, names, info):
    """Rebuild time denominators from the histogram, independent of raw order."""
    last = B.LAST_MOVING[B.parts(row["left"])[1]]
    require(row["first_stopped"] == last+1 and list(row["windows"]) == names, "twin window order")
    starts = np.asarray(info["starts"], dtype=np.int64)
    frames = np.arange(1, len(starts)+1)+np.arange(B.AGES)[:, None]
    counts = {k: (int((v*starts).sum()), int((v[1:]*starts).sum())) for k, v in periods(frames, last).items()}
    require(row["unmatched_bare"] == [m for m in names if row["scores"][m]["bare"]["peak"]], "control flag")
    for m in names:
        ages, windows = row["scores"][m], row["windows"][m]
        require(tuple(windows) == SIGNALS, "twin signals")
        for signal, bins in windows.items():
            limit = 510 if signal == "residual" else 255
            require(tuple(bins) == PERIODS, "time order")
            for key, z in bins.items():
                n, transitions = counts[key]
                require((z["n"], z["transitions"]) == (n, transitions)
                        and 0 <= z["changed"] <= n and 0 <= z["peak"] <= limit
                        and 0 <= z["opponent_peak"] <= 2*z["peak"]
                        and z["changed"] <= z["mae_units"] <= 3*z["changed"]*z["peak"]
                        and z["mae_units"] <= z["squared"] <= z["mae_units"]*z["peak"]
                        and 0 <= z["chroma"] <= 2*z["changed"]*z["opponent_peak"]**2
                        and 0 <= z["moving"] <= 3*transitions*(2*limit)**2, "phase bounds")
            for k in ("changed", "mae_units", "squared", "moving", "chroma"):
                require(bins["stop"][k]+bins["after"][k] == bins["post"][k], "post split")
                if k != "chroma":
                    require(bins["moving"][k]+bins["post"][k] == sum(ages[signal][k]), "age split")
            for k in ("peak", "opponent_peak"):
                require(max(bins["stop"][k], bins["after"][k]) == bins["post"][k] and
                        max(bins["moving"][k], bins["post"][k]) == ages[signal][k], "phase peak")
        if m not in row["unmatched_bare"]:
            require(ages["event"] == ages["residual"] and windows["event"] == windows["residual"],
                    "equal bare output identity")


# Retain all original checks on the record, including the raw age and transition lengths.
def paired_rows(data):
    for mode in TWINS:
        yield from zip(data[mode], TWINS[mode], strict=True)


_schema = L.adapt(L.verify, 'zip(doc["twins"][net]["lighting"], TWINS["lighting"], strict=True)',
                  'paired_rows(doc["twins"][net])', paired_rows=paired_rows)
_base_verify = bind(H.verify, L=SimpleNamespace(verify=_schema), B=B, PLAN=PLAN, QUIET=B.QUIET,
                    sources=sources, validate_methods=validate_methods, check_input=check_input, TWINS=TWINS)


def json_pin(data):
    """Serialization used by the pinned R.write for the input and the method list."""
    return sha256((json.dumps(data, indent=2, allow_nan=False)+"\n").encode()).hexdigest()


def verify(doc, spec, prepared_pin, record_pin, input_pin):
    require(json_pin(doc["methods"]) == doc["manifest_sha256"] and json_pin(spec) == input_pin,
            "manifest or input SHA")
    require(_base_verify(doc, spec, prepared_pin, record_pin, input_pin), "score")
    require(doc["frames"] == 6912, "coverage")
    for net in NETS:
        for row, _ in paired_rows(doc["twins"][net]):
            verify_phases(row, doc["names"], spec["cases"][row["left"]])
    return True


collect = bind(H.collect, ready=ready, B=B, detail=detail, twin_rows=twin_rows,
               verify_capture=verify_capture, verify=verify)
main = bind(H.main, sources=sources, PLAN=PLAN, save_manifest=save_manifest, prepare=prepare,
            inspect=inspect, capture=capture, verify_capture=verify_capture, collect=collect)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main()
