"""Çift deneylerini önceki dört denetimle salt okunur biçimde karşılaştır."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import lines
import blind
import echomodel
import recoverymodel
import pairmodel
import numpy as np

HERE = Path(__file__).resolve().parent
E = HERE / "evidence"
NAMES = ["V3", "shield", "bridge", "settle", "axispair", "crosspair", "localpair", "arcpair"]
FILES = {"pairs": "pairmodel.py", "echo": "echomodel.py", "recovery": "recoverymodel.py"}


def read(name):
    return json.loads((E / (name + ".json")).read_text())


def compare(current, prior, indices, path):
    """Ortak yöntemlerin her ölçüsünü kendi dizininden al."""
    if isinstance(prior, dict):
        assert current.keys() == prior.keys(), path
        return sum(compare(current[k], v, indices, f"{path}/{k}") for k,v in prior.items())
    if isinstance(prior, list):
        assert len(current) == len(NAMES) and len(prior) == 6, path
        for i,j in indices:
            assert current[i] == prior[j], (path, NAMES[i], current[i], prior[j])
        return len(indices)
    assert current == prior, (path, current, prior)
    return 1


def records():
    prior = read("blind-controls")
    assert prior["names"] == NAMES[:2] and prior["sha256"] == blind.sources()
    assert len(prior["cases"]) == 48
    controls = blind.sha(E / "blind-controls.json")
    data = {}
    for key, file in FILES.items():
        a, b = read(f"lines_{key}"), read(f"blind_{key}")
        assert a["names"] == b["names"]
        assert a["sha256"] == lines.provenance(HERE / file)
        assert b["sha256"] == prior["sha256"] and b["seed"] == prior["seed"]
        assert b["candidates"] == {file:blind.sha(HERE / file)}
        assert b["controls_sha256"] == controls and b["cases"].keys() == prior["cases"].keys()
        for label, row in b["cases"].items():
            blind.verify_control(prior, label, row)
        assert b["overall"] == blind.summary(b["cases"])
        assert set(b["groups"]) == set(blind.walls())
        for wall, stats in b["groups"].items():
            subset = {k:v for k,v in b["cases"].items() if k.startswith(wall + "/")}
            assert len(subset) == 16 and stats == blind.summary(subset)
        assert len(a["regions"]) == 12 and len(a["terrain"]) == 9
        assert set(a["groups"]) == {"normal", "isolated"}
        assert all(v["n"] == 192 for v in a["groups"].values())
        data[key] = a,b

    main, reveals = data["pairs"]
    assert main["names"] == NAMES
    for family, anchor in (("echo","bridge"), ("recovery","settle")):
        previous, other = data[family]
        shared = ["V3", "shield", anchor]
        indices = [(NAMES.index(k), previous["names"].index(k)) for k in shared]
        n = sum(compare(main[k], previous[k], indices, k) for k in ("groups","regions","terrain"))
        m = sum(compare(reveals[k], other[k], indices, k) for k in ("overall","groups"))
        for label, row in reveals["cases"].items():
            old = other["cases"][label]
            assert row["counts"] == old["counts"], label
            m += sum(compare(row[c], old[c], indices, label+"/"+c) for c in blind.CODES)
        print(f"{family} • çizgi ve çevre {n}, açılma {m} değer eşleşti", flush=True)
    return main, reveals


def replay(expected):
    # Çizgi kayıtları tek tek koşulları saklamaz. Aynı girdide özgün
    # Bridge ve Settle uygulamalarını her karede yeniden hesapla.
    d = lines.filament.load(lines.ROOT / "bagimsiz/directional.py")
    d.q = d.load(lines.ROOT / "koruma/quiet/quiet.py", "pairs_quiet")

    def batch(t):
        out = pairmodel.batch(t)
        assert list(out) == NAMES[2:]
        np.testing.assert_array_equal(out["bridge"], echomodel.batch(t)["bridge"])
        np.testing.assert_array_equal(out["settle"], recoverymodel.batch(t)["settle"])
        return {"shield": lines.axis.batch(t)["shield"], **out}

    d.batch = batch
    # lines.lines her koşulda V3 ve Shield ölçülerini Eksen kaydıyla sınar.
    groups, regions = lines.lines(d)
    terrain = lines.neighbourhoods(d)
    assert d.NAMES == expected["names"]
    assert groups == expected["groups"] and regions == expected["regions"]
    assert terrain == expected["terrain"]
    print("192 normal ve 192 yalıtılmış koşul, 9 çevre grubu yeniden doğrulandı.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Denetimler için Python -O kullanmayın")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records-only", action="store_true", help="Çizgileri yeniden çalıştırmadan kayıtları denetle.")
    args = p.parse_args()
    current, reveals = records()
    if not args.records_only:
        replay(current)
    normal = current["groups"]["normal"]["fp16_rgb8"]
    overall = reveals["overall"]["fp16_rgb8"]
    print("Yöntem • renk, boş, iz, değişim, tepe gerilemesi, yeni alan")
    for i, name in enumerate(NAMES):
        print(name, normal["hue"]["new_over1"][i], normal["empty"]["new_over1"][i],
              round(overall["trail"]["avg"][i],5), round(overall["fluct"]["avg"][i],5),
              overall["peak"]["worse"][i], overall["new_area"]["total"][i])
