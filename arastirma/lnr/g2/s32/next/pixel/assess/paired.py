"""Equally weighted, paired family inference shared by regression diagnostics."""
from functools import lru_cache
import numpy as np


@lru_cache(maxsize=16)
def draws(n):
    if n < 8:
        raise ValueError("at least eight families")
    idx = np.random.default_rng(2027).integers(n, size=(4000, n))
    idx.setflags(write=False)
    return idx


def interval(sample):
    return np.percentile(sample, [2.5, 97.5]).tolist()


def stats(values, families=None):
    a = np.asarray(values, dtype=float)
    if a.ndim != 1 or not np.isfinite(a).all():
        raise ValueError("invalid metric")
    n = len(a)
    d = dict(n=n, mean=float(a.mean()) if n else None,
             ci=interval(a[draws(n)].mean(1)) if n >= 8 else None,
             minimum=float(a.min()) if n else None, maximum=float(a.max()) if n else None)
    if families is not None:
        d["worst3"] = sorted(zip(families, a.tolist()), key=lambda r:-r[1])[:3]
        d["worst"] = d["worst3"][0][0] if n else None
    return d


def common(rows, names, key, term=None):
    # Scene stores one pre-aggregated observation per distinct family. Never
    # resample twins, frames, masks or methods as separate families.
    families, values = [], []
    for family, row in sorted(rows.items()):
        try:
            if term is None:
                pairs = [(row[k]["n"][key], row[k]["values"][key]) for k in names]
            else:
                pairs = [(row[k]["direction"][key]["n"], row[k]["direction"][key][term])
                         for k in names]
        except KeyError as e:
            raise ValueError("missing family observation") from e
        n = pairs[0][0]
        if type(n) is not int or n < 0 or any(i != n for i, _ in pairs):
            raise ValueError("masks do not agree")
        if any(x is not None and not np.isfinite(x) for _, x in pairs):
            raise ValueError("nonfinite observation")
        if n < 64 or any(x is None for _, x in pairs):
            continue
        families.append(family)
        values.append([x for _, x in pairs])
    return families, np.asarray(values, dtype=float).reshape(-1, len(names)).T


def score(rows, method, key, term=None):
    _, (v,) = common(rows, (method,), key, term)
    return stats(v)


def delta(rows, name, ref, key, term=None):
    families, (v, other) = common(rows, (name, ref), key, term)
    return stats(v - other, families)


def retention(rows, key, noise, candidate="Y"):
    if not np.isfinite(noise) or noise < 0:
        raise ValueError("invalid repeat")
    families, (x, s, y) = common(rows, ("X", "S32", candidate), key)
    a, b = x - y, x - s
    n = len(families)
    A, B, loss = stats(a), stats(b), stats(y - s, families)
    reliable = bool(B["ci"] and B["ci"][0] > max(.0001, noise))
    k = ci = None
    if reliable:
        k = float(a.mean() / b.mean())
        idx = draws(n)
        bb = b[idx].mean(1)
        if (bb > 0).all():
            ci = interval(a[idx].mean(1) / bb)
    return dict(A=A, B=B, K=k, K_ci=ci, reliable=reliable, families=families,
                margin90=stats(a - .9 * b), margin100=stats(a - b), loss=loss,
                worst=loss["worst"], worst_safe=bool(n >= 8 and loss["maximum"] <= .001),
                passes90=bool(reliable and (a - .9 * b).mean() >= 0),
                passes100=bool(reliable and (a - b).mean() >= 0))


def trail_flags(contrast, fields):
    fails, missing = [], []
    for key in fields:
        r = contrast.get(key)
        if r is None or r["n"] < 8 or r["mean"] is None:
            missing.append(key)
        elif r["mean"] > 1.e-6:
            fails.append(key)
    return fails, missing
