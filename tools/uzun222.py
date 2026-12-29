"""İki ayrı uzun222.cpp koşusunu çevrimdışı karşılaştır. Girdi yalnız READY … PASS kesitidir."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import runpy
from statistics import median
import sys

resource = runpy.run_path(str(Path(__file__).with_name("kaynak222.py")))
PREFIX = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z ")
WARM_MS = 120000
COUNTERS = ("private", "handles", "threads")


def fields(line, pattern):
    match = re.fullmatch(pattern, line, re.ASCII)
    if not match:
        raise ValueError("Beklenmeyen ya da yarım kayıt")
    return tuple(map(resource["natural"], match.groups()))


def read(path, load):
    data = path.read_bytes()
    enc = "utf-16" if data.startswith((b'\xff\xfe', b'\xfe\xff')) else "utf-8-sig"
    lines = [PREFIX.sub("", line).strip() for line in data.decode(enc).splitlines() if line.strip()]
    if len(lines) < 3:
        raise ValueError("Eksik oturum")
    pid, init, duration = fields(lines[0], r"READY pid=(\d+) init_ms=(\d+) duration=(\d+)")
    elapsed, frames, aba = fields(lines[-1], r"PASS elapsed_ms=(\d+) frames=(\d+) ABA=(\d+)")
    var = load == "variable"
    period = 7500 if var else 10000
    if not 0 < pid < 1 << 32 or duration != (1800000 if var else 7200000) or elapsed < duration:
        raise ValueError("PID, yük veya hedef süre uyuşmuyor")
    if (var and aba < 100) or (not var and aba):
        raise ValueError("A→B→A sayısı yetersiz veya yanlış")
    # Errors() may print non-hook errors after the last snapshot. Never publish their paths.
    logs = 0
    while len(lines) > 2 and lines[-2].startswith("log: "):
        logs += 1
        del lines[-2]
    rows = [fields(line, r"SAMPLE (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)") for line in lines[1:-1]]
    if len(rows) < 10 or (var and len(rows) != 2*aba+1):
        raise ValueError("Örnek sayısı yetersiz veya A→B→A ile tutarsız")
    previous_t = previous_frames = max_gap = 0
    for i, (t, frame, step, width, ram, handles, threads) in enumerate(rows):
        if step != (i if var else 0) or width != (2560 if step % 2 else 1920):
            raise ValueError("Yüzey sırası veya boyutu yanlış")
        if not previous_frames < frame < 1 << 32 or not min(ram, handles, threads):
            raise ValueError("Kare ilerlemiyor veya sayaç eksik")
        gap = t - previous_t
        # The final sample follows one new frame and can share a GetTickCount64 tick.
        if i < len(rows)-1 and gap < period:
            raise ValueError("Tekrarlı veya sırasız zaman")
        if i == len(rows)-1 and not (previous_t <= elapsed <= t and frame == frames):
            raise ValueError("Son kare veya saat uyuşmuyor")
        max_gap = max(max_gap, gap)
        previous_t, previous_frames = t, frame
    return dict(pid=pid, init_ms=init, elapsed_ms=elapsed, frames=frames, aba=aba, n=len(rows), exit_code=0,
                max_gap_ms=max_gap, long_gap=max_gap>=2*period, diagnostic_lines=logs,
                sha256=hashlib.sha256(data).hexdigest()), rows


def summarize(mode, meta, rows, controls, load, width, idx):
    # Keep the last, immediately drained A frame separate from the regular A/B dwell points.
    data = [r for r in rows[:-1] if r[3] == width]
    active = [r for r in data if r[0] >= WARM_MS]
    if len(active) < 8:
        raise ValueError("Isınma sonrasında eşdeğer örnek eksik")
    unit = "B" if not idx else "count"
    scale = (1 << 20) if not idx else 1
    k = idx + 4
    ref = [r[k] for r in controls[:-1] if r[3] == width and r[0] >= WARM_MS]
    key = (meta["sha256"][:16], str(meta["pid"]), "warp", load, str(width), mode, COUNTERS[idx], unit)
    series = [(r[0], r[2]//2, "warm" if r[0]<WARM_MS else "settled", r[k]) for r in data]
    item = resource["measure"](key, series, max(ref)-min(ref) if mode=="installed" else 0)
    # Median pairwise slope on regular, equal-resolution checkpoints. No fabricated time interpolation.
    slope = median((b[k]-a[k])/(b[0]-a[0]) for i, a in enumerate(active) for b in active[i+1:])
    warm = [r[k]/scale for r in data if r[0]<WARM_MS]
    item.update(first_ms=active[0][0], last_ms=active[-1][0], first_recorded=data[0][k]/scale,
                warm_end=warm[-1] if warm else None,
                warm_peak=max(warm, default=None),
                whole_peak=max(r[k]/scale for r in rows if r[3]==width),
                final_a=rows[-1][k]/scale if width==1920 else None,
                min_value=min(r[k]/scale for r in active), control_min=min(ref)/scale,
                control_max=max(ref)/scale, control_span=(max(ref)-min(ref))/scale,
                control_delta=(ref[-1]-ref[0])/scale, trend_per_min=slope*60000/scale)
    return item


def compare(load, off, installed, out):
    meta, rows = {}, {}
    for mode, path in (("off", off), ("installed", installed)):
        meta[mode], rows[mode] = read(path, load)
    if rows["off"] == rows["installed"]:
        raise ValueError("Aynı ölçüm iki kez verilmiş")
    measures = [summarize(mode, meta[mode], rows[mode], rows["off"], load, width, k)
                for mode in meta for width in ([1920, 2560] if load=="variable" else [1920])
                for k in range(len(COUNTERS))]
    suspect = any(row["state"] == resource["RISK"] for row in measures)
    pending = (any(row["state"] == resource["UNKNOWN"] for row in measures) or
               any(m["diagnostic_lines"] or m["long_gap"] for m in meta.values()))
    status = 1 if suspect else 2 if pending else 0
    report = dict(load=load, warm_ms=WARM_MS, runs=meta, metrics=measures, status=status,
                  scope="WARP süreç sayaçları. Komut satırındaki kip ve çıkışlar harici iş kanıtı gerektirir.")
    out.mkdir(parents=True, exist_ok=False)
    (out / "uzun.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    with (out / "uzun-ozet.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in measures for k in row)))
        writer.writeheader()
        writer.writerows(measures)
    with (out / "uzun.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("load mode pid phase t_ms frames step width private_B handles threads".split())
        for mode, samples in rows.items():
            for i, row in enumerate(samples):
                phase = "final" if i == len(samples)-1 else "warm" if row[0]<WARM_MS else "settled"
                writer.writerow([load, mode, meta[mode]["pid"], phase, *row])
    return status


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--load", required=True, choices=("steady","variable"))
    for mode in ("off", "installed"):
        ap.add_argument("--"+mode, required=True, type=Path)
        ap.add_argument("--"+mode+"-exit", required=True, type=int)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    if args.off_exit or args.installed_exit:
        raise ValueError("İki sürecin de normal çıkışı gerekli")
    return compare(args.load, args.off, args.installed, args.out)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as err:
        print(f"Uzun koşu kanıtı doğrulanamadı ({err})", file=sys.stderr)
        sys.exit(3)
