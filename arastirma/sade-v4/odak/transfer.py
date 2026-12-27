"""Önceki İzlek deneyini sabit Odak katsayılarıyla, geçici dizinde tekrarla."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[name] = "1"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMMIT = "c8218a699fdf9bb989bb3fd869f29621757d1f08"
SOURCE = "d2bf6f8bd4dcc2d3b9eac7c63e38f2c73838985e8bf195298d670fce9233a781"
RECORD = "759a81155242be93713da0846c31aaf74ee0e5c39c0b064ade88a60a7ca1528f"
MODELS = ("model.py", "fitmodel.py", "gradmodel.py", "mixmodel.py")
INPUTS = (*MODELS, "evidence/weights.json", "evidence/gradweights.json", "transfer.py",
          "../eksen/axis.py", "../eksen/evidence/fit.json", "../eksen/evidence/joint.json",
          "../omuz/candidates.py")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def provenance():
    return {s: digest((HERE / s).read_bytes()) for s in INPUTS}


def upstream(rel, expected):
    key = f"{COMMIT}:arastirma/sade-v4/{rel}"
    data = subprocess.check_output(["git", "show", key], cwd=ROOT)
    if digest(data) != expected:
        raise ValueError(f"Kaynak özeti uyuşmuyor: {rel}")
    return data


# unseen.py, bu dosyayı aday arayüzü olarak bir kez yükler.
if __name__ != "__main__":
    shield = runpy.run_path(str(ROOT / "eksen/axis.py"))["pic"]
    candidates = [runpy.run_path(str(HERE / filename))["pic"] for filename in MODELS]


def pic(x, p, q, n, m, *, slot, past, age, gap, mv, second, field):
    result = dict(shield=shield(x, p, q, n, m, slot=slot, past=past, age=age,
                                gap=gap, mv=mv, second=second)["shield"])
    for model in candidates:
        outputs = model(x, p, q, slot=slot, gap=gap)
        assert not (outputs.keys() & result.keys())
        result.update(outputs)
    assert len(result) == 16
    return result


def compare(a, b):
    """Tüm genel, yön ve zemin tablolarında ilk iki yöntemi karşılaştır."""
    if isinstance(b, dict):
        assert a.keys() == b.keys()
        return sum(compare(a[k], v) for k, v in b.items())
    if isinstance(b, list):
        assert len(a) == len(b) == 17
        return sum(compare(a[i], b[i]) for i in (0, 1))
    if isinstance(b, float):
        assert math.isclose(a, b, rel_tol=0., abs_tol=1.e-10), (a, b)
    else:
        assert a == b, (a, b)
    return 1


def replay(tmp, reference):
    # Bu deneye ait dosyaları yalnızca içerik özetinden sonra çalıştır.
    files = ["izlek/unseen.py", "izlek/stage.py", "omuz/candidates.py", "omuz/filament.py",
             "omuz/transverse.py", "eksen/oblique.py", "bagimsiz/directional.py",
             "koruma/quiet/quiet.py"]
    files += [f"izlek/evidence/{s}.json" for s in ("filament", "transverse", "oblique")]
    assert reference["sha256"]["unseen.py"] == SOURCE
    for rel in files:
        path = tmp / rel
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(upstream(rel, reference["sha256"][path.name]))
    output = tmp / "result.json"
    old = sys.argv
    try:
        sys.argv = ["unseen.py", "--root", str(tmp), "--candidate", str(HERE / "transfer.py"),
                    "--out", str(output)]
        runpy.run_path(str(tmp / "izlek/unseen.py"), run_name="__main__")
    finally:
        sys.argv = old
    return json.loads(output.read_text())


def main():
    if not __debug__:
        raise RuntimeError("Denetimler için Python -O kullanmayın")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "evidence/transfer.json")
    args = parser.parse_args()
    hashes = provenance()
    prior = json.loads(upstream("izlek/evidence/unseen.json", RECORD))
    with TemporaryDirectory() as folder:
        report = replay(Path(folder), prior)
    assert hashes == provenance()
    assert report["names"][:2] == prior["names"][:2] == ["V3", "shield"]
    assert report["original_methods_checked"] == ["V3", "shield"]
    for key in ("seed", "bank", "field", "original_verified_per_mode", "transitions_per_mode"):
        assert report[key] == prior[key]
    for mode in ("normal", "isolated"):
        assert report[mode]["cases"] == 2304
    checks = sum(compare(report[m], prior[m]) for m in ("normal", "isolated"))
    report.update(scope="3,00 • İzlek’in önceki çizgi koşullarında CPU karşılaştırması",
                  commit=COMMIT, unseen_json_sha256=RECORD, local_sha256=hashes,
                  control_values_checked=checks)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, allow_nan=False, ensure_ascii=False,
                                    separators=(",", ":")) + "\n")
    print("Denetlenen değer sayısı", checks, flush=True)


if __name__ == "__main__":
    main()
