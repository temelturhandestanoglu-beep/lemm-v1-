"""Cut 33. Sabit girdideki görünür RGB8 adımlarının CPU üzerinde ikincil tanısı."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import cutfix35 as F
import cutread35 as R

S, U, D, check = R.S, F.R, R.D, R.check
OUT = D / "evidence/cutstill36.json"
SCORE = "a9fc053d4044b6d259fbec50404e74e70972e89d014bcd0529acab6351a2fd6b"
RECORD = "c7fdf5ccf88bf57b70a3369ffc2099a7c35354935202b55dfed40035fd7f4f62"
METHODS = ("V3", "pinion", "heddle", "pawl")
SOURCES = ("cutstill36.py", "cutread35.py", "cutfix35.py", "cutrun34.py", "cutscore34.py", "cut33.py")


def validate(root):
    doc = R.load(D/"evidence/cut34_score.json", SCORE)
    cap = R.load(root/"record.json", RECORD)
    prep = R.load(root/"prepared.json", R.PREP)
    R.header(doc, prep, R.PREP)
    check(cap == dict(**prep, prepared_sha256=R.PREP, files=doc["files"])
          and doc["record_sha256"] == RECORD and doc["names"] == list(METHODS), "çekim")
    F.first(root)
    with (root/"inputs.bin").open("rb") as f:
        verified = U.inspect_inputs(f)
    check(verified == dict(inputs=cap["inputs"], input_sha256=doc["inputs_sha256"]), "oyun girişleri")
    return doc, cap


def history(cap):
    # Ortak hareket 16 karede bir tekrar eder. Son çevrim ve tam duruşu doğrudan eşle.
    rgb, moving = [], []
    for j in range(80, 97):
        planes = U.B.planes("cold", j)
        check([S.digest(v) for v in planes] == cap["inputs"]["cold"][j], "girdi tarifi")
        rgb.append(planes[0][..., :3])
        moving.append(np.any(planes[1] != 0, axis=-1))
    check(np.array_equal(rgb[-1], rgb[-2]) and not moving[-1].any(), "duruş girişi")
    x = np.stack(rgb)
    diff = np.any(x[1:] != x[:-1], axis=-1)
    last = np.where(diff, np.arange(81, 97)[:, None, None], 0).max(0)
    # q=15 ve q=0 aynı piksel olduğu için son çevrimdeki değişim tüm q'ları kapsar.
    recent = last >= 93
    unchanged5 = S.box((last != 0)[None].astype(np.int32), audit=True)[0][3:-3, 3:-3] == 0
    near = np.lib.stride_tricks.sliding_window_view(recent, (3, 3)).any((-1, -2))[4:-4, 4:-4]
    nearby = S.box(recent[None].astype(np.int32), audit=True)[0][3:-3, 3:-3] != 0
    return dict(last=last[5:-5, 5:-5], moving=moving[-2][5:-5, 5:-5], unchanged5=unchanged5,
                near3=near, near5=nearby, rgb=x[-1, 5:-5, 5:-5])


def load_arms(root, net, doc, cap):
    path, log = root/(net+".bin"), root/(net+".txt")
    files = doc["files"][net]
    check(U.digest(path) == files["trace"] and U.digest(log) == files["log"], "ham iz")
    F.full_log(log.read_text(), cap["device"], METHODS)
    for method, arms in U.blocks(path, METHODS):
        check({k: S.digest(a) for k, a in arms.items()} == files["arms"][method], "yöntem ve kol SHA")
        yield method, {k: a[-32:, 5:-5, 5:-5].copy() for k, a in arms.items()}


def opp(z):
    return z[..., ::2] - z[..., 1:2]


def sq(z):
    return np.einsum("...i,...i->...", z, z, dtype=np.int32)


def sums(x):
    return x.sum(axis=(1, 2), dtype=np.int64).tolist()


def hits(u, v):
    stable = sq(opp(v)) == 0
    return stable, stable & (np.max(abs(opp(u)), axis=-1) > 1)


def check_scores(row, data, reference):
    # Donmuş puanın sadece duruş satırlarını ham bloktan denetle.
    result = {}
    for arm in S.MAIN:
        out = data[arm].astype(np.int32)
        u = np.diff(out, axis=0)
        stable, jump = hits(u, np.diff(reference[arm].astype(np.int32), axis=0))
        rows = row["new_colour"][arm]["common"]
        check(rows["frames"][97:] == [list(r) for r in zip(sums(stable), sums(jump), strict=True)]
              and rows["periods"]["still"] == dict(stable=int(stable.sum()), added=int(jump.sum())),
              "yeni renk satırları")
        effect = row["effect"][arm]["common"]
        e = sums(sq(u))
        check(e == [f[10] for f in effect["frames"][97:]]
              and sum(e) == effect["periods"]["still"]["step_sq"], "etki adımı")
        result[arm] = dict(added=int(jump.sum()), stable=int(stable.sum()), step_sq=sum(e),
                           rgb_sha256=S.digest(data[arm]))
    check(np.array_equal(data["repeat_a"], data["a"]), "A′")
    pairs = {}
    for a, b in S.PAIRS:
        z = data[a].astype(np.int32) - data[b]
        period = row["pairs"][a+"-"+b]["periods"]
        e = int(sq(z).sum())
        s = int(sq(np.diff(z, axis=0)).sum())
        check((e, s) == (period["stop"]["squared"], period["still"]["step_sq"]), "geçmiş çifti")
        pairs[a+"-"+b] = dict(squared=e, step_sq=s)
    return result, pairs


def peak(field, other, relative=False):
    """Aynı yerdeki değer ve fark. Eşitlikte erken j, küçük y ve x."""
    def best(a, b, margin):
        z = a-b if relative else a
        t, y, x = np.unravel_index(np.argmax(z), z.shape)
        return dict(j=int(t)+97, x=int(x)+margin, y=int(y)+margin, value=int(z[t, y, x]),
                    method=int(a[t, y, x]), V3=int(b[t, y, x]))
    return dict(pixel=best(field, other, 5), patch=best(S.box(field), S.box(other), 7))


def tail(a):
    # Son iki faza göre ölç. İlk gözlenebilir iki periyot yoksa kesintisiz döngü çıkarsama.
    t = np.arange(len(a))
    same_phase = a[-2:][t % 2]
    unequal = sq(a - same_phase) != 0
    first = int(np.flatnonzero(unequal.any((1, 2)))[-1]+1) if unequal.any() else 0
    u = np.diff(a, axis=0)
    phase = np.diff(same_phase, axis=0)
    r = u - phase
    total, alternating, transient = (int(sq(x).sum()) for x in (u, phase, r))
    cross = 2*int((phase*r).sum())
    check(total == alternating + transient + cross, "iki faz enerjisi")
    active = sq(phase[-1]) != 0
    return dict(from_j=96+first, sample_frames=len(a)-first, two_lag_changed=sums(sq(a[2:]-a[:-2]) != 0),
                final_active=int(active.sum()), final_rgb_sq=int(sq(u[-1]).sum()),
                final_opp_sq=int(sq(opp(u[-1])).sum()), total=total, phase=alternating, residual=transient,
                cross=cross, examples=[dict(x=int(x)+5, y=int(y)+5, rgb=a[-2:, y, x].tolist())
                                       for y, x in np.argwhere(active)[:8]])


def attribution(mask, scene, stable):
    c = mask.sum(0)
    last = scene["last"]
    ages = {}
    for k in np.unique(last):
        hit = last == k
        ages[str(k)] = dict(centres=int(hit.sum()), jumps=int(c[hit].sum()))
    reach = {k: dict(centres=int(m.sum()), eligible=int(stable[:, m].sum()), jumps=int(c[m].sum()))
             for k, m in (("centre", last >= 93), ("3x3", scene["near3"]), ("5x5", scene["near5"]))}
    return dict(last_rgb_change=ages, recent=reach, prior_moving=int(c[scene["moving"]].sum()),
                no_change_5x5=int(c[scene["unchanged5"]].sum()))


def diagnose(rgb, control, scene):
    check(rgb.shape == control.shape and len(rgb) == 32 and rgb.dtype == control.dtype == np.uint8, "RGB8")
    a, b = rgb.astype(np.int32), control.astype(np.int32)
    u, v = np.diff(a, axis=0), np.diff(b, axis=0)
    stable, jump = hits(u, v)
    op = opp(u)
    counts = np.bincount(jump.sum(0).ravel()).tolist()
    again = jump[1:] & jump[:-1]
    turn = (op[1:]*op[:-1]).sum(-1) < 0
    event = jump.astype(np.int32)
    profile = dict(added=sums(jump), rgb_sq=sums(sq(u)), opponent_sq=sums(sq(op)),
                   rgb_moving=sums(sq(u) > 0), colour_stable=sums(stable))
    peaks = {}
    for label, f, other in (("rgb", sq(u), sq(v)), ("opponent", sq(op), sq(opp(v)))):
        peaks[label] = dict(absolute=peak(f, other), delta=peak(f, other, True))
    details = None
    if jump.any():
        loc = peak(event*sq(op), np.zeros_like(event))
        hit = loc["pixel"]
        j, x, y = hit["j"], hit["x"]-5, hit["y"]-5
        details = dict(opponent_sq=loc, count=peak(event, np.zeros_like(event))["patch"],
                       peak_channel=int(abs(op[jump]).max()), source=scene["rgb"][y, x].tolist(),
                       samples={k: data[j-97:j-95, y, x].tolist() for k, data in (("method", a), ("V3", b))})
    by_phase = {}
    for slot, key in enumerate(("even", "odd")):
        pick = np.arange(97, 128)%2 == slot
        by_phase[key] = {k: sum(x for x, ok in zip(seq, pick) if ok) for k, seq in profile.items()}
    return dict(profile=profile, by_destination=by_phase, jumps=int(jump.sum()), unique=int(jump.any(0).sum()),
                histogram=counts, adjacent=int(again.sum()), reversed_opponent=int((again & turn).sum()),
                exact_RGB_return=int((again & (sq(u[1:]+u[:-1]) == 0)).sum()),
                V3_rgb_stable=int((jump & (sq(v) == 0)).sum()),
                last_added=int(np.flatnonzero(jump.any((1, 2)))[-1])+97 if jump.any() else None,
                tail_at_hits=int(((sq(u[-1]) != 0) & jump.any(0)).sum()),
                jump_rgb_sq=int(sq(u)[jump].sum()),
                jump_opponent_sq=int(sq(op)[jump].sum()), jump_worst=details, worst=peaks, tail=tail(a),
                history=attribution(jump, scene, stable)), jump


def report(root):
    doc, cap = validate(root)
    scene = history(cap)
    networks, pawl = {}, {}
    for net in U.NETS:
        rows = {}
        for m, a in load_arms(root, net, doc, cap):
            if m == "V3":
                ref = a
            if m == "pinion":
                pinion = a["a"]
            arms, pairs = check_scores(doc["records"][net][m], a, ref)
            # Aynı içerik dört kez raporlanmasın. Eşitlik bozulursa ortak özet geçersizdir.
            check(all(np.array_equal(a[k], a["a"]) for k in S.MAIN), "eş kollar birleşmedi")
            stats, mask = diagnose(a["a"], ref["a"], scene)
            rows[m] = dict(arms=arms, pairs=pairs, common=stats)
            if m != "V3":
                rows[m]["vs_pinion_changed"] = int(np.any(a["a"] != pinion, axis=-1).sum())
            if m == "pawl":
                pawl[net] = mask
        networks[net] = rows
    base, alt = (pawl[k] for k in U.NETS)
    return dict(strength=doc["strength"], area=doc["area"], raw=doc["files"],
                sha256=dict(score=SCORE, record=RECORD, prepared=R.PREP, inputs=doc["inputs_sha256"]),
                sources={k: U.digest(D/k) for k in SOURCES}, records=networks,
                same_pawl_step=int((base & alt).sum()), same_pawl_xy=int((base.any(0) & alt.any(0)).sum()))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    data = report(args.root)
    raw = (json.dumps(data, allow_nan=False, separators=(",", ":"), sort_keys=True)+"\n").encode()
    if args.record:
        with OUT.open("xb") as f:
            f.write(raw)
    else:
        check(raw == OUT.read_bytes(), "tekrar")
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
