"""Lemmylevni 2.1.21 günlüklerinde gerçek ve üretilen kare hızını ve NR sürekliliğini karşılaştırır.
Örnek komut  python -IB tools/karsilastir221.py once.log sonra.log
"""
import argparse
from collections import Counter, deque
from pathlib import Path
import re
import runpy

reader = runpy.run_path(str(Path(__file__).with_name("incele220.py")))
history = reader["history"]


STAGES = {"XeFG": "sdk", "OpenFG": "queue"}
COMPARE = re.compile(
    r"provider=(XeFG|OpenFG) real=(120) generated=([0-9]{1,4}) unknown=([0-9]{1,3}) "
    r"us=([0-9]{1,9}) p99_us=([0-9]{1,7})(?: stage=(sdk|queue|present))?"
    r"(?: queued=([0-9]{1,4}))?(?: stream=([1-9][0-9]{0,18}))?"
)


def compare(payload):
    m = COMPARE.fullmatch(payload)
    if not m:
        raise ValueError
    stage = m[7] or STAGES[m[1]]
    if stage != STAGES[m[1]] and not (m[1] == "OpenFG" and stage == "present"):
        raise ValueError
    real, generated, unknown, us, p99 = map(int, m.groups()[1:6])
    # FrameAudit221.h records 120 positive intervals of at most 2 s. P99 is the 119th.
    if (unknown > real or generated > 32 * (real - unknown) or not 1 <= p99 <= 2_000_000
            or not 118 + 2 * p99 <= us <= 119 * p99 + 2_000_000):
        raise ValueError
    queued = int(m[8]) if m[8] is not None else None
    if stage == "present":
        if queued is None or unknown or not generated <= queued <= real*5:
            raise ValueError
    elif queued is not None:
        raise ValueError
    return (m[1], stage, m[9]), real, generated, unknown, us, p99, queued


def fps(count, us):
    return f"{count * 1_000_000 / us:.2f}" if us else "?"


def metrics(provider, c):
    n, us, complete = c["real"], c["us"], c["complete_us"]
    name, stage, stream = provider
    extra = f" kuyruk_FPS={fps(c['queued'], complete)}" if stage == "present" else ""
    if stream:
        extra += f" oturum={stream}"
    return (f"{name} ({stage}) gerçek_FPS={fps(n, us)} gerçek_ms={us / n / 1000:.3f} "
            f"en_kötü_pencere_P99_ms={c['worst'] / 1000:.3f} kapsam={n - c['unknown']}/{n} "
            f"tam_pencere={c['complete']}/{c['windows']} tam_gerçek_FPS={fps(c['complete_real'], complete)} "
            f"üretilen_FPS={fps(c['generated'], complete)} toplam_FPS={fps(c['generated'] + c['complete_real'], complete)}{extra}")


def counts(c):
    return " ".join(f"{key}={c[key]}" for key in "RCUNG")


class Continuity:
    """Retain just the nine positions surrounding a cut, even across adjacent log lines."""

    def __init__(self):
        self.backend = None
        self.buffer = deque([(None, "?")] * 2, maxlen=9)
        self.total = Counter()
        self.missing = Counter()
        self.start = None
        self.breaks = self.returns = 0

    def append(self, cut, state):
        self.buffer.append((cut, state))
        if len(self.buffer) == 9 and self.buffer[2][0] is not None:
            states = "".join(s for _, s in self.buffer)
            yield (f"{self.backend} kesme={self.buffer[2][0]} önce={states[:2]} an={states[2]} "
                   f"sonra={states[3:]} {counts(Counter(states))}")

    def interruption(self, recovery):
        return f"{self.backend} kesinti={self.start} geri_dönüş={recovery} {counts(self.missing)}"

    def finish(self):
        if self.backend:
            for _ in range(6):
                yield from self.append(None, "?")
            if self.start is not None:
                yield self.interruption("?")
            yield (f"NR {self.backend} kare={sum(self.total.values())} {counts(self.total)} "
                   f"kesinti={self.breaks} geri_dönüş={self.returns}")
            self.__init__()

    def add(self, frame, mask, state):
        backend = "F5" if mask & 32 else "FFX"
        if backend != self.backend or mask & 0x10:
            yield from self.finish()
            self.backend = backend
        self.total[state] += 1
        yield from self.append(frame if mask & 2 else None, state)
        # U and G alone do not prove an outage. Only N confirms a return to current output.
        if self.start is None and state in "RC":
            self.start = frame
            self.breaks += 1
        if self.start is not None:
            if state == "N":
                yield self.interruption(frame)
                self.returns += 1
                self.start = None
                self.missing.clear()
            else:
                self.missing[state] += 1


def trace(payload):
    pairs = history["PAIR"].findall(payload)
    fields = dict(pairs)
    if len(fields) != len(pairs) or len(pairs) != len(payload.split()):
        raise ValueError
    size = fields.get("size")
    if size and not re.fullmatch(r"[1-9][0-9]{0,5}x[1-9][0-9]{0,5}", size):
        raise ValueError
    if "ticket" in fields:
        history["number"](fields, "ticket")
    delays = ("ready_min_us", "ready_avg_us", "ready_max_us")
    if any(key in fields for key in delays):
        low, average, high = (history["number"](fields, key) for key in delays)
        if not low <= average <= high:
            raise ValueError
    tally, end = reader["trace"](payload)
    stream = history["number"](fields, "stream") if "stream" in fields else None
    if stream == 0:
        raise ValueError
    return end - tally["n"] + 1, end, size, fields["frames"], stream


def report(lines):
    nr = Continuity()
    totals = Counter()
    provider = last = dimensions = session = None
    bad_fps = bad_nr = 0
    for line in lines:
        if (("OptiScaler v" in line and line.endswith(" loaded")) or
                (" for game " in line and "OptiScaler.dll loaded" in line) or
                re.search(r"host [0-9]+ starting for window ", line)):
            if totals:
                yield metrics(provider, totals)
                totals.clear()
            yield from nr.finish()
            last = None
        elif "LemmyCompare221" in line:
            try:
                name, real, generated, unknown, us, p99, queued = compare(line.partition("LemmyCompare221 ")[2].strip())
            except ValueError:
                bad_fps += 1
                if totals:
                    yield metrics(provider, totals)
                    totals.clear()
                continue
            if totals and provider != name:
                yield metrics(provider, totals)
                totals.clear()
            provider = name
            totals.update(windows=1, real=real, unknown=unknown, us=us)
            totals["worst"] = max(totals["worst"], p99)
            if not unknown:
                totals.update(complete=1, complete_real=real, generated=generated, complete_us=us, queued=queued or 0)
        elif "LemmyTrace220" in line:
            try:
                first, end, size, frames, stream = trace(line.partition("LemmyTrace220 ")[2].strip())
                # Legacy emitters flush exactly one frame on initialisation. Do not accept
                # arbitrary overlapping windows as a new session.
                if last is not None and (session != stream or
                        (stream is None and first == end == 1 and last > 1)):
                    yield from nr.finish()
                    last = None
                if last is not None and first <= last:
                    raise ValueError
            except (ValueError, KeyError):
                bad_nr += 1
                yield from nr.finish()
                continue
            if last is not None and (first != last + 1 or size != dimensions):
                yield from nr.finish()
            for index in range(0, len(frames), 3):
                yield from nr.add(first + index // 3, int(frames[index:index+2], 16), frames[index+2])
            last, dimensions, session = end, size, stream
    if totals:
        yield metrics(provider, totals)
    yield from nr.finish()
    if bad_fps:
        yield f"Geçersiz FPS penceresi={bad_fps}"
    if bad_nr:
        yield f"Geçersiz NR penceresi={bad_nr}"


def test():
    sdk = "[10:12:34.120] LemmyCompare221 provider=XeFG real=120 generated=240 unknown=0 us=1200000 p99_us=10000"
    queue = sdk.replace("XeFG", "OpenFG").replace("240", "0") + " stage=queue"
    slow = sdk.replace("1200000", "2400000").replace("10000", "21000") + " stage=sdk"
    partial = sdk.replace("unknown=0", "unknown=1").replace("240", "119")
    rows = list(report([sdk, partial, slow, queue, partial]))
    assert len(rows) == 3, rows
    for term in ("XeFG", "gerçek_FPS=75.00", "gerçek_ms=13.333", "en_kötü_pencere_P99_ms=21.000",
                 "tam_pencere=2/3", "kapsam=359/360", "tam_gerçek_FPS=66.67", "üretilen_FPS=133.33", "toplam_FPS=200.00"):
        assert term in rows[0], (term, rows)
    assert "OpenFG" in rows[1] and "üretilen_FPS=0.00" in rows[1] and "toplam_FPS=100.00" in rows[1]
    assert "üretilen_FPS=?" in rows[2] and "toplam_FPS=?" in rows[2] and "gerçek_FPS=100.00" in rows[2]
    bad = [sdk.replace(a, b) for a, b in (("real=120", "real=119"), ("240", "3841"), ("unknown=0", "unknown=121"),
                                         ("1200000", "0"), ("10000", "0"), ("XeFG", "Other"), ("240", "-1"))]
    bad.extend([queue.replace("queue", "sdk"), sdk + " us=3", sdk[:-7], partial.replace("119", "3840")])
    assert list(report(bad)) == [f"Geçersiz FPS penceresi={len(bad)}"]
    assert len(list(report([sdk, bad[5], sdk]))) == 3
    assert "kapsam=0/120" in next(report([partial.replace("119", "0").replace("unknown=1", "unknown=120")]))
    loaded = "10:00:00.000 OptiScaler v2.1.21 loaded"
    assert len(list(report([sdk, loaded, sdk]))) == 2

    def trace(end, frames):
        c = Counter(frames[2::3])
        return (f"LemmyTrace220 end={end} ticket=3 size=640x480 n={len(frames)//3} current={c['N']} "
                f"missing={c['R'] + c['C']} unconfirmed={c['U']} ready_lt300=0 frames={frames}")

    left, right = trace(3, "21N21N23R"), trace(9, "21C21U21N21G21N21N")
    rows = "\n".join(report([left, right, trace(10, "03N")]))
    for term in ("F5 kesme=3 önce=NN an=R sonra=CUNGNN", "R=1 C=1 U=1 N=5 G=1",
                 "kesinti=3", "geri_dönüş=6", "FFX kesme=10 önce=?? an=N sonra=??????"):
        assert term in rows, (term, rows)
    for boundary in ([left, loaded, right], [left, trace(10, "21N21N21N")], [left, left, right],
                     [left, right.replace("640x480", "800x600")], [left, left[:-1], right]):
        rows = "\n".join(report(boundary))
        assert "sonra=??????" in rows and "geri_dönüş=?" in rows and "kesinti=3 geri_dönüş=6" not in rows, rows
    assert list(report([left[:-1], left + " end=3"])) == ["Geçersiz NR penceresi=2"]
    assert not any("kesinti=1" in row for row in report([trace(3, "03U03G03N")]))
    cuts = [row for row in report([trace(64, "03N" * 64)]) if "kesme=" in row]
    assert len(cuts) == 64 and "önce=??" in cuts[0] and "sonra=??????" in cuts[-1]
    for case in ([trace(5, "23R31N")], [trace(4, "23R"), trace(5, "31N")]):
        rows = "\n".join(report(case))
        assert "kesinti=4 geri_dönüş=?" in rows and "sonra=??????" in rows, rows
    restart = [trace(104, "23R"), trace(1, "21N"), trace(8, "21N"*7), trace(72, "21N"*64)]
    rows = "\n".join(report(restart))
    assert "Geçersiz" not in rows and "kare=72" in rows and "geri_dönüş=?" in rows, rows
    rows = "\n".join(report([left+" stream=1", right+" stream=2"]))
    assert "sonra=??????" in rows and "geri_dönüş=?" in rows
    assert "Geçersiz NR" in "\n".join(report([left+" stream=1",left+" stream=1"]))
    shown = queue.replace('stage=queue', 'stage=present queued=240 stream=1').replace("generated=0", "generated=120")
    rows = list(report([queue, shown, shown.replace('stream=1','stream=2')]))
    assert len(rows)==3 and 'üretilen_FPS=100.00' in rows[1] and 'kuyruk_FPS=200.00' in rows[1], rows
    assert "Geçersiz FPS" in next(report([shown.replace('queued=240','queued=119')]))
    assert not list(report(["unrelated"]))
    print("PASS karsilastir221")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("logs", nargs="*", type=history["local_path"], metavar="GÜNLÜK")
    cli.add_argument("--self-test", action="store_true", help="Yerleşik sınamaları çalıştırır.")
    args = cli.parse_args()
    if args.self_test:
        test()
    elif not args.logs:
        cli.error("En az bir yerel günlük gerekli.")
    if args.logs:
        print("Dosya, oturum ve sağlayıcı değişiminde ölçümler ayrılır. XeFG SDK raporunu, OpenFG present başarılı sunumları, queue kuyruğa "
              "teslim edilen kareleri sayar. Fiziksel gösterim ölçülmez.")
        print("Gerçek FPS ve kare süreleri tüm geçerli pencereleri kapsar. Diğer hızlar yalnız tam pencerelerdendir.")
        print("NR kesmeleri sahne sıfırlamasını gösterir. N güncel, R kayıt yok, C tüketici reddi, "
              "U doğrulanamadı, G yalnız rehber, ? veri yok. Kesinti R veya C ile başlar. İlk N dönüşü doğrular.")
    for i, path in enumerate(args.logs, 1):
        print(f"--- {i}. günlük ---")
        found = False
        try:
            for row in report(history["records"](path)):
                print(row)
                found = True
        except (OSError, ValueError):
            cli.error(f"{i}. günlük okunamıyor.")
        if not found:
            print("Tanınan ölçüm bulunamadı.")
