"""2.1.22 çevrimdışı kanıt incelemesi. Oyun sürecinde çalışmaz. Bkz. OTURUM.md."""
import argparse
from collections import Counter, defaultdict, deque
import csv
import json
from pathlib import Path
import re
import runpy
import sys

# Use the same validators and units as the older standalone readers.
old = runpy.run_path(str(Path(__file__).with_name("karsilastir221.py")))
history = old["history"]
DAY = history["DAY"] // 1000
MAIN, CRASH, MZ, AMD, PROXY, HOST, TRANSFER, EXTRA = (
    "OptiScaler.log", "OptiScaler.crash.log", "mochizuki_nr.log", "amd_bridge.log",
    "dx9-x86.log", "dx9-host.log", "dx9-transfer.log", "olaylar.jsonl")
FILES = MAIN, CRASH, MZ, AMD, PROXY, HOST, TRANSFER, EXTRA
COLS = ("source line session pid game clock t_ms event phase provider stream generation frame "
        "size state requested current input source_id samples generated unknown p99_us gap_us "
        "completed pending private_mib local_mib budget_mib p95_us max_us hz").split()
RULES = {
    "OT01": ("1 ölümcül çıkış", "Süreç çökmesi"),
    "OT02": ("≥5000 ms", "Yanıt alınamadı"),
    "OT03": ("1 aygıt kaybı", "Aygıt kaybı bildirildi"),
    "OT04": ("≥5000 ms veya sürücü bekleme koruması", "Bekleyen iş tamamlanmadı"),
    "OT05": ("kapanıştan ≥5000 ms sonra", "Yardımcı hâlâ çalışıyor"),
    "OT06": ("≥3 ardışık R/C veya NR Present kaybı veya OutputWatch ≥4 hata ve ≥250 ms", "Uygun NR çağrılarında güncel sonuç yok"),
    "OT07": ("1 beklenmeyen ayrışma", "Etkin model istekten sessizce ayrıldı"),
    "OT08": ("≥3 uygun kare veya 120 örneklik tam pencere", "FG üretimi sıfır"),
    "OT09": ("1 kullanıcı girdisiz değişim", "Etkin ayar değişti"),
    "OT10": ("kaynak yaşı >2", "Kaynak kimliği izin verilen yaşı aştı"),
    "OT11": ("≤30000 ms içinde ≥3 yeniden başlatma", "Yeniden başlatma döngüsü"),
    "OT12": ("≥6 artan örnek, ≥60000 ms, ≥32 MiB", "Isınma sonrası sürekli büyüme şüphesi"),
    "OT13": (">50000 µs", "Etkin akışta süre sıçraması"),
    "OT14": ("1 ilk şans istisnası", "Modül istisnası, çıkış doğrulanmadı"),
    "OT15": ("1 açık yardımcı hatası", "DX9 köprüsünde başarısızlık"),
    "OT90": ("1 geçersiz kayıt", "Eksik, tekrarlı veya okunamayan kanıt"),
}


def check(ok):
    if not ok:
        raise ValueError("geçersiz kayıt")


def values(s):
    pairs = history["PAIR"].findall(s)
    check(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def time_ms(line):
    t = history["stamp"](line.replace("\t", " "))
    check(t is not None)
    return t // 1000


def stream(path):
    with path.open("rb") as src:
        while data := src.readline(65537):
            check(len(data) <= 65536 and data.endswith(b"\n"))
            yield data.decode("utf-8-sig").rstrip("\r\n")


def token(value):
    check(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", value))
    return value


def unique(pairs):
    check(len(dict(pairs)) == len(pairs))
    return dict(pairs)


class Audit:
    def __init__(self, csv_file, sha):
        self.writer = csv.DictWriter(csv_file, fieldnames=COLS)
        self.writer.writeheader()
        self.sha = sha
        self.status = {}
        self.findings = []
        self.counts = Counter()
        self.here = dict(source="girdi", line=0)
        self.windows = defaultdict(deque)
        self.last = {}
        self.seen = set()
        self.faults = {}
        self.fallback = {}
        self.matched = {}
        self.usable = 0
        self.recent_journal = {}

    def emit(self, r):
        self.writer.writerow(r)
        self.counts[r["event"]] += 1
        if r.get("phase") not in ("unbound", "previous") and r["event"] not in ("fault", "exit_request", "stage"):
            self.usable += 1

    def alarm(self, code, r, n=1, duration=None, note=""):
        threshold, reason = RULES[code]
        signature = history["fingerprint"](code, r)[:16]
        self.findings.append(dict(id=f"{code}-{signature}", kural=code, esik=threshold,
                                  gerekce=reason, sure_ms=duration, ornek=n, baglam=r, notlar=note))

    def fault(self, r):
        # Only a process capture with a specific new journal line can own this fault.
        key = r["line"]
        anchor = self.faults.pop(key, None)
        if anchor is None:
            first = self.recent_journal.get(r["pid"])
            r["phase"] = "previous" if first and key < first else "unbound"
        else:
            check(r["pid"] == anchor["pid"] and r["t_ms"] == anchor["t_ms"])
            r["session"] = anchor["session"]
            r["phase"] = anchor["phase"]
            if r["phase"] != "test":
                self.alarm("OT14" if r["event"] == "exception" else "OT03", r)
        self.emit(r)

    def sample(self, r):
        self.emit(r)
        kind = r["event"]
        key = tuple(r.get(k) for k in ("session", "pid", "clock", "provider", "stream", "generation", "size", "event"))
        q = self.windows[key]
        t = r["t_ms"]
        if r["phase"] == "test":
            q.clear()
            return
        if kind in ("crash", "device"):
            self.alarm("OT01" if kind == "crash" else "OT03", r)
            return
        if r["phase"] != "active":
            q.clear()
            return
        if kind == "gap" and r["gap_us"] > 50000:
            if "frame" in r:
                gap_key = ("gap", r.get("session"), r["provider"], r["frame"], r["gap_us"])
                if gap_key in self.seen:
                    return
                self.seen.add(gap_key)
            self.alarm("OT13", r, duration=r["gap_us"]/1000)
        elif kind == "settings" and r["state"] == "no_input":
            self.alarm("OT09", r)
        elif kind == "model":
            pair = r["requested"], r["current"]
            if r["state"] == "fallback":
                self.fallback[key] = pair
            elif r["state"] == "active" and self.fallback.get(key) != pair:
                self.fallback.pop(key, None)
                if pair[0] != pair[1]:
                    self.alarm("OT07", r)
        elif kind == "origin" and r["source_id"] and r["input"] - r["source_id"] > 2:
            self.alarm("OT10", r)
        elif kind in ("nr", "fg"):
            if q and q[-1]["frame"] + 1 != r["frame"]:
                q.clear()
            if (kind == "nr" and r["state"] not in ("R", "C")) or (kind == "fg" and r["generated"]):
                q.clear()
                return
            q.append(r)
            if len(q) == 3:
                d = t - q[0]["t_ms"] if r["clock"] == "tick" else None
                self.alarm("OT06" if kind == "nr" else "OT08", r, 3, d)
            if len(q) > 3:
                q.popleft()
        elif kind == "restart":
            def age():
                d = t - q[0]["t_ms"]
                return d % DAY if r["clock"] == "local" else d
            while q and age() > 30000:
                q.popleft()
            q.append(r)
            if len(q) == 3:
                self.alarm("OT11", r, 3, age())
            if len(q) > 3:
                q.popleft()
        elif kind in ("queue", "memory"):
            if kind == "queue":
                if q and r["completed"] != q[-1]["completed"]:
                    q.clear()
                if not r["pending"]:
                    q.clear()
                    return
            elif q and r["private_mib"] <= q[-1]["private_mib"]:
                q.clear()
            q.append(r)
            elapsed = t - q[0]["t_ms"]
            if kind == "queue" and elapsed >= 5000:
                self.alarm("OT04", r, len(q), elapsed)
                q.clear()
            elif (kind == "memory" and len(q) >= 6 and elapsed >= 60000 and
                  r["private_mib"] - q[0]["private_mib"] >= 32):
                self.alarm("OT12", r, len(q), elapsed, "Özel RAM. Sahiplik zinciri incelenmeli.")
                q.clear()

    def extra(self, s, row):
        # Optional independently collected samples, never generated by the game.
        r = json.loads(s, object_pairs_hook=unique)
        check(isinstance(r, dict))
        kind = r["event"]
        required = {
            "crash": "", "device": "", "stall": "duration_ms", "host": "duration_ms game",
            "fault": "journal_line", "queue": "completed pending", "memory": "private_mib",
            "nr": "frame state", "fg": "frame generated", "origin": "frame input source_id",
            "gap": "gap_us", "restart": "", "model": "requested current state", "settings": "state",
        }[kind].split()
        for field in ["session", "pid", "t_ms", *required]:
            if field == "state":
                check(r[field] in {"nr": ("N", "R", "C", "G", "U"), "model": ("active", "fallback"),
                                   "settings": ("user", "no_input")}[kind])
            elif field in ("requested", "current"):
                token(r[field])
            else:
                check(type(r[field]) is int and 0 <= r[field] < 2**64)
        check(r["pid"] and r["session"] and r["phase"] in ("startup", "pause", "scene", "test", "fallback", "active"))
        if kind in ("nr", "fg", "origin", "queue"):
            token(r["provider"])
            check(type(r["generation"]) is int and r["generation"] >= 0)
        if kind == "origin":
            check(r["source_id"] <= r["input"])
        if kind == "fg":
            check(r["generated"] <= 32)
        if kind == "host":
            check(r["game"] and r["game"] != r["pid"])
        check(r.keys() == set(["session", "pid", "t_ms", "event", "phase", *required] +
                              (["provider", "generation"] if kind in ("nr", "fg", "origin", "queue") else [])))
        key = tuple(r.get(k) for k in ("session", "pid", "event", "provider", "generation"))
        check(r["t_ms"] > self.last.get(key, -1))
        self.last[key] = r["t_ms"]
        if "frame" in r:
            check(r["frame"] > self.last.get(key + ("frame",), -1))
            self.last[key + ("frame",)] = r["frame"]
        elapsed = r.pop("duration_ms", None)
        entry = r.pop("journal_line", None)
        r.update(row, clock="tick")
        if kind == "fault":
            check(entry > 0 and entry not in self.faults)
            self.faults[entry] = r
            self.recent_journal[r["pid"]] = min(entry, self.recent_journal.get(r["pid"], entry))
        if elapsed is not None and elapsed >= 5000 and r["phase"] == "active":
            self.alarm("OT02" if kind == "stall" else "OT05", r, duration=elapsed)
        self.sample(r)

    def opti(self, lines):
        # The main file is truncated on launch. Never merge earlier headers into the last one.
        headers = [i for i, s in enumerate(lines) if "OptiScaler v" in s and s.endswith(" loaded")]
        start = headers[-1] if headers else 0
        main = lines[start:]
        self.here = dict(source=MAIN, line=start+1)
        if self.sha is not None:
            check(headers and re.fullmatch("[a-f0-9]{40}", self.sha))
        if headers:
            build = history["BUILD"].search(main[0])
            check(build)
            self.matched["Sürüm ve kayıt öneki"] = f"{build[1]} / {build[2]}"
            check(self.sha is None or self.sha.startswith(build[2].lower()))
        pids = {int(m[1]) for s in main if (m := re.search(r"(?:\bcurrentPid:|LemmyCreate217 pid=)(\d+)", s))}
        check(len(pids) <= 1)
        pid = next(iter(pids), None)
        self.main = main
        if not main:
            return
        self.anchor = time_ms(main[0])
        session = history["fingerprint"](pid, self.anchor, start, len(main))[:16]
        self.identity = dict(session=session, pid=pid)
        self.matched["önceki ana satır"] = start
        changed = None
        menu = False
        fg = None
        last_window = {}
        present_gap = None
        state = {"nr": "?", "fg": "?", "menu": "?", "x": "?"}
        for i, s in enumerate(main, start+1):
            self.here = dict(source=MAIN, line=i)
            if history["stamp"](s.replace("\t", " ")) is None:
                continue
            t = time_ms(s)
            if change := history["changes"](s):
                changed = t
                present_gap = None
                state[change[0]] = change[1]
                if change[0] == "menu":
                    menu = change[1] == "1"
                if change[0] == "fg":
                    fg = change[1] == "on"
            phase = "active"
            if menu or (changed is not None and (t-changed) % DAY < 2000):
                phase = "pause" if menu else "scene"
            elif headers and (t - self.anchor) % DAY < 2000:
                phase = "startup"
            row = dict(source=MAIN, line=i, **self.identity, clock="local", t_ms=t, phase=phase)
            if "LemmyTrace220 " in s:
                first, end, size, frames, sid = old["trace"](s.partition("LemmyTrace220 ")[2].strip())
                check(first > self.last.get(("trace", sid), 0))
                self.last["trace", sid] = end
                for k in range(0, len(frames), 3):
                    mask = int(frames[k:k+2], 16)
                    r = dict(row, event="nr", frame=first+k//3, state=frames[k+2], size=size,
                             provider="F5" if mask & 32 else "FFX", stream=sid)
                    if mask & 30:
                        r["phase"] = "scene"
                    self.sample(r)
            elif "LemmyCompare221 " in s:
                (name, stage, sid), n, gen, unknown, us, p99, queued = old["compare"](
                    s.partition("LemmyCompare221 ")[2].strip())
                key = name, stage, sid, t
                check(key not in self.seen)
                self.seen.add(key)
                r = dict(row, event="fg_window", provider=name, stream=sid, state=stage,
                         samples=n, generated=gen, unknown=unknown, p99_us=p99)
                self.emit(r)
                if phase == "active" and ((name == "XeFG" and fg) or queued) and not gen and not unknown:
                    self.alarm("OT08", r, n, us/1000, "SDK veya sunum penceresi, ekran sayacı değil")
            elif "LemmyHitch217 " in s:
                d = values(s)
                check(history["update_hitch"](d, dict(dropped=0, lost_events=0, events={}), self.seen))
                if d["phase"] == "startup":
                    row["phase"] = "startup"
                check(not pid or pid == int(d["pid"]))
                row.update(pid=int(d["pid"]), clock="steady", t_ms=int(d["end_us"])/1000)
                self.sample(dict(row, event="gap", provider=d["series"], stream=int(d["epoch"]),
                                 frame=history["number"](d,"id"), gap_us=int(d["gap_us"])))
            elif "LemmyFrame213 " in s:
                d = values(s)
                at = (t - self.anchor) % DAY * 1000
                modified = (changed - self.anchor) % DAY * 1000 if changed is not None else -3000000
                out = dict(series={}, dropped=0)
                check(last_window.get(d["series"]) != at)
                history["update_window"](d, at, modified, state, out, last_window)
                native_phase, = out["series"][d["series"]]["phases"]
                row["phase"] = "active" if native_phase == "steady" else native_phase
                self.sample(dict(row, event="gap", provider=d["series"], samples=int(d["n"]),
                                 frame=history["number"](d, "peak_id"), gap_us=int(d["gap_us"])))
            elif m := re.search(r"OpenFG stall: a Present on thread \d+ has been running (\d+) ms", s):
                r = dict(row, event="stall", provider="OpenFG")
                self.emit(r)
                if int(m[1]) >= 5000 and phase == "active":
                    self.alarm("OT02", r, duration=int(m[1]), note="Present çağrısı")
            elif m := re.search(r"source=gpu-stall enabled=false held_ms=(\d+)", s):
                r = dict(row, event="stand_down")
                self.emit(r)
                self.alarm("OT04", r, duration=int(m[1]), note="AmdStallStandDownMs koruması")
            elif m := re.search(r"enabled=true no-output reason=\S+ calls=(\d+) elapsed_ms=(\d+) failed_ms=(\d+)", s):
                n, elapsed, failed = map(int, m.groups())
                check(250 <= failed <= elapsed and n >= 4)
                r = dict(row, event="no_output", samples=n)
                self.emit(r)
                if phase == "active":
                    self.alarm("OT06", r, n, failed, "NR köprüsü çağrıları")
            elif "NR Present: no output for " in s:
                m = re.search(r"NR Present: no output for (\d+) calls, ([1-9]\d*x[1-9]\d*), (.*)$", s)
                check(m and int(m[1]) >= 3)
                key = "present-gap", t, m[2]
                check(key not in self.seen)
                self.seen.add(key)
                r = dict(row, event="nr_missing", provider="NR-Present", samples=int(m[1]), size=m[2])
                self.emit(r)
                present_gap = None
                if phase == "active":
                    self.alarm("OT06", r, int(m[1]), note="Önceki başarılı sonuçtan sonra NR Present kaybı")
                    present_gap = self.findings[-1]
            elif "NR Present: output resumed after " in s:
                m = re.search(r"NR Present: output resumed after (\d+) missing calls, (\d+) ms$", s)
                check(m and int(m[1]) >= 3)
                n, elapsed = int(m[1]), int(m[2])
                key = "present-resumed", t, n, elapsed
                check(key not in self.seen)
                self.seen.add(key)
                self.emit(dict(row, event="nr_resumed", provider="NR-Present", samples=n, gap_us=elapsed*1000))
                # Durations come from the runtime, not from subtracting wall-clock stamps.
                if present_gap is not None and n >= present_gap["ornek"]:
                    present_gap.update(ornek=n, sure_ms=elapsed,
                                       notlar=f"NR Present çıktısı geri geldi, satır {i}")
                present_gap = None
            elif "Device removed reason:" in s:
                self.sample(dict(row, event="device"))
            elif "Streamline shows each real frame twice (no generated frames)" in s:
                self.emit(dict(row, event="fg_fallback", phase="fallback", provider="OpenFG"))

    def mochi(self, lines):
        # The native file is append-only. Every model event bears its own session number.
        # Pick a unique process section through the two independent startup anchors, if available.
        roots = [(time_ms(s), s.partition("runtime directory=")[2].casefold().rstrip("\\/"))
                 for s in self.main if "EnsureSession mochizuki: runtime directory=" in s]
        matches, sections = [], []
        pending = None
        for i, s in enumerate(lines):
            m = re.search(r"\[mochizuki\] ACO(?:: the network .*? from |: no .*?; | asked for, but )"
                          r"(.+?)[\\/]dlssnr-amd[\\/]aco(?:-gfx103x|-gfx11)?(?:$|, | has no )", s, re.I)
            if "process exit: session ended" in s:
                pending = None
            if m or (pending is None and "Vulkan device 0 on the adapter:" in s):
                sections.append(i)
                t = time_ms(s)
                pending = {root for a, root in roots if min((t-a) % DAY, (a-t) % DAY) <= 2000}
            path = m or re.search(r"unpacking weights from (.+)[\\/]dlssnr-amd[\\/]model$", s, re.I)
            if pending and path and path[1].casefold() in pending:
                matches.append(sections[-1])
                pending.clear()
        if self.main:
            if len(matches) != 1:
                self.matched["Mochizuki"] = "oturum belirsiz, dışarıda"
                return
            start = matches[0]
            end = next((i for i in sections if i > start), len(lines))
            self.matched["Mochizuki"] = "tek başlangıç ve dizin"
        else:
            start, end = 0, len(lines)
        for i, s in enumerate(lines[start:end], start+1):
            self.here = dict(source=MZ, line=i)
            if self.main and "process exit: session ended" in s:
                break
            if not any(tag in s for tag in ("LemmyModel220 ", "LemmyTiming220 ", "this process uses",
                                            "error (device lost):")):
                continue
            r = dict(source=MZ, line=i, clock="local", t_ms=time_ms(s), phase="active", **self.identity)
            if "error (device lost):" in s:
                self.sample(dict(r, event="device", provider="Mochizuki"))
                continue
            if m := re.search(r"this process uses (\d+) MB of a (\d+) MB budget", s):
                self.emit(dict(r, event="allocation", local_mib=int(m[1]), budget_mib=int(m[2])))
                continue
            d = values(s)
            r.update(provider="Mochizuki", stream=history["number"](d, "session"))
            if "LemmyModel220 " in s:
                check(d["event"] in ("fallback", "active", "build") and "reason" in d)
                self.sample(dict(r, event="model", state=d["event"],
                                 requested=token(d["requested"]), current=token(d["current"])))
            else:
                inp, source, frame = [history["number"](d, k) for k in ("input", "source", "frame")]
                key = ("origin", r["stream"], frame)
                check(source <= inp and key not in self.seen)
                self.seen.add(key)
                self.sample(dict(r, event="origin", input=inp, source_id=source, frame=frame))

    def bridge(self, files):
        stages = {}
        host_start = None
        losses = []
        games = set()
        endpoints = defaultdict(set)
        for name in (HOST, PROXY, TRANSFER):
            lines = files.get(name, [])
            begin = 0
            if name == HOST:
                ids = [(i, int(m[1]), int(m[2])) for i, s in enumerate(lines)
                       if (m := re.search(r"host (\d+) for game (\d+), OptiScaler\.dll (?:loaded|missing)$", s))]
                games = {g for _, _, g in ids}
                if not ids:
                    continue
                if self.main:
                    pairs = {tuple(map(int, m.groups())) for s in self.main
                             if (m := re.search(r"currentPid:(\d+) targetPid:(\d+)", s))}
                    matched = [(i, h, g) for i, h, g in ids if (h, g) in pairs and
                               (time_ms(lines[i]) - self.anchor) % DAY < 5000]
                    if len(matched) != 1:
                        self.matched["DX9"] = "PID ve başlangıç belirsiz, dışarıda"
                        return
                    begin, pid, game = matched[0]
                    lines = lines[:next((i for i, _, _ in ids if i > begin), len(lines))]
                    self.matched["DX9"] = "oyun PID, yardımcı PID, başlangıç"
                else:
                    begin, pid, game = ids[-1]
                host_start = time_ms(lines[begin])
                session = self.identity.get("session", f"host-{pid}-{begin}")
                generation = None
                last_count, next_count = 0, 1
            elif name == PROXY:
                starts = [i for i, s in enumerate(lines) if "host 1 starting for window " in s]
                begin = starts[-1] if starts else 0
                # Proxy lines have no PID. A separate old proxy cannot indict the latest
                # OptiScaler session. Require one matching proxy start before the bound host.
                if host_start is not None or self.main:
                    candidates = [i for i in starts if host_start is not None and
                                  (host_start - time_ms(lines[i])) % DAY < 5000]
                    if len(candidates) != 1:
                        self.matched["DX9 vekil"] = "başlangıç belirsiz, dışarıda"
                        continue
                    begin = candidates[0]
                    self.matched["DX9 vekil"] = "tek yakın başlangıç, olası eşleşme"
                    lines = lines[:next((i for i in starts if i > begin), len(lines))]
                proxy_session = session if host_start is not None else f"proxy-{begin}"
                proxy_number = None
                reported_loss = False
            for i, s in enumerate(lines[begin:], begin+1):
                self.here = dict(source=name, line=i)
                if name == TRANSFER:
                    if s.startswith("DX9Span217 "):
                        m = re.fullmatch(r"DX9Span217 (host|proxy) game=(\d+) gen=(\d+) n=(\d+) invalid=(\d+) "
                                         r"ids=(\d+)-(\d+) p95/p99/max_us=(\d+)/(\d+)/(\d+)", s)
                        check(m)
                        g, gen, n, invalid, start, end, p95, p99, maximum = map(int, m.groups()[1:])
                        check(0 < n <= 600 and 0 < start <= end and end - start + 1 >= n and p95 <= p99 <= maximum)
                        key = ("span", m[1], g, gen, start, end)
                        check(g and gen and key not in self.seen)
                        self.seen.add(key)
                        self.emit(dict(source=name, line=i, game=g, provider=m[1], generation=gen, event="span",
                                       phase="unbound", frame=end, samples=n, unknown=invalid, p95_us=p95,
                                       p99_us=p99, max_us=maximum))
                        continue
                    m = re.search(r"DX9Frame217 (host|proxy) game=(\d+) gen=(\d+) id=(\d+) hz=(\d+) "
                                  r"qpc=(\d+)/(\d+)/(\d+)/(\d+)$", s)
                    if not m:
                        check("DX9Frame217 " not in s)
                        continue
                    g, gen, frame, hz, a, b, c, d = map(int, m.groups()[1:])
                    check(hz > 0 and g and gen and frame and 0 < a <= b <= c <= d)
                    key = m[1], g, gen, frame, hz
                    check(key not in self.seen)
                    self.seen.add(key)
                    endpoints[key[1:]].add(m[1])
                    r = dict(source=name, line=i, clock="qpc", t_ms=a*1000/hz, phase="unbound",
                             game=g, event="transfer", provider=m[1], generation=gen,
                             frame=frame, gap_us=(d-a)*1e6/hz, hz=hz)
                    if stages and game == g and gen in stages and len(games) == 1:
                        r.update(session=session, pid=pid if m[1] == "host" else g, phase="candidate")
                    self.emit(r)
                    continue
                row = dict(source=name, line=i, clock="local", t_ms=time_ms(s), phase="active")
                if name == HOST:
                    row.update(session=session, pid=pid, game=game, generation=generation)
                if m := re.search(r"stage (\d+): (\d+x\d+) .*through (shared memory|a shared texture)", s):
                    gen, shape = int(m[1]), m[2]
                    if name == HOST:
                        check(gen > 0 and gen not in stages)
                        generation = gen
                        stages[gen] = shape, m[3], row["t_ms"]
                    elif gen in stages and stages[gen][:2] == (shape, m[3]) and (row["t_ms"]-stages[gen][2]) % DAY <= 2000:
                        row.update(session=session, pid=game, game=game, phase="candidate")
                    else:
                        row["phase"] = "unbound"
                    row.update(generation=gen)
                    self.emit(dict(row, event="stage", size=shape))
                elif name == HOST and re.search(r"frame \d+ presented", s):
                    m = re.search(r"frame (\d+) presented \((\d+) so far\) at interval \d+, "
                                  r"Present ([0-9a-fA-F]{8}), menu [01], frame generation [01]$", s)
                    # host.cpp records successful and failed HRESULTs after the copy, at 1 and every 600.
                    check(m and int(m[1]) > 0 and int(m[2]) == next_count)
                    last_count, next_count = next_count, (next_count // 600 + 1) * 600
                    r = dict(row, event="present", frame=int(m[1]), state=m[3], samples=last_count)
                    self.emit(r)
                    if int(m[3], 16) & 0x80000000:
                        self.alarm("OT15", r, note="Present HRESULT")
                elif name == HOST and "device lost, Present" in s:
                    reason = re.search(r"reason ([0-9a-fA-F]{8})$", s)
                    check(reason)
                    losses.append((row["t_ms"], reason[1].upper()))
                    self.sample(dict(row, event="device"))
                elif name == HOST and any(message in s for message in (
                        "OptiScaler.dll missing", "cannot reach the game's pipe",
                        "Cannot read the host swap chain description", "Host buffer does not match the new frame",
                        "D3D11CreateDevice failed", "OpenSharedResource failed", "CreateSwapChainForHwnd failed",
                        "does not belong to the game", "is not a child of the game", "no adapter with the game",
                        "shared texture is ", "is for window ", "copy out of the game's frame did not finish",
                        "ResizeBuffers failed")):
                    r = dict(row, event="bridge_error")
                    self.emit(r)
                    self.alarm("OT15", r, note="Yükleme, bağlantı, kopyalama veya boyut değişimi başarısız")
                elif name == HOST and "host leaving" in s:
                    m = re.search(r"host leaving with (\d+) after (\d+) frames$", s)
                    check(m and i == len(lines) and last_count <= int(m[2]) < next_count)
                    r = dict(row, event="exit_request", state=m[1], samples=int(m[2]))
                    self.emit(r)
                    if int(m[1]):
                        self.alarm("OT15", r, note="Yardımcının bildirdiği kapanış kodu sıfır değil")
                elif name == HOST and "pipe closed or malformed request; leaving" in s:
                    check(i < len(lines) and "host leaving with " in lines[i])
                elif name == PROXY:
                    row.update(session=proxy_session)
                    if host_start is not None:
                        row.update(pid=game, game=game)
                    if m := re.search(r"host (\d+) starting for window ", s):
                        number = int(m[1])
                        check(number and (proxy_number is None or number > proxy_number))
                        proxy_number = number
                        reported_loss = False
                        if number > 1:
                            self.sample(dict(row, event="restart"))
                    elif "host reports its device lost" in s:
                        m = re.search(r"reason ([0-9a-fA-F]{8})\)$", s)
                        check(m and not reported_loss)
                        reported_loss = True
                        # The device-lost ACK carries the same HRESULT as the host.
                        matches = [x for x in losses if x[1] == m[1].upper() and (row["t_ms"]-x[0]) % DAY <= 2000]
                        if len(matches) == 1:
                            losses.remove(matches[0])
                            self.emit(dict(row, event="device_ack"))
                        else:
                            self.sample(dict(row, event="device"))
                    elif "host lost (device lost)" in s:
                        if not reported_loss:
                            self.sample(dict(row, event="device"))
                        reported_loss = False
                    elif "host lost (" in s:
                        r = dict(row, event="bridge_error")
                        self.emit(r)
                        self.alarm("OT15", r, note="Vekil bağlantıyı kaybetti ve yerel sunuma döndü")
        self.matched["DX9 çift uçlu QPC anahtarı"] = sum(len(v) == 2 for v in endpoints.values())

    def read(self, folder):
        files = {}
        self.main, self.identity = [], {}
        paths = list(folder.iterdir())
        for name in FILES:
            self.here = dict(source=name, line=1)
            path = folder / name
            rotated = any(p.name == path.stem + ".previous.log" or p.name.startswith(name + ".") or
                          re.fullmatch(re.escape(path.stem)+r"[.-]\d+\.log", p.name) for p in paths)
            if not path.exists():
                self.status[name] = "yalnız döndürülmüş" if rotated else "yok"
                continue
            check(path.is_file() and not path.is_symlink())
            before = path.stat()
            files[name] = []
            for s in stream(path):
                files[name].append(s)
                self.here["line"] += 1
            after = path.stat()
            check((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns))
            self.status[name] = f"{len(files[name])} satır" + (" ve döndürülmüş kopya" if rotated else "")
            check(files[name])
        self.here = dict(source="girdi", line=0)
        check(files)
        for i, s in enumerate(files.get(EXTRA, []), 1):
            self.here = dict(source=EXTRA, line=i)
            self.extra(s, self.here)
        for i, s in enumerate(files.get(CRASH, []), 1):
            self.here = dict(source=CRASH, line=i)
            if s.startswith("  "):
                continue
            m = re.fullmatch(r"tick_ms=(\d+) pid=(\d+) tid=\d+ (exception|HRESULT)=0x[0-9a-fA-F]+ "
                             r"(module_offset|GetDeviceRemovedReason)=0x[0-9a-fA-F]+ device_age_ms=(unknown|\d+)", s)
            check(m and (m[3] == "exception") == (m[4] == "module_offset"))
            self.fault(dict(source=CRASH, line=i, clock="tick", t_ms=int(m[1]), pid=int(m[2]),
                            event="exception" if m[3] == "exception" else "device"))
        check(not self.faults)
        self.opti(files.get(MAIN, []))
        self.mochi(files.get(MZ, []))
        for i, s in enumerate(files.get(AMD, []), 1):
            if m := re.match(r"(\d+) thread=\d+ (.*)", s):
                self.emit(dict(source=AMD, line=i, clock="tick", t_ms=int(m[1]), phase="unbound",
                               event="stall_message" if "GPU held one NR job" in m[2] else "bridge"))
        self.bridge(files)
        self.here = dict(source="girdi", line=0)
        check(self.usable)

    def save(self, out):
        (out / "bulgular.json").write_text(json.dumps(self.findings, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        text = ["# Çevrimdışı oturum incelemesi", "",
                f"{sum(self.counts.values())} kayıt, {len(self.findings)} bulgu.",
                "Eksik akışlardan başarı çıkarılmaz. Ölçülmeyen fiziksel GPU ve oyun koşulları belirsizdir.",
                "Bağlanamayan çökme satırları yalnız zaman.csv içinde saklanır.", "", "## Kaynaklar", ""]
        text.extend(f"- {k} — {v}" for k, v in {**self.status, **self.matched}.items())
        text.extend(["", "## Kanıt", "", *[f"- {k} — {v}" for k, v in self.counts.items()], "", "## Bulgular", ""])
        for f in self.findings:
            r = f["baglam"]
            duration = "bilinmiyor" if f["sure_ms"] is None else f'{f["sure_ms"]} ms'
            text.append(f'- {f["id"]} — {f["gerekce"]}. Eşik {f["esik"]}. Süre {duration}. '
                        f'{f["ornek"]} örnek. {r["source"]} satır {r["line"]}. {f["notlar"]}')
        (out / "OZET.md").write_text("\n".join(text) + "\n", encoding="utf8")


def run(folder, out, sha=None):
    check(all(not str(p).replace("\\", "/").startswith("//") and not p.is_symlink() for p in (folder, out)))
    out.mkdir(parents=True, exist_ok=True)
    check(not any(out.iterdir()))
    with (out / "zaman.csv").open("x", encoding="utf8", newline="") as target:
        audit = Audit(target, sha)
        try:
            audit.read(folder)
        except (OSError, KeyError, ValueError, TypeError, OverflowError, RecursionError):
            audit.alarm("OT90", audit.here, n=0)
        audit.save(out)
        print(f'{sum(audit.counts.values())} kayıt, {len(audit.findings)} bulgu')
        if any(f["kural"] == "OT90" for f in audit.findings):
            return 2
        return int(bool(audit.findings))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--sha", help="Ana günlükteki derleme önekini beklenen 40 haneli Git kaydıyla karşılaştır")
    args = parser.parse_args()
    try:
        sys.exit(run(args.folder, args.out, args.sha))
    except (OSError, ValueError):
        parser.error("Yeni ve yazılabilir bir çıktı klasörü gerekli.")
