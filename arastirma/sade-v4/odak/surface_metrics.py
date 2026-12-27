"""Shared, reference-only measurements for surface.py. No model takes these inputs."""
import numpy as np

EPS = 1.e-10
L = np.array([.2126, .7152, .0722])


def truth(samples):
    same, wrong, fresh, own, other = samples.T
    out = {}
    for name, mask in (("same", same == 1), ("changed", same == 0)):
        n = int(mask.sum())
        out[name] = dict(n=n, wrong=int(wrong[mask].sum()),
                         fresh=float(fresh[mask].mean()) if n else None,
                         own=float(own[mask].mean()) if n else None,
                         other=float(other[mask].mean()) if n else None)
    return out


def layout(mask, band, core, centre, stages):
    # All samples are pixel centres. Every accepted 5x5 square fits the chart.
    t, y, x = np.where(stages["all"][:, None, None] & core)
    assert min(t) and min(y) >= 2 and min(x) >= 2
    active = mask[t, y, x]
    bare = ~active
    prior = ~mask[t-1, y, x]
    zones = {k: m[t] for k, m in stages.items()}
    zones["centre"] = centre[y, x]
    zones["never"] = ~mask.any(0)[y, x]
    # First fully open frame is age zero. No hidden intermediate frame may intervene.
    for fixed, pattern in ((False, mask), (True, band)):
        opened = pattern[:-1] & ~pattern[1:]
        for age in range(7):
            left = t-age
            eligible = (left > 0) & opened[left-1, y, x]
            for j in range(age+1):
                eligible &= ~pattern[left+j, y, x]
            if fixed:
                eligible &= centre[y, x]
                assert eligible.sum() == 8  # four targets, both directions
            assert eligible.any() and not active[eligible].any()
            zones[("centre_age" if fixed else "age")+str(age)] = eligible
    for i in range(4):
        zones["band"+str(i)] = y//13 == i
    # A paired patch is useful only when the entire patch is unoccupied.
    windows = np.lib.stride_tricks.sliding_window_view(mask, (5, 5), axis=(1, 2))
    clean = ~windows[t, y-2, x-2].any((1, 2))
    # Directed links in the core, with one covered and one background pixel.
    edges = []
    for axis in (1, 2):
        m = mask != np.roll(mask, -1, axis)
        valid = core & np.roll(core, -1, axis-1)
        i, j, k = np.where(m & valid & stages["all"][:, None, None])
        u = np.stack((i, j, k), -1)
        v = u.copy()
        v[:, axis] += 1
        in_first = mask[i, j, k]
        edges.append(np.where(in_first[:, None, None], np.stack((u, v), 1), np.stack((v, u), 1)))
    edge = np.concatenate(edges)
    assert len(edge) and mask[tuple(edge[:, 0].T)].all() and not mask[tuple(edge[:, 1].T)].any()
    links = {"all": edge}
    for label in ("first", "forward", "moving", "stopped", "reverse"):
        selected = stages[label][edge[:, 0, 0]]
        links[label] = edge[selected]
    # Only count a sharp-edge link at a reveal age when its outside endpoint is that old.
    at = tuple(edge[:, 1].T)
    for age in range(7):
        exposure = np.zeros_like(mask)
        exposure[t, y, x] = zones["age"+str(age)]
        links["age"+str(age)] = edge[exposure[at]]
    return (t, y, x), zones, bare, prior, clean, links


def box(err, coords):
    t, y, x = coords
    # Signed channel means over the 5x5 neighbourhood, then RMS across R,G,B.
    ii = np.pad(err, ((0, 0), (1, 0), (1, 0), (0, 0), (0, 0)))
    np.cumsum(ii, axis=1, out=ii)
    np.cumsum(ii, axis=2, out=ii)
    mean = (ii[t, y+3, x+3]-ii[t, y-2, x+3]-ii[t, y+3, x-2]+ii[t, y-2, x-2])/25.
    for i in (0, len(t)//2, len(t)-1):
        check = err[t[i], y[i]-2:y[i]+3, x[i]-2:x[i]+3].mean((0, 1))
        np.testing.assert_allclose(mean[i], check, atol=EPS, rtol=0.)
    return np.sqrt(np.mean(mean**2, axis=-1))


def peak(group, name, values, points, case, growth=False):
    if not len(values):
        return
    diff = values-values[:, :1] if growth else values
    index = diff.argmax(0)
    cols = np.arange(len(index))
    selected = index, cols
    t, y, x = points[index].T
    # Statistic, paired V3, current method, condition index, absolute frame, x, y.
    rows = np.stack((diff[selected], values[index, 0], values[selected],
                     np.full_like(t, case), t, x, y), -1)
    if name in group:
        rows = np.where((rows[:, :1] > group[name][:, :1]), rows, group[name])
    group[name] = rows


def add(group, key, x):
    group[key] = group.get(key, 0)+x


def colour(delta):
    return np.abs(delta[..., (0, 2)]-delta[..., 1:2]).max(-1)


def edges(data, rgb, ref, links, case):
    a, b = tuple(links[:, 0].T), tuple(links[:, 1].T)
    lo, hi = np.minimum(ref[a], ref[b]), np.maximum(ref[a], ref[b])
    for pos, tag in enumerate(("inside", "outside")):
        region = data.setdefault(tag, {})
        points = links[:, pos]
        z = rgb[tuple(points.T)]
        low, high = np.maximum(lo-z, 0.), np.maximum(z-hi, 0.)
        add(region, "n", len(z))
        add(region, "low", low.sum((0, 2))/3.)
        add(region, "high", high.sum((0, 2))/3.)
        error = np.maximum(low, high).max(-1)
        peak(region, "pixel", error, points, case)
        peak(region, "pixel_growth", error, points, case, True)
    # Compare edge contrast with the full current reference. Report losses separately.
    region = data.setdefault("edge", {})
    edge = np.abs(rgb[a]-rgb[b])
    desired = hi-lo
    add(region, "n", len(edge))
    add(region, "contrast", edge.sum((0, 2))/3.)
    add(region, "desired", np.broadcast_to(desired, edge.shape).sum((0, 2))/3.)
    add(region, "contrast_loss", np.maximum(0., desired-edge).sum((0, 2))/3.)


def regions(data, case, err, layout_info, paired, case_summary, colour_loss):
    coords, zones, bare, prior, clean, _ = layout_info
    t, y, x = coords
    points = np.stack(coords, -1)
    e = err[coords]
    step = e-err[t-1, y, x]
    window = box(err, coords)
    pix = abs(e).max(-1)
    amp = abs(step).max(-1)
    chrom = colour(step)
    # Every entry is a non-negative magnitude. Temporal differences use the signed error first.
    fields = np.stack((abs(e).mean(-1), (e*e).mean(-1), abs(e[..., 0]-e[..., 1]),
                       abs(e[..., 2]-e[..., 1]), abs(e@L)), axis=1)
    fluct = abs(step).mean(-1)
    for label, m in zones.items():
        use = m & bare if paired else m
        if not use.any():
            continue
        i = np.flatnonzero(use)
        j = np.flatnonzero(use & prior) if paired else i
        k = np.flatnonzero(use & clean) if paired else i
        rec = data.setdefault(label, {})
        add(rec, "n", len(i))
        add(rec, "steps", len(j))
        add(rec, "patches", len(k))
        sums = fields[i].sum(0)
        for key, z in zip(("mae", "rms", "rg", "bg", "luma"), sums, strict=True):
            add(rec, key, z)
        if not paired:
            add(rec, "colour_loss", colour_loss[i].sum(0))
        p, q = pix[i], window[k]
        a, c = amp[j], chrom[j]
        step_sum = fluct[j].sum(0)
        add(rec, "delta", step_sum)
        add(rec, "stable", int((a[:, 0] < EPS).sum()))
        add(rec, "stable_colour", int((c[:, 0] < EPS).sum()))
        add(rec, "new_area", ((p[:, :1] <= 2.+EPS) & (p > 2.+EPS)).sum(0))
        add(rec, "new_step", ((a[:, :1] < EPS) & (a > 1.+EPS)).sum(0))
        add(rec, "new_colour", ((c[:, :1] < EPS) & (c > 1.+EPS)).sum(0))
        for key, v, at in (("pixel", p, i), ("patch", q, k), ("step", a, j), ("colour", c, j)):
            peak(rec, key, v, points[at], case)
            peak(rec, key+"_growth", v, points[at], case, True)
        if case_summary is not None and label in ("all", "age0", "stopped", "centre"):
            case_summary[label] = dict(n=len(i), mae=(sums[0]/len(i)).tolist(),
                                       delta=(step_sum/len(j)).tolist() if len(j) else None,
                                       peak=p.max(0).tolist())


def score(values, case, groups, scene, guide):
    rgb, blank, target, layout_info = values
    result = {}
    for code in ("raw", "fp16_rgb8"):
        def encode(x):
            if code == "raw":
                return x*255.
            return np.rint(x.astype(np.float16).astype(float)*255.)
        frame = encode(rgb)
        ideal = encode(target)
        record = groups.setdefault(code+"/"+scene+"/"+guide, {})
        for stage, links in layout_info[-1].items():
            if len(links):
                edges(record.setdefault("edge_"+stage, {}), frame, ideal, links, case)
        coords = layout_info[0]
        def chroma(z):
            return abs(z[..., (0, 2)]-z[..., 1:2])
        loss = np.maximum(chroma(ideal[coords])-chroma(frame[coords]), 0.).mean(-1)
        for label, pair, ref in (("target", False, ideal), ("paired", True, encode(blank))):
            summary = result.setdefault(label, {}) if code == "fp16_rgb8" else None
            regions(record.setdefault(label, {}), case, frame-ref, layout_info, pair, summary, loss)
    return result


def finish(groups):
    def normalise(row):
        r = {}
        for k, x in row.items():
            if isinstance(x, int):
                r[k] = x
            elif x.ndim == 2:
                r[k] = [[float(a), float(b), float(c), int(i), int(t), int(u), int(v)]
                        for a, b, c, i, t, u, v in x]
            elif k in ("new_area", "new_step", "new_colour"):
                assert x[0] == 0
                r[k] = x.tolist()
            else:
                n = row["steps" if k == "delta" else "n"]
                r[k] = (np.sqrt(x/n) if k == "rms" else x/n).tolist() if n else None
        return r
    return {name: {key: normalise(rows) if "n" in rows else {k: normalise(v) for k,v in rows.items()}
                   for key, rows in summary.items()} for name, summary in groups.items()}


def verify(left, right):
    if isinstance(left, dict):
        assert left.keys() == right.keys()
        for k in left:
            verify(left[k], right[k])
    elif isinstance(left, list):
        np.testing.assert_allclose(left, right[:len(left)], rtol=0., atol=EPS)
    else:
        assert left == right
