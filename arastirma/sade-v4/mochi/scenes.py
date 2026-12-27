"""Arşivdeki S0 ve S1'in doğrulanabilen ilk üçer dizisini üretir."""
import argparse
from contextlib import redirect_stdout
import hashlib
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import numpy as np

ARCHIVE = "a6137128610d755a4e1cf4bc10827eaf0eaf1ce1"
REF = Path(__file__).resolve().parent / "reference" / "sinav"
PINS = {
    "diziler.py": "449382d5c2e05fe5bab9dd267a439add6495154da128fc0790abb825a52a2dae",
    "kaynaklar.json": "5903e6e3483165151463b209c32d7de2c0f311bc8f3d2eb2112970054e5c9531",
    "karma.json": "4142f49755d3bf466f3453f1b4b25b06154431ab1d8f2085e9c9cfe5d2c787cc",
}
SETS = ("S0", "S1")
NAMES = ("witcher3", "satranc", "kar")
SOURCES = (*NAMES, "alien")
SHAPE = (len(NAMES), 10, 384, 640)


def sha(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Eksik veya bağlı dosya: {path.name}")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sources(folder):
    for name, pin in PINS.items():
        if sha(REF / name) != pin:
            raise ValueError(f"Arşiv dosyası değişti: {name}")
    catalog = read(REF / "kaynaklar.json")
    if (folder / catalog["waw_renk"]["dosya"]).exists():
        raise ValueError("Dört dosyalı özel kaynak dizini bekleniyor")
    result = {}
    for key in SOURCES:
        filename = catalog[key]["dosya"]
        result[filename] = sha(folder / filename)
        if result[filename] != catalog[key]["sha256"]:
            raise ValueError(f"Kaynak özeti hatalı: {key}")
    return result


def validate(group, names, x, mv, pins):
    if tuple(names) != NAMES or group not in SETS:
        raise ValueError("Dizi sırası veya küme hatalı")
    if x.dtype != np.dtype("u1") or x.shape != SHAPE + (3,):
        raise ValueError("RGB8 biçimi hatalı")
    if mv.dtype != np.dtype("<f2") or mv.shape != SHAPE + (2,):
        raise ValueError("RG16F biçimi hatalı")
    result = {}
    for i, key in enumerate(NAMES):
        result[key] = {
            k: hashlib.sha256(v[i].tobytes(order="C")).hexdigest()
            for k, v in (("x", x), ("mv", mv))
        }
        if result[key] != pins[group][key]:
            raise ValueError(f"Arşivle bayt farkı: {group}/{key}")
    return result


def load(path, group, pins):
    with np.load(path, allow_pickle=False) as z:
        if sorted(z.files) != ["ad", "mv", "x"]:
            raise ValueError("NPZ alanları değişti")
        return validate(group, z["ad"], z["x"], z["mv"], pins)


def report(folder, inputs, pins):
    records = {}
    for key in SETS:
        path = folder / f"{key}.npz"
        records[key] = {"sha256": sha(path), "scenes": load(path, key, pins)}
    return {"archive": ARCHIVE, "reference": PINS, "sources": inputs,
            "excluded": ["alien", "waw_renk"], "series": records}


def verify(source, output):
    inputs = sources(source)
    data = report(output, inputs, read(REF / "karma.json"))
    if read(output / "scenes.json") != data:
        raise ValueError("Sahne kaydı uyuşmuyor")
    return data


def build(source, output):
    inputs = sources(source)
    pins = read(REF / "karma.json")
    if output.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise ValueError("Çıktı depo dışında olmalı")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("Boş çıktı dizini bekleniyor")
    # Arşiv kodu değişmez. Uyarıları koru, makine kaydını stdout'a ayır.
    generator = runpy.run_path(str(REF / "diziler.py"))
    with TemporaryDirectory(dir=output) as temp:
        stage = Path(temp)
        for group in SETS:
            with redirect_stdout(sys.stderr):
                names, x, mv = generator["uret"](group, source)
            if tuple(names) != SOURCES:
                raise ValueError("Beklenmeyen kaynak sırası")
            n = len(NAMES)
            validate(group, names[:n], x[:n], mv[:n], pins)
            np.savez_compressed(stage / f"{group}.npz", ad=np.array(names[:n]), x=x[:n], mv=mv[:n])
            del x, mv
        data = report(stage, inputs, pins)
        (stage / "scenes.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                                           encoding="utf-8")
        for name in ("S0.npz", "S1.npz", "scenes.json"):
            (stage / name).rename(output / name)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true", help="Üretmeden yeniden denetle")
    args = parser.parse_args()
    run = verify if args.verify else build
    print(json.dumps(run(args.source, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
