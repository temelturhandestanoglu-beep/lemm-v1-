from pathlib import Path
from hashlib import sha256
from statistics import fmean
from math import isclose, isfinite
import gzip, json

root = Path("s32/next")
def check(ok, why):
    if not ok:
        raise ValueError(why)

raw = (root / "checksums.json").read_bytes()
check(sha256(raw).hexdigest() == "5a84f49ba0954dfbeeec9622e4867c443ad34f95d2880efff414c4569e4bf18e",
      "Bu kontrol ef297f92 anlık kopyasına aittir")
pins = json.loads(raw)

def read(path):
    b = (root / path).read_bytes()
    check(sha256(b).hexdigest() == pins[path], path)
    return b

def close(a, b):
    return isfinite(a) and isfinite(b) and isclose(a, b, rel_tol=1e-9, abs_tol=1e-11)

nets = ("r42", "r50", "r52")
sets = {}
for n in nets:
    tag = sha256(read("models/" + n + ".lnr")).hexdigest()
    d = json.loads(gzip.decompress(read("benefit/" + n + ".json.gz")))
    check(d["model"] == tag and d["regression_only"], n)
    sets[n] = d["sets"]

for mode in ("fp32", "srgb8"):
    ray = "ray2_" + mode
    light = "light32_" + mode
    for domain in (ray, light):
        family = sorted(sets["r42"][domain]["rows"])
        check(len(family) == 8, domain)
        keys = ("all", "moving", "static", "mat4", "mat5", "ghost2", "reverse2", "ghost3_6", "ghost7p")
        for n in nets:
            s = sets[n][domain]
            check(sorted(s["rows"]) == family, n)
            for k in keys:
                for label in ("X", "S32", "G32", "Y"):
                    nums = [s["rows"][f][label]["values"][k] for f in family]
                    m = fmean(nums)
                    check(close(m, s["summary"][label]["values"][k]["mean"]), (n, k, label))
                    if label != "Y":
                        for f, v in zip(family, nums):
                            check(close(v, sets["r42"][domain]["rows"][f][label]["values"][k]),
                                  ("ortak kontrol", n, f, k))
            if domain == ray:
                ratios = []
                for k in keys[:5]:
                    x, b, y = [s["summary"][l]["values"][k]["mean"] for l in ("X","S32","Y")]
                    check(x > b and close((x-y)/(x-b), s["paired"]["Y"][k]["K"]), (n, k))
                    ratios.append(round(100*(x-y)/(x-b), 3))
                print(domain, n, "K% genel hareket sabit metal taş", ratios)
            else:
                print(domain, n, "MAE iz2 ters2 iz3_6 iz7p",
                      [round(s["summary"]["Y"]["values"][k]["mean"], 8)
                       for k in ("all", "ghost2", "reverse2", "ghost3_6", "ghost7p")])
    rows = {n: sets[n][ray]["rows"] for n in nets}
    best, ref, bad = [], [], []
    for f in sorted(rows["r42"]):
        v = min(rows[n][f]["Y"]["values"]["mat5"] for n in nets)
        b = rows["r42"][f]["S32"]["values"]["mat5"]
        best.append(v)
        ref.append(b)
        if v - b > 0.001:
            bad.append(f)
    print(ray, "taş aile başına en düşük hata / S32", fmean(best), fmean(ref), bad)
    check(len(bad) == 5 and fmean(best) > fmean(ref), mode)

group = ("r42", "r49", "r51", "r52")
for path in ("light52game/lightgame.json", "force52/forced.json"):
    d = json.loads(read(path))
    frames = d["rows"]
    check(d["live"] == "r52" and len(frames) == 9, path)
    check(len({(r["level"], r["play"]) for r in frames}) == 9, path)
    for r in frames:
        c = r["checks"]
        check(c["valid"] and c["observer_equal"] and c["r52_rgb8_max"] <= 1, path)
        check(all(c["meters"][n][1] == 0 for n in group), "karışım")
        for mode in ("fp32", "rgb8"):
            check(len({c[mode][n] for n in group}) == 1, (mode, r["play"]))
    print(path, "ortak film ve eşit CPU çıktısı", len(frames))
    if path.startswith("force52/"):
        m = [r["metrics"] for r in frames]
        check(all(v["r52_one_T"] > v["r52_cpu_T"] for v in m), "zorlanmış kol")
        print("normal / zorlanmış CPU", *(fmean(v[k] for v in m) for k in ("r52_cpu_T","r52_one_T")))
print("Yalnız arşiv tutarlılığı doğrulandı. Yeni aday, oyun, GPU ve Silver kabulü verilmedi.")
