#!/usr/bin/env python3
"""Local Lemmylevni log history. Inputs are read-only. Only --db enables local SQLite storage."""
import argparse
from collections import Counter, defaultdict, deque
from bisect import bisect_left
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import runpy
import sqlite3
import statistics
import sys
import time

APP_ID = 0x4C323137
DAY = 86_400_000_000
STAMP = re.compile(r"^\[?(\d\d):(\d\d):(\d\d)\.(\d{1,6})(?=\]| )")
STREAMS = {"XeFG-input", "NR-SR-call", "NR-present-call", "NR-dispatch-call"}
PAIR = re.compile(r"\b([a-zA-Z0-9_]+)=(\S+)")
BUILD = re.compile(r"\bOptiScaler v\S*lemmylevni-(\d{1,3}(?:\.\d{1,3}){2,3}(?:-dev)?) \(([0-9a-f]{7,40})\)", re.I)


def fingerprint(*parts):
    # Local grouping only. Never copy free-form fields from a game or driver into the history.
    raw = json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()[:32]


def records(path):
    with path.open("rb") as src:
        while data := src.readline(65537):
            if len(data) > 65536:
                raise ValueError("Oversized record")
            if data.endswith(b"\n"):  # A running process may still be writing the last line.
                yield data.decode("utf-8-sig", errors="replace").rstrip("\r\n")


def stamp(s):
    m = STAMP.match(s)
    if not m:
        return None
    h, mm, sec = map(int, m.groups()[:3])
    if h > 23 or mm > 59 or sec > 59:
        return None
    return ((h * 60 + mm) * 60 + sec) * 1_000_000 + int(m[4].ljust(6, "0"))


def opti_session(path, index):
    sessions = deque(maxlen=index)
    for line in records(path):
        if "OptiScaler v" in line and line.endswith(" loaded") and STAMP.match(line):
            sessions.append([])
        if sessions:
            sessions[-1].append(line)
    if len(sessions) != index or not BUILD.search(sessions[0][0]):
        raise ValueError("Missing Lemmylevni build header")
    return sessions[0]


def match_one(lines, pattern):
    for s in lines:
        if m := re.search(pattern, s):
            return m[1].strip()
    return ""


def local_path(s):
    if not s or s.replace("\\", "/").startswith("//") or "://" in s:
        raise argparse.ArgumentTypeError("Local files only")
    p = Path(s)
    if p.is_symlink() or (p.exists() and not p.is_file()):
        raise argparse.ArgumentTypeError("Expected a regular file")
    return p


def number(kv, key):
    value = kv[key]
    if not re.fullmatch(r"[0-9]{1,19}", value):
        raise ValueError(key)
    return int(value)


def read_mochi(path, lines):
    # Old runs can cover the exact same wall-clock range. Match a process boundary, not arbitrary lines by time.
    starts = [(stamp(s), s.split("runtime directory=", 1)[1].casefold().rstrip("\\/"))
              for s in lines if "EnsureSession mochizuki: runtime directory=" in s and stamp(s) is not None]
    # ConfigureAco runs once when enabled. When it is off the first Vulkan
    # adapter and the model directory together identify a candidate instead.
    anchor = re.compile(r"\[mochizuki\] ACO(?:: the network .*? from |: no .*?; | asked for, but )"
                        r"(.+?)[\\/]dlssnr-amd[\\/]aco(?:-gfx103x|-gfx11)?(?:$|, | has no )", re.I)
    weights = re.compile(r"unpacking weights from (.+)[\\/]dlssnr-amd[\\/]model$", re.I)
    selected, matches, roots = None, [], set()
    for s in records(path):
        m = anchor.search(s)
        if m or (selected is None and "Vulkan device 0 on the adapter:" in s):
            t = stamp(s)
            roots = {root for a, root in starts if t is not None and
                     min((t - a) % DAY, (a - t) % DAY) <= 2_000_000}
            selected = []
        if selected is not None:
            selected.append(s)
            source = m or weights.search(s)
            if roots and source and source[1].casefold() in roots:
                matches.append(selected)
                roots.clear()
        if "process exit: session ended" in s:
            selected = None
    if len(matches) != 1:
        return {"unmatched": True}, None
    rows = matches[0]
    drivers = {m[1] for s in rows if (m := re.search(r"Vulkan device \d+ on the adapter: (.+, driver .+), Vulkan ", s))}
    hardware = fingerprint(drivers.pop()) if len(drivers) == 1 else None
    shapes, modes, mem, allocations, formats, hits, cache = set(), set(), [], [], [], [], {}
    for row in rows:
        if m := re.search(r"network ready at (\d{1,5}x\d{1,5})", row):
            shapes.add(m[1])
        if m := re.search(r"Frame Reuse mode (\d+), cadence (\d+)", row):
            modes.add((int(m[1]), int(m[2])))
        if m := re.search(r"memory timing: frame allocation (\d{1,8}\.\d+) ms", row):
            allocations.append(float(m[1]))
        if m := re.search(r"(\d+) MB available \(this process uses (\d+) MB of a (\d+) MB budget", row):
            mem.append(tuple(map(int, m.groups())))
        if m := re.search(r"frame buffers .*?colour allocation \d+x\d+ DXGI (\d+)", row):
            formats.append(int(m[1]))
        if m := re.search(r"float buffer reuse .*? hit (\d+)", row):
            hits.append(int(m[1]))
        if "session end: float cache " in row:
            fields = dict(PAIR.findall(row))
            cache = {k: number(fields, k) for k in ("adaptive", "hits", "misses", "stores", "evictions",
                     "pressure_evictions", "expired", "size_rejects", "cold_rejects", "checks", "low", "unknown",
                     "peak_bytes", "resident_bytes") if k in fields}
    return {"networks": sorted(shapes), "reuse_modes": sorted(modes), "cache": cache,
            "hits_min": max(hits + [cache.get("hits", 0)]),
            "format_changes": sum(a != b for a, b in zip(formats, formats[1:])),
            "sampled_allocation_peak_ms": max(allocations, default=None),
            "sampled_available_min_mb": min((x[0] for x in mem), default=None),
            "sampled_usage_peak_mb": max((x[1] for x in mem), default=None)}, hardware


def read_dx9(host, transfer, lines, start, duration):
    pids = match_one(lines, r"(currentPid:\d+ targetPid:\d+)")
    if not pids:
        return {"unmatched": True}
    host_pid, game_pid = re.findall(r"\d+", pids)
    selected, matches = None, []
    for s in records(host):
        if m := re.search(r"host (\d+) for game (\d+), OptiScaler.dll loaded", s):
            t, selected = stamp(s), None
            if t is not None and (t - start) % DAY < 5_000_000 and m.groups() == (host_pid, game_pid):
                selected = {}
                matches.append(selected)
        if selected is not None and (m := re.search(
                r"frame (\d+) presented \((\d+) so far\) at interval (\d+), Present 00000000, menu ([01]), frame generation ([01])", s)):
            t = stamp(s)
            if t is not None and m[1] == m[2]:
                selected[(t - start) % DAY] = tuple(map(int, m.groups()[1:]))
    if len(matches) != 1 or not matches[0]:
        return {"unmatched": True}
    samples = matches[0]
    times = sorted(samples)
    # Filter both endpoints and all observed switches. The host clock has millisecond precision.
    switches = sorted((stamp(s) - start) % DAY for s in lines if STAMP.match(s) and stamp(s) is not None
                      and (change := changes(s)) and change[0] in ("nr", "menu", "fg", "x"))
    rates = defaultdict(list)
    for a, b in zip(times, times[1:]):
        i = bisect_left(switches, a - 1000)
        before, after = samples[a], samples[b]
        if (before[1:] != after[1:] or before[2] or after[0] - before[0] != 600 or b > duration
                or (i < len(switches) and switches[i] <= b + 1000)):
            continue
        rates[f"interval={before[1]},fg={before[3]}"].append(600_000_000 / (b - a))
    costs, rows, seen = defaultdict(Counter), Counter(), set()
    for s in records(transfer):
        m = re.search(r"DX9Transfer216 (proxy|host) game=(\d+) (\d{1,5}x\d{1,5}) n=(\d+) invalid=(\d+) dropped=(\d+)", s)
        t = stamp(s)
        if not m or t is None or m[2] != game_pid:
            continue
        role, size, n = m[1], m[3], int(m[4])
        if not n or (t - start) % DAY > times[-1] + 2_000_000:
            continue
        if (role, t) in seen:
            return {"ambiguous": True}
        seen.add((role, t))
        fields = {k: (int(avg), int(peak), int(slow)) for k, avg, peak, slow in
                  re.findall(r"\b(read|copy|lock|submit)_us=(\d+)/(\d+)/(\d+)", s)}
        if set(fields) != ({"read", "copy", "lock"} if role == "proxy" else {"submit"}):
            continue
        c = costs[role]
        c["n"] += n
        rows[size] += n if role == "proxy" else 0
        for k, (avg, peak, slow) in fields.items():
            c[k + "_us"] += avg * n
            c[k + "_peak_us"] = max(c[k + "_peak_us"], peak)
            c[k + "_over1ms"] += slow
        for k, v in (("invalid", m[5]), ("dropped", m[6])):
            c[k] = max(c[k], int(v))
    for c in costs.values():
        if c["n"] > matches[0][times[-1]][0]:
            return {"ambiguous": True}
        for k in ("lock_us", "copy_us", "read_us", "submit_us"):
            if k in c:
                c[k] = round(c[k] / c["n"], 2)
    return {**costs, "proxy_sizes": dict(rows), "host_samples": len(times),
            "host_fps": {k: {"windows": len(v), "median": round(statistics.median(v), 3)} for k, v in rates.items()}}


def changes(s):
    if m := re.search(r"(?:DlssNr.Enabled: |NR switch: source=shortcut enabled=)(true|false)", s):
        return "nr", "on" if m[1] == "true" else "off"
    if m := re.search(r"XeFG_Dx12::\w+ SetEnabled: (true|false), result: XEFG_SWAPCHAIN_RESULT_SUCCESS", s):
        return "fg", "on" if m[1] == "true" else "off"
    if m := re.search(r"Interpolation count changed -?\d+ -> (\d{1,2})", s):
        return "x", str(int(m[1]) + 1)
    if m := re.search(r"menu visibility changed [01] -> ([01])", s):
        return "menu", m[1]
    if "SendControls mochizuki:" in s or "settings change: input" in s:
        return "settings", "sent"
    return None


def update_window(kv, at, changed, state, output, last):
    stream = kv["series"]
    n, gaps, peak, lost = (number(kv, k) for k in ("n", "over50ms", "gap_us", "dropped_total"))
    obs = {k: number(kv, k) for k in ("joined", "gpu_samples") if k in kv}
    if stream not in STREAMS or n == 0 or max(gaps, *obs.values(), 0) > n or bool(gaps) != (peak > 50000):
        raise ValueError("Frame series")
    v = output["series"].setdefault(stream, {"windows": 0, "intervals": 0, "over50": 0,
            "after_startup_over50": 0, "peak_us": 0, "phases": {}, "steady_modes": {}})
    # 213 timestamps belong to Poll(), not to an individual source frame. Reserve a margin on both sides.
    if stream not in last:
        phase = "startup"
    elif at - last[stream] > 32_000_000 or at <= last[stream]:
        phase = "delayed"
    elif changed >= last[stream] - 2_000_000:
        phase = "transition"
    elif state["menu"] == "1":
        phase = "menu"
    else:
        phase = "steady"
    last[stream] = at
    output["dropped"] = max(output["dropped"], lost)
    v["peak_us"] = max(v["peak_us"], peak)
    v["after_startup_over50"] += gaps if phase != "startup" else 0
    group = [v, v["phases"].setdefault(phase, Counter())]
    if phase == "steady":
        mode = "nr_req={nr},fg={fg},x={x}".format_map(state)
        group.append(v["steady_modes"].setdefault(mode, Counter()))
    for c in group:
        c["windows"] += 1
        c["intervals"] += n
        c["over50"] += gaps
        for k, value in obs.items():
            c[k] = c.get(k, 0) + value


def update_hitch(kv, out, seen):
    stream, phase = kv["series"], kv["phase"]
    epoch, begin, end, gap, drops, lost = (number(kv, k) for k in ("epoch", "start_us", "end_us", "gap_us",
                                                                   "dropped_total", "lost_events"))
    if stream not in STREAMS or phase not in ("startup", "active") or end - begin != gap or gap <= 50000:
        raise ValueError("Hitch")
    out["dropped"], out["lost_events"] = max(out["dropped"], drops), max(out["lost_events"], lost)
    key = stream, epoch, end
    if key in seen:
        return False
    costs = {k: number(kv, k + "_us") for k in ("prev_nr", "prev_gpu_slot", "prev_submit_offset",
             "nr", "wait", "lock", "alloc", "model", "record", "gpu_slot", "xefg_submit_offset")
             if k + "_us" in kv}
    seen.add(key)
    record = out["events"].setdefault(stream, Counter())
    record[phase] += 1
    record["peak_us"] = max(record["peak_us"], gap)
    for stage, cost in costs.items():
        record[stage + "_peak_us"] = max(record[stage + "_peak_us"], cost)
    return True


def read_opti(lines, out):
    start = stamp(lines[0])
    if start is None:
        raise ValueError("Missing time")
    last, seen, fps, sizes = {}, set(), defaultdict(list), set()
    trace = []
    state = {"nr": "?", "fg": "?", "x": "?", "menu": "?"}
    latest = changed = total = n = peak = slow = 0
    for s in lines:
        t = stamp(s)
        if t is None:
            continue
        at = (t - start) % DAY
        latest = max(latest, at)
        if change := changes(s):
            state[change[0]] = change[1]
            changed = at
        if m := re.search(r"Render Resolution: (\d{1,5}x\d{1,5}), Display Resolution (\d{1,5}x\d{1,5})", s):
            sizes.add(m.groups())
        if m := re.search(r"XeFG pacing: (\d{1,2})X, real frame [\d.]+ ms \((\d{1,5}(?:\.\d{1,3})?) fps\)", s):
            fps[m[1]].append(float(m[2]))
        if "NR perf per thread" in s and (m := re.search(r" gpu=(\d+)/(\d+)/(\d+)/(\d+)", s)):
            count, avg, mx, sl = map(int, m.groups())
            if sl <= count and avg <= mx:
                total, n, peak, slow = total + count * avg, n + count, max(peak, mx), slow + sl
            else:
                out["invalid"] += 1
        try:
            if "LemmyCreate217 " in s:
                trace.append(s)
            elif "LemmyFrame213 " in s:
                update_window(dict(PAIR.findall(s)), at, changed, state, out, last)
            elif "LemmyHitch217 " in s:
                if update_hitch(dict(PAIR.findall(s)), out, seen):
                    trace.append(s)
        except (KeyError, ValueError):
            out["invalid"] += 1
    for stream, at in last.items():
        out["series"][stream]["since_last_summary_ms"] = (latest - at) // 1000
    out["duration_ms"] = latest // 1000
    out["gpu"] = {"n": n, "mean_us": round(total / n, 2) if n else None, "peak_us": peak, "slow": slow}
    out["resolutions"] = sorted(sizes)
    out["source_fps"] = {x: {"reports": len(v), "median": statistics.median(v)} for x, v in fps.items()}
    return start, trace


def summarize(args):
    lines = opti_session(args.opti, args.from_end)
    build = BUILD.search(lines[0])
    folder = match_one(lines, r"Setting DllPath to (.+)").casefold()
    exe = match_one(lines, r"CheckQuirks Game's Exe: (.+)").casefold()
    version = match_one(lines, r"CheckQuirks Game Version: (.+)")
    engine = match_one(lines, r"CheckQuirks Game Engine: (Unreal|Unity|Other)\b")
    if not folder or not exe:
        raise ValueError("Incomplete game identity")
    host = exe == "optiscalerdx9host.exe"
    api = "x86-host" if host else "DX12" if any("hkD3D12CreateDevice Adapter Desc" in s for s in lines) else "unknown"
    game = fingerprint(folder, exe)
    out = {"schema": 217, "game": game, "session": fingerprint(game, version, lines[0]),
           "game_version_known": bool(version),
           "engine": engine or "unknown", "api": api, "version": build[1], "build": build[2].lower(),
           "series": {}, "events": {}, "invalid": 0, "dropped": 0, "lost_events": 0}
    start, trace = read_opti(lines, out)
    mochi, hardware = read_mochi(args.mochi, lines) if args.mochi else ({}, None)
    out["mochi"] = mochi
    if args.host:
        if not host:
            raise ValueError("Unexpected host")
        out["dx9"] = read_dx9(args.host, args.transfer, lines, start, out["duration_ms"] * 1000)
        if "proxy" in out["dx9"]:
            out["api"] = "DX9-bridge"
    out["environment"] = fingerprint(game, version, hardware, out["api"]) if hardware else None
    out["profile"] = fingerprint(out["environment"], build[1], build[2]) if hardware else None
    if args.etw or any("LemmyCreate217 " in s for s in trace):
        analyze = runpy.run_path(str(Path(__file__).with_name("creation217.py")))["analyze"]
        stats = analyze(trace, records(args.etw) if args.etw else ())
        out["creation"] = {k: stats[k] for k in ("resource_calls", "resource_over_2ms", "pso_pairs", "pso_over_2ms",
                           "etw_heap_events", "etw_resource_events", "resource_drops", "etw_lost",
                           "etw_unmatched", "rejected") if type(stats.get(k)) is int}
        out["creation"]["etw_status"] = stats["etw_status"]
        out["creation"]["overlap_by_series"] = Counter(i["series"] for i in stats["overlap"])
        out["creation"]["resources"] = stats["resources"]
    advice = []
    if any(v["after_startup_over50"] for v in out["series"].values()):
        advice.append("inspect_mode_changes_and_display_trace")
    if out["lost_events"] or out["dropped"] or out["invalid"]:
        advice.append("incomplete_samples")
    if mochi.get("format_changes", 0) > 1:
        advice.append("check_float_cache_hits_and_budget")
    if out.get("dx9", {}).get("proxy", {}).get("lock_over1ms", 0):
        advice.append("compare_dx9_capture_paths")
    if (any(out.get("creation", {}).get(k) for k in ("resource_drops", "rejected", "etw_unmatched"))
            or (args.etw and out["creation"]["etw_status"] != "complete")):
        advice.append("inspect_incomplete_trace")
    if out.get("creation", {}).get("pso_over_2ms"):
        advice.append("inspect_pso_timeline")
    if out.get("creation", {}).get("resource_over_2ms"):
        advice.append("inspect_resource_timeline")
    out["inspect"] = advice
    return out


def history(path, result=None):
    # Never initialize an unrelated database or replace a damaged history.
    existing = path.exists()
    if not existing and result is None:
        raise ValueError("Missing history")
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("BEGIN IMMEDIATE" if result else "BEGIN")
        if db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
            if existing or db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                raise ValueError("Unknown database")
            db.execute(f"PRAGMA application_id={APP_ID}")
            db.execute("CREATE TABLE runs(session TEXT PRIMARY KEY, summary TEXT NOT NULL)")
        if result is None:
            return [json.loads(row[0]) for row in db.execute("SELECT summary FROM runs ORDER BY rowid")]
        old = db.execute("SELECT summary FROM runs WHERE session=?", (result["session"],)).fetchone()
        if old:
            previous = json.loads(old[0])
            if previous["profile"] and result["profile"] and previous["profile"] != result["profile"]:
                # Two sessions can occasionally share a local clock and build. Do not merge different hardware.
                result["session"] = fingerprint(result["session"], result["profile"])
                old = db.execute("SELECT summary FROM runs WHERE session=?", (result["session"],)).fetchone()
        if old:
            previous = json.loads(old[0])
            if (previous["duration_ms"] > result["duration_ms"] or
                    (previous["profile"] and not result["profile"]) or
                    ("proxy" in previous.get("dx9", {}) and "proxy" not in result.get("dx9", {})) or
                    (previous.get("creation", {}).get("etw_status") == "complete" and
                     result.get("creation", {}).get("etw_status") != "complete") or
                    ("creation" in previous and "creation" not in result)):
                raise ValueError("Cannot replace a richer snapshot with an incomplete record")
        db.execute("INSERT INTO runs VALUES(?,?) ON CONFLICT(session) DO UPDATE SET summary=excluded.summary",
                   (result["session"], json.dumps(result, separators=(",", ":"))))
        return result


def collect(args):
    result = summarize(args)
    return history(args.db, result) if args.db else result


def watch(args, sleep=time.sleep):
    # Read only after two identical stat snapshots. Never scan per frame or touch the live game configuration.
    paths = [x for x in (args.opti, args.mochi, args.host, args.transfer) if x]
    previous = saved = None
    while True:
        try:
            current = [(x.stat().st_mtime_ns, x.stat().st_size) for x in paths]
            if current == previous and current != saved:
                print(json.dumps(collect(args)), flush=True)
                saved = current
            previous = current
        except (OSError, ValueError, sqlite3.Error):
            if previous:
                print("History unavailable. Retrying after the log settles.", file=sys.stderr)
            previous = None
        sleep(15)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("opti", "mochi", "host", "transfer", "etw", "db"):
        p.add_argument("--" + field, type=local_path)
    p.add_argument("--from-end", type=int, default=1)
    p.add_argument("--watch", action="store_true")
    p.add_argument("--list", action="store_true")
    args = p.parse_args()
    logs = (args.opti, args.mochi, args.host, args.transfer, args.etw)
    if bool(args.host) != bool(args.transfer) or not 1 <= args.from_end <= 128:
        p.error("Use --host and --transfer together. --from-end must be in [1,128].")
    if args.db and any(path and path.resolve() == args.db.resolve() for path in logs):
        p.error("History must be a separate database.")
    if args.list:
        if not args.db or any(logs) or args.watch:
            p.error("--list needs only --db.")
        result = history(args.db)
    elif not args.opti:
        p.error("Specify --opti.")
    elif args.watch:
        if not args.db or args.etw or args.from_end != 1:
            p.error("--watch needs --db and current local logs.")
        return watch(args)
    else:
        result = collect(args)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError, sqlite3.Error):
        sys.exit("History unavailable. Check local inputs, matching sessions and the database.")
