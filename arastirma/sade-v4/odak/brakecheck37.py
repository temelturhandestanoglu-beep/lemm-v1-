"""Sabit Harbor fren bankası ve aynı merkezlerde doğrudan V3 denetimi."""
from types import FunctionType

import numpy as np

import brakecheck34 as b
from audit26 import save

R, require = b.H.R, b.require
OUT = b.E / "ballast37brake.json"
PINS = {
    "brakecheck34.py": "87a0e5a10bb15127fb6b452046a5739da3a4ddb32382cf2c3556155e66fe93be",
    "brakecheck35.py": "9a0cf0b3daceb187dac5fba48ad6aa84922fe59d2051beaaf20fd8a3ce38b6a5",
    "evidence/mast35brake.json": "4c3004850f922e702187087d01dcce0fa856d4dea7a31c393ff2afcca6193ca9",
    "evidence/harbor36a_record.json": "0983fadc4d73001037dfa64a2ca8b833fe35b9708137a89b3ee0b1b067953fde",
    "evidence/harbor36a_score.json": "13d7fbaf8b7388cf958c30bc784db90c7a5d2982d53234ea1b7bc5701648f67e",
    "evidence/harbor37a_record.json": "513a074139e401e0384825dc1c9d7b2509eaaf929f0a7bd764e568f7d6134098",
    "evidence/harbor37a_score.json": "54d244e7b9624ac0aa9ec64a4785ad76926e3b1ed409674c09199dcf206ae304",
}
EXTRA = {"35a": ("mast", "davit", "cleat"), "36a": ("spar", "yard", "jib"),
         "37a": ("ballast", "fender", "mooring")}
NEW = EXTRA["36a"] + EXTRA["37a"]
FOCUS = ("spar", *EXTRA["37a"])
PHASES = ("braking", "dark_same")


def previous(value):
    """35'teki tam belgeyi geri kurarken yöntem sırasından bağımsız eşliği doğrula."""
    if isinstance(value, list):
        return [previous(v) for v in value]
    if not isinstance(value, dict):
        return value
    if "mast" in value:
        require(set(NEW) <= value.keys() and value["mast"] == value["spar"], "Mast / Spar ölçüleri")
        value = {k: v for k, v in value.items() if k not in NEW}
    return {k: previous(v) for k, v in value.items()}


def compare(pair, ref, g):
    """Kazanç ve tepe farkını Heddle yerine doğrudan V3 ile aynı adımda ölç."""
    cols, changed = b.columns(pair, ref, ref)
    colour = b.signals(pair)["colour"]
    result = {}
    for phase, mask in zip(PHASES, (g["brake"], g["brake"] & g["dark"] & g["same"]), strict=True):
        counts = b.reduce(cols, changed, mask)
        counts["delta"] = counts["loss"] - counts["gain"]
        result[phase] = dict(counts=counts, peaks=b.worst(g, cols, mask, colour))
    return result


def analyse(data, g, old):
    require(np.array_equal(data["mast"], data["spar"]), "Mast / Spar baytları")
    row = b.analyse(data, g, old)
    row["vs_v3"] = {name: compare(data[name], data["V3"], g) for name in FOCUS}
    for name, item in row["vs_v3"].items():
        for phase, values in item.items():
            z = row["groups"][phase]
            q = values["counts"]
            require(q["delta"] == z[name]["energy"] - z["V3"]["energy"], "V3 enerji")
            for key in ("energy", "n", "also_clean", *(s + "_jump" for s in b.SIDES)):
                require(q[key] == z[name][key], (name, phase, key))
    return row


def check(doc, prior):
    for tag, names in EXTRA.items():
        require(doc["source"][tag]["live"] == ["V3", *names], tag + " sırası")
    base = dict(doc, source={k: v for k, v in doc["source"].items() if k not in ("36a", "37a")})
    base["records"] = {k: {key: val for key, val in v.items() if key != "vs_v3"}
                       for k, v in doc["records"].items()}
    base["extension"] = PINS["brakecheck35.py"]
    require(previous(base) == prior, "mast35brake tam kayıt")


def report(root=b.ROOT):
    for source, pin in PINS.items():
        R.verify(b.D / source, pin)
    prior = R.read(b.E / "mast35brake.json")
    bank = FunctionType(b.bank.__code__, dict(vars(b), KEEP={**b.KEEP, **EXTRA}))
    collect = FunctionType(b.collect.__code__, dict(vars(b), bank=bank, analyse=analyse))
    doc = collect(("33a", "34a"), root, None)
    check(doc, prior)
    doc.update(extension=R.digest(b.D / "brakecheck37.py"), lineage=PINS)
    return doc


if __name__ == "__main__":
    result = report()
    save(OUT, result)
    for phase in PHASES:
        z = result["totals"]["all"][phase]
        for name in ("V3", *FOCUS):
            a = z[name]
            print(phase, name, a["energy"], a["energy"] - z["V3"]["energy"],
                  a["scene_jump"], a["also_clean"], a["control_jump"], a["paired_jump"])
