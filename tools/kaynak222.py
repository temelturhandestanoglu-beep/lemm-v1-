"""Çevrimdışı, PID başına kaynak ve tamamlanmış sahiplik kayıtları. Toplama veya ağ erişimi yok."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
from statistics import median
import sys

IDS = "session pid role scenario resolution mode".split()
FIELDS = IDS + "t_ms cycle phase metric unit value owner generation allocation".split()
EVENTS = {"alloc", "alias", "free", "owner_end"}
TOKEN = re.compile(r"[A-Za-z0-9_.+-]{1,128}")
UNKNOWN = "ölçülemedi"
CLEAR = "bu koşullarda gözlenmedi"
RISK = "şüpheli"
LEAK = "doğrulandı"


def natural(value):
    if not value.isascii() or not value.isdecimal():
        raise ValueError("negatif, ondalıklı ya da eksik sayaç")
    if len(value) > 20 or int(value) >= 1 << 64:
        raise ValueError("sayaç uint64 sınırını aşıyor")
    return int(value)


def parse(paths):
    streams, events, units = defaultdict(list), defaultdict(list), {}
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDS:
                raise ValueError("CSV başlığı uyuşmuyor")
            n = 0
            for row in reader:
                n += 1
                if None in row or None in row.values():
                    raise ValueError("yarım CSV satırı")
                key = tuple(row[k] for k in IDS)
                if not natural(row["pid"]) or not all(map(TOKEN.fullmatch, (*key, row["metric"]))):
                    raise ValueError("geçersiz sayaç veya oturum")
                t, cycle, v = map(natural, (row["t_ms"], row["cycle"], row["value"]))
                phase, unit = row["phase"], row["unit"]
                if phase in EVENTS:
                    for field in ("allocation", "generation", "owner"):
                        if not TOKEN.fullmatch(row[field]):
                            raise ValueError("tahsis kimliği eksik")
                    if unit != "B":
                        raise ValueError("sahiplik kaydı bayt gerektirir")
                    events[key].append((t, phase, row["owner"], row["generation"],
                                        row["allocation"], row["metric"], v))
                else:
                    if phase not in ("warm", "sample", "settled") or unit not in ("B", "count"):
                        raise ValueError("bilinmeyen aşama veya birim")
                    if units.setdefault(key + (row["metric"],), unit) != unit:
                        raise ValueError("aynı seride sayaç birimi değişti")
                    data = streams[key + (row["metric"], unit)]
                    if data and (data[-1][0] >= t or cycle < data[-1][1] or
                                 (phase == "warm" and data[-1][2] != "warm")):
                        raise ValueError("tekrarlı ya da sırasız seri")
                    data.append((t, cycle, phase, v))
            if not n:
                raise ValueError("boş CSV")
    return streams, events


def ledger(key, rows):
    # 'allocation' names the underlying storage, not an API view, handle or suballocation.
    live, ended, lost, seen = {}, set(), [], set()
    peak = total = aliases = released = 0
    last = -1
    for t, op, owner, gen, allocation, kind, value in rows:
        who = owner, gen
        if t < last or who in ended:
            raise ValueError("sırasız veya kapalı nesle ait işlem")
        last = t
        if op == "alloc":
            if allocation in live:
                raise ValueError("çift tahsis")
            live[allocation] = (who, kind, value)
            seen.add(who)
            total += value
            peak = max(peak, total)
        elif op == "owner_end":
            # Contract: final owner has exited AND its device work has finished.
            if who not in seen or value or allocation != "-":
                raise ValueError("sahip veya kapanış özeti yanlış")
            ended.add(who)
            for ident, (holder, resource, size) in live.items():
                if holder == who:
                    lost.append(dict(owner=owner, generation=gen, allocation=ident, kind=resource, bytes=size))
        else:
            if allocation not in live:
                raise ValueError("eksik tahsis veya çift bırakma")
            holder, resource, size = live[allocation]
            if op == "alias":
                if holder != who or holder in ended or value:
                    raise ValueError("geçersiz paylaşım")
                aliases += 1
            else:
                if (who, kind, value) != (holder, resource, size):
                    raise ValueError("bırakma sahibi veya boyutu yanlış")
                del live[allocation]
                total -= size
                released += size
    state = LEAK if lost else UNKNOWN if live or ended != seen else CLEAR
    return dict(zip(IDS, key), metric="ownership", state=state, n=len(rows), live_count=len(live),
                peak_bytes=peak, released_bytes=released, remaining_bytes=total, aliases=aliases, lost=lost)


def selected(data):
    ready = [r for r in data if r[2] == "settled"]
    return ready or [r for r in data if r[2] == "sample"]


def measure(key, data, noise):
    rows = selected(data)
    info = dict(zip(IDS + ["metric", "unit"], key), state=UNKNOWN, n=len(rows),
                warm=sum(r[2] == "warm" for r in data), samples=len(data))
    if not rows:
        return info
    unit = key[-1]
    scale = 1048576 if unit == "B" else 1
    info["unit"] = "MiB" if unit == "B" else "count"
    vals = [r[3] / scale for r in rows]
    dt = rows[-1][0] - rows[0][0]
    cycles = rows[-1][1] - rows[0][1]
    first, last, peak = vals[0], vals[-1], max(vals)
    change = last - first
    # Two halves must both show an increase. A warm pool with a flat tail is not a leak.
    tol = max(1 / scale, noise / scale)
    info.update(phase=rows[0][2], start=first, peak=peak, end=last, released=peak-last,
                remaining=change, elapsed_ms=dt, cycles=cycles, noise=noise/scale,
                per_min=change*60000/dt if dt else None, per_cycle=change/cycles if cycles else None,
                threshold=tol)
    if len(vals) < 8 or dt <= 0:
        return info
    q = len(vals)//4
    a, b, c, d = (median(x) for x in (vals[:q], vals[q:2*q], vals[-2*q:-q], vals[-q:]))
    info["quartiles"] = [a, b, c, d]
    if b > a and d > c and c >= b:
        info["trend"] = "iki yarıda artış"
        info["state"] = RISK if d-a >= tol else UNKNOWN
    elif b < c < d and vals[-1] > vals[-q]:
        # A high initial pool can mask a persistent rise after the first quarter.
        info["trend"] = "geç artış"
        info["state"] = RISK if d-b >= tol else UNKNOWN
    elif rows[0][2] == "settled" and ((d <= a and d <= c) or max(vals[-2*q:])-min(vals[-2*q:]) <= noise/scale):
        info["state"] = CLEAR
    return info


def analyze(paths):
    streams, events = parse(paths)
    noise = defaultdict(int)
    for key, data in streams.items():
        _, _, role, scenario, resolution, mode, metric, unit = key
        if mode == "off":
            rows = selected(data)
            if len(rows) >= 8:
                vals = [r[3] for r in rows]
                ref = role, scenario, resolution, metric, unit, rows[0][2]
                noise[ref] = max(noise[ref], max(vals)-min(vals))
    report = []
    for key, data in streams.items():
        _, _, role, scenario, resolution, mode, metric, unit = key
        rows = selected(data)
        ref = role, scenario, resolution, metric, unit, rows[0][2] if rows else None
        known = mode != "off" and ref in noise
        item = measure(key, data, noise[ref] if known else 0)
        item.update(control=known)
        report.append(item)
    report += [ledger(k, v) for k, v in events.items()]
    for row in report:
        if row["state"] == RISK:
            row["sessions"] = len({r["session"] for r in report if r["state"] == RISK
                                   and all(r[k] == row[k] for k in ("role","scenario","resolution","mode","metric","unit"))})
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="+", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    report = analyze(args.csv)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "kaynak.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    table = ["# Kaynak ölçümü", "", "|Oturum|PID|Rol|Kip|Sayaç|Örnek|Sonuç|",
             "|---|---:|---|---|---|---:|---|"]
    for item in report:
        table.append("|{session}|{pid}|{role}|{mode}|{metric}|{n}|{state}|".format(**item))
    (args.out / "kaynak.md").write_text("\n".join(table)+"\n", encoding="utf8")
    if any(row["state"] in (RISK, LEAK) for row in report):
        return 1
    return 2 if not report or any(row["state"] == UNKNOWN for row in report) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, csv.Error) as err:
        sys.exit(f"Kayıt doğrulanamadı ({err}).")
