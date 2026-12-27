"""Harbor28 için yalnız NumPy kalan işlemini dondurulmuş C++ kuralıyla eşleştir."""
from functools import lru_cache
from types import SimpleNamespace

import harbor28run as H

D, L, O, R, S, bind, require = H.D, H.L, H.B, H.R, H.S, H.bind, H.require
PLAN = H.PLAN
METHODS = D/"evidence/harbor28_methods.json"
PLAN_PIN = "12eef2c9d99dcb7f95dd8a4215c2d96e2ef25807f69b502dfa98caf75e7e79f1"
METHOD_PIN = "a5e9493ff2009176294da96f27f6474f111f194514d8aa95f32f746a8af55625"
R.verify(PLAN, PLAN_PIN)
R.verify(METHODS, METHOD_PIN)
R.verify(D/"harbor28.py", R.read(PLAN)["sources"]["harbor28.py"])
R.verify(D/"harbor28run.py", R.read(PLAN)["sources"]["harbor28run.py"])

# C++ keeps the sign of the dividend. Isolate the new function and its layer cache.
B = SimpleNamespace(**vars(O))
B.coverage = L.adapt(O.coverage, "(b+18) % 18", "np.fmod(b+18, 18)")
B.layers = lru_cache(maxsize=2)(bind(O.layers.__wrapped__, coverage=B.coverage))
B.coordinates = bind(O.coordinates, layers=B.layers)
B.groups = bind(O.groups, coordinates=B.coordinates, layers=B.layers)
B.planes = bind(O.planes, layers=B.layers)
B.detail_pairs = bind(O.detail_pairs, coordinates=B.coordinates, groups=B.groups)
B.blocks = bind(O.blocks, layers=B.layers)
B._case = bind(O._case, coordinates=B.coordinates, groups=B.groups, layers=B.layers,
               planes=B.planes, detail_pairs=B.detail_pairs)
_cpu_check = bind(O.check, _case=B._case)


def sources():
    R.verify(PLAN, PLAN_PIN)
    R.verify(METHODS, METHOD_PIN)
    return {**H.sources(), "evidence/harbor28_methods.json": METHOD_PIN,
            **{k: R.digest(D/k) for k in ("harbor28fix.py", "test_harbor28fix.py")}}


def checked_manifest(path, pin):
    require(pin == METHOD_PIN, "frozen method list")
    rows = H.checked_manifest(path, pin)
    require(rows == R.read(METHODS), "manifest mismatch")
    return rows


def check():
    R.verify(METHODS, METHOD_PIN)
    spec = _cpu_check()
    spec["sha256"]["python_reference"] = R.digest(D/"harbor28fix.py")
    return spec


B.check = check


def check_input(spec, pin):
    require(pin == METHOD_PIN and spec["sha256"]["python_reference"] == R.digest(D/"harbor28fix.py"),
            "reference mismatch")
    return H.check_input(spec, pin)


alignment = bind(H.alignment, B=B, _align=bind(S.alignment, P=B))
detail = bind(H.detail, B=B)
_runtime = bind(H._runtime, B=B, alignment=alignment, sources=sources, check_input=check_input,
                checked_manifest=checked_manifest)
ready = bind(H.ready, check_input=check_input, _runtime=_runtime)
prepare = bind(H.prepare, B=B, sources=sources, checked_manifest=checked_manifest, check_input=check_input,
               _runtime=_runtime)
inspect = bind(H.inspect, ready=ready)
capture = bind(H.capture, ready=ready)
verify_capture = bind(H.verify_capture, ready=ready)
verify = bind(H.verify, B=B, check_input=check_input, sources=sources)
collect = bind(H.collect, B=B, detail=detail, ready=ready, verify_capture=verify_capture, verify=verify)


def save_manifest(*args):
    raise ValueError("Yöntemler zaten sabit")


main = bind(H.main, sources=sources, save_manifest=save_manifest, prepare=prepare, inspect=inspect,
            capture=capture, verify_capture=verify_capture, collect=collect)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main()
