"""Yerel merkez tekrarlarını CI ile karşılaştırır. Sonuçları puanlamaya katmaz."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256

import replay

# İki ayrı koşu. Özetler metnin tamamını ve satır sırasını da korur.
FILES = {
    "base": ("9c1361cd440a18e1a537c367398f617ddaae69a344f854eb70db84b5075f0f09",
             "de84611ff5c2bb3ceaf796068b239d8beea4bb299e32675cbe8318a9eb2fdfe2"),
    "alt": ("3619452dd272216e71828d4fdee60378d7c0cf48a1eebed55ee705eb6b88df4a",
            "54e2912ad056a2a547f5ed71cf025a113f307339f4530a45b89c05cc88dc104f"),
}
# Yöntem sütunu ve ilk sayısal ölçüm. Sahne, hız ve maske kimliklerini sayma.
COLUMNS = {
    "IACTIVE": (1, 2), "KACTIVE": (1, 2), "IROW": (1, 3), "ICOLOR": (1, 3),
    **dict.fromkeys(("PROW", "KPART", "KPATH", "JPART", "JPATH"), (2, 3)),
    **dict.fromkeys(("KROW", "JROW", "AROW", "AAGE", "RROW"), (3, 4)),
}
LOCAL = replay.E / "local"


def read(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Kaydın özeti değişti: {path}")
    rows = raw.decode("utf-8").splitlines()
    assert len(rows) == 691
    return rows


def drift(net, ci, local):
    stats = {name: Counter() for name in ("V3", "shield", "solo", "union", "secant")}
    temporal = {"V3": [], "shield": []}
    for left, right in zip(ci, local, strict=True):
        a, b = left.split(), right.split()
        tag = a[0]
        if tag not in COLUMNS:
            assert left == right   # Başlıklar, kilitler, kare sayıları.
            continue
        method, start = COLUMNS[tag]
        assert a[:start] == b[:start] and len(a) == len(b)
        if tag == "KACTIVE":
            assert a.pop() == b.pop() == "observed"
        if tag == "KROW":
            assert a[-1] == b[-1]  # Aynı sahnenin korunmuş sürümü.
        name = a[method]
        s = stats[name]
        s["rows"] += 1
        s["fields"] += len(a) - start
        changes = sum(Decimal(x) != Decimal(y) for x, y in zip(a[start:], b[start:], strict=True))
        s["changed"] += changes
        s["different"] += bool(changes)
        if tag == "PROW" and name in temporal:
            temporal[name].append((abs(Decimal(b[5]) - Decimal(a[5])), a[1], a[5], b[5]))
    for name, values in temporal.items():
        s = stats[name]
        assert len(values) == 8 and s["different"] > 0
        peak, speed, before, after = max(values)
        print(net, name, f"satır {s['different']}/{s['rows']}, alan {s['changed']}/{s['fields']},",
              f"en büyük PROW temporal farkı {peak:f} (hız {speed}, CI {before}, yerel {after})")
    print(net, "tüm satırlarda fark", sum(s["different"] for s in stats.values()), "/ 691")


def check(net):
    file = f"centre-{net}.txt"
    ci = read(replay.E / file, FILES[net][0])
    local = read(LOCAL / file, FILES[net][1])
    accepted = replay.read("centre", net)
    try:
        replay.read("centre", net, LOCAL)
    except AssertionError as exc:
        if exc.args != (("centre", net, "V3", "prior control mismatch"),):
            raise
    else:
        raise ValueError(f"{net}: yerel V3 kabul edildi")
    # V3 önce reddedildiği için Shield karşılaştırmasına sıra gelmez.
    # İkinci negatif sınamada yalnızca tek bir Shield ölçüsünü bellekte değiştir.
    row, = (s.split() for s in local if s.startswith("PROW 0.125 shield "))
    sample = deepcopy(accepted)
    pan = sample[0][1]["shield"][net, .125]
    assert pan["temporal"] != float(row[5])
    pan["temporal"] = float(row[5])
    try:
        replay.compare(sample, net, ["V3", "shield"])
    except ValueError as exc:
        if exc.args != ((net, "shield", "control mismatch"),):
            raise
    else:
        raise ValueError(f"{net}: farklı Shield değeri kabul edildi")
    print(net, "CI geçti, yerel kayıt V3 kontrolünde reddedildi, ayrı Shield sınaması reddedildi.")
    drift(net, ci, local)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Doğrulama için Python -O kullanmayın")
    replay.records.variants["centre"] = tuple(replay.groups["centre"][1].split())
    for network in FILES:
        check(network)
