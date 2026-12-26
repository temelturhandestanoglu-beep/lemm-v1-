"""Lemmylevni 2.1.19/20. Read local logs separately in file order, never join by wall clock.
Example: python tools/incele220.py OptiScaler.log dx9-host.log --start 23:04:54 --end 23:05:09
The filter includes both end seconds and uses the time the summary was printed.
"""
import argparse
from collections import Counter
from pathlib import Path
import re
import runpy

history = runpy.run_path(str(Path(__file__).with_name("history217.py")))
stamp = history["stamp"]
day = history["DAY"]


def trace(line):
    # Check the redundant totals before interpreting anything from a partial or corrupt window.
    fields = dict(history["PAIR"].findall(line))
    n, low, end = (history["number"](fields, key) for key in ("n", "ready_lt300", "end"))
    frames = fields["frames"]
    if not 1 <= n <= 64 or low > n or end < n or not re.fullmatch(r"(?:[0-9a-f]{2}[NRCUG]){%d}" % n, frames):
        raise ValueError
    tally = Counter(frames[2::3])
    for key, actual in (("current", tally["N"]), ("missing", tally["R"] + tally["C"]), ("unconfirmed", tally["U"])):
        if history["number"](fields, key) != actual:
            raise ValueError
    for i in range(0, len(frames), 3):
        mask = int(frames[i:i+2], 16)
        tally["scene"] += bool(mask & 2)
        tally["cut_with_current"] += bool(mask & 2 and frames[i+2] == "N")
        tally["cut_unconfirmed"] += bool(mask & 2 and frames[i+2] == "U")
        tally["f5"] += bool(mask & 32)
        tally["no_motion"] += not (mask & 1)
        tally["scene_missing"] += bool(mask & 2 and frames[i+2] in "RC")
        tally["flow_back"] += bool(mask & 4)
        tally["grid"] += bool(mask & 8)
        tally["restart"] += bool(mask & 16)
    tally.update(n=n, low=low)
    return tally, end


def model_tag(line):
    # Old timing lines can follow the announcement of the NEXT model. Never infer their owner.
    tag = re.search(r"\bsession=(\d+) model=([A-Za-z0-9_.-]+) model_size=(\d+x\d+) samples=(\d+)", line)
    if tag:
        return f" ağ_oturumu={tag[1]} ölçülen={tag[2]} ağ_boyutu={tag[3]} örnekler={tag[4]}"
    return " ölçülen=belirsiz"


def late_window(line):
    f = dict(history["PAIR"].findall(line))
    def value(k):
        return history["number"](f, k)

    n = value("n")
    if (not 1 <= n <= 3600 or value("held") + value("probe") > n or value("end") < n
            or value("late") > min(value("held"), value("low")) or max(value("low"), value("cooling")) > n
            or value("x") > 15 or value("menu") > 1 or value("fg") > 1
            or f["backoff"] not in ("none", "late", "reading", "timeout", "tight")
            or f["reason"] not in ("held", "probe", "fast", "window", "room", "late", "reading", "timeout", "tight")):
        raise ValueError
    return (f'son={value("end")} FG={value("fg")} çarpan={value("x") or "?"} menü={value("menu")} '
            f'tutma={value("held")}/{n} ön_deneme={value("probe")} tutma_us/kare={value("hold_us")} '
            f'deneme_us/kare={value("probe_us")} host_bekleme_us={value("wait_us")} hazır_us={value("ready_us")} '
            f'hazır<300us={value("low")} geç={value("late")} geri_çekilme={value("cooling")} '
            f'son_durum={f["reason"]} geri_çekilme_nedeni={f["backoff"]} kalan_kare={value("remaining")} atlanan_pencere={value("skipped")}')


def report(lines, start=0, end=86399):
    prev = None
    session = 0
    total = Counter()

    def summary():
        return (f'NR n={total["n"]} güncel={total["N"]} kayıt_yok={total["R"]} tüketici_ret={total["C"]} '
                f'doğrulanamadı={total["U"]} yalnız_rehber={total["G"]} hazır<300us={total["low"]} '
                f'kesme={total["scene"]} kesme_ve_eksik={total["scene_missing"]} hareket_dönüş={total["flow_back"]} '
                f'kesmede_güncel={total["cut_with_current"]} kesmede_belirsiz={total["cut_unconfirmed"]} '
                f'F5={total["f5"]} hareketsiz_rehber={total["no_motion"]} '
                f'ızgara={total["grid"]} yeniden_etkin={total["restart"]}')

    for line in lines:
        now = stamp(line)
        if now is None:
            continue
        if ("OptiScaler v" in line and line.endswith(" loaded")) or " for game " in line and "OptiScaler.dll loaded" in line:
            prev = None
            if total:
                yield summary()
                total.clear()
        start_x86 = re.search(r"host (\d+) starting for window ", line)
        if start_x86:
            session += 1
        if (now // 1000000 - start) % 86400 > (end - start) % 86400:
            continue
        t = line.lstrip("[")[:8]
        x86 = f"{t} oturum={session or '?'}"
        if start_x86:
            yield f"{x86} host_başlat={start_x86[1]}"
        elif "LemmyLate220 " in line:
            try:
                yield f"{x86} {late_window(line)}"
            except (KeyError, ValueError):
                yield f"{x86} geçersiz gecikme penceresi"
        elif m := re.search(r"late start (on|off|unavailable)\b", line):
            detail = (" Pipelined=false" if "Pipelined=false" in line else
                      " işaret_veya_zamanlayıcı_yok" if "nothing is held" in line else "")
            yield f"{x86} gecikme={m[1]}{detail}"
        elif m := re.search(r"late start: (held|let go) from frame (\d+) \((\d+)\)", line):
            yield f"{x86} karar={m[1]} kare={m[2]} geçiş={m[3]}"
        elif m := re.search(r"INSERT acknowledged open=([01])", line):
            yield f"{x86} INSERT={m[1]}"
        elif m := history["BUILD"].search(line):
            yield f"{t} sürüm={m[1]} derleme={m[2]}"
        if m := re.search(r"frame (\d{1,19}) presented \((\d{1,19}) so far\) at interval (\d+), Present ([0-9a-fA-F]+), menu ([01]), frame generation ([01])", line):
            frame, count, interval, result, menu, fg = m.groups()
            count = int(count)
            valid = int(frame) == count and result == '00000000'
            if valid and prev:
                n, last, old = prev
                dt = (now - last) % day
                if count > n and 0 < dt < day // 2:
                    change = " uçlar_farklı" if old != (interval, menu, fg) else ""
                    yield f"{t} host={n}..{count} kaynak_FPS={(count-n)*1e6/dt:.2f} son_menü={menu} son_FG={fg} aralık={interval}{change}"
            prev = (count, now, (interval, menu, fg)) if valid else None
        elif "LemmyTrace220 " in line:
            try:
                c, last = trace(line)
            except (KeyError, ValueError):
                yield f"{t} geçersiz NR penceresi"
                continue
            total.update(c)
            if c["R"] or c["C"] or c["scene"] or c["grid"] or c["flow_back"] or c["restart"]:
                yield (f'{t} son={last} n={c["n"]} kesme={c["scene"]} hareket_dönüş={c["flow_back"]} '
                       f'ızgara={c["grid"]} yeniden_etkin={c["restart"]} eksik={c["R"]+c["C"]} doğrulanamadı={c["U"]}')
        elif "LemmyModel220 " in line or "LemmyGrid220 " in line or "LemmyGridDecision220 " in line:
            fields = dict(history["PAIR"].findall(line))
            keys = ("session", "id", "event", "requested", "building", "current", "size", "target",
                    "effective", "calls", "ms", "hold", "reason")
            if "event" in fields or "hold" in fields:
                tag = "ağ" if "LemmyModel220 " in line else "odak"
                yield f"{t} {tag} " + " ".join(f"{k}={fields[k]}" for k in keys if k in fields)
        elif m := re.search(r"(?:LemmyRGB10 skip reason=|10-bit without confirmed full-range SDR \(reason=)([^)\s]+)", line):
            yield f"{t} RGB10_atlandı={m[1]}"
        elif "LemmyTiming220 " in line:
            m = re.search(r"jobs=(\d+) size=(\d+x\d+) reset=([01]) dispatches=(\d+) sample=(\d+) network_ema_ms=(\d+\.\d+) total_ema_ms=(\d+\.\d+)", line)
            if not m:
                yield f"{t} geçersiz zaman kaydı"
            elif m[5] != '0':
                yield f"{t} iş={m[1]} boyut={m[2]} sıfırla={m[3]} çağrı={m[4]} örnek={m[5]} ağ_EMA_ms={m[6]} toplam_EMA_ms={m[7]}" + model_tag(line)
        elif "NR perf per thread" in line:
            costs = [f"{key}_ms={int(avg)/1000:.3f}({n})" for key, n, avg in
                     re.findall(r"\b(gpu|wait|lock|record)=(\d+)/(\d{1,12})/\d+/\d+", line) if n != '0']
            if costs:
                yield f"{t} önceki pencere " + " ".join(costs)
        elif change := history["changes"](line):
            k, v = change
            yield f"{t} {dict(menu='menü', fg='XeFG', x='XeFG_çarpan').get(k,k)}={v}"
        elif m := re.search(r"XeFG pacing: (\d+)X, real frame [\d.]+ ms \(([\d.]+) fps\)", line):
            yield f"{t} XeFG={m[1]}x kaynak_FPS={m[2]}"
        elif m := re.search(r"OpenFG pacer: last [\d.]+ s: ([\d.]+) presents/s \(([\d.]+) real/s, (\d+) generated", line):
            row = f"{t} OpenFG sunum_FPS={m[1]} kaynak_FPS={m[2]} üretilen={m[3]}"
            for key, pattern in (
                ("pencere_s", r"last ([\d.]+) s:"), ("GPU_tutma_toplam_ms", r"game held for the GPU ([\d.]+) ms"),
                ("GPU_bekleme_toplam_ms", r"GPU wait ([\d.]+) ms"), ("geç_kuyruk", r"game queue late (\d+)"),
                ("hazır_değil", r"generated not ready (\d+)"), ("atılan", r"\bdropped (\d+)"),
                ("kayıp_gerçek", r"(\d+) real lost"), ("geç_gerçek", r"(\d+) late\)"),
            ):
                if found := re.search(pattern, line):
                    row += f" {key}={found[1]}"
            yield row
        elif m := re.search(r"OpenFG pacer: (\d{1,2}) generated frames per real one", line):
            yield f"{t} OpenFG_çarpan={int(m[1])+1}"
        elif m := re.search(r"OpenFG timing: real ([\d.]+) ms, generated ([\d.]+) ms/frame, count (\d+)", line):
            yield f"{t} OpenFG gerçek_ms={m[1]} üretilen_ms={m[2]} adet={m[3]}"
        elif m := re.search(r"late start: (\d+) of (\d+) frames held, ([\d.]+) ms a frame, then waited ([\d.]+) ms for the host, ready ([\d.]+) ms before the card was free, (\d+) too late", line):
            yield f"{x86} tutma={m[1]}/{m[2]} tutma_ms={m[3]} host_bekleme_ms={m[4]} hazır_ms={m[5]} geç={m[6]}"
        elif m := re.search(r"\bbuilding (CC_[A-Z_0-9]+)(?: \([^)]*\))? at (\d+x\d+), VkFormat (\d+)", line):
            yield f"{t} hazırlanan={m[1]} boyut={m[2]} biçim={m[3]}"
        elif m := re.search(r"\[nr\] network (CC_[A-Z_0-9]+)\b", line):
            yield f"{t} yüklenen={m[1]}"
        elif m := re.search(r"NR cache: ACO hits=(\d+) miss=(\d+) invalid=(\d+) rejected=(\d+) rebuilt=(\d+) saved=(\d+) write_failed=(\d+)", line):
            yield (f"{t} ACO_isabet={m[1]} eksik={m[2]} bozuk={m[3]} reddedilen={m[4]} "
                   f"yeniden_derlenen={m[5]} saklanan={m[6]} yazma_hatası={m[7]}")
        elif m := re.search(r"network ready at (\d+x\d+)(?: \([^)]*\))? in ([\d.]+) s", line):
            yield f"{t} ağ={m[1]} hazırlık_s={m[2]}"
        elif m := re.search(r"network-only average ([\d.]+) ms", line):
            yield f"{t} oturum_ağ_ms={m[1]}" + model_tag(line)
        elif m := re.search(r"NR Present: output resumed after (\d+) missing calls, (\d+) ms", line):
            yield f"{t} NR_dönüş eksik_çağrı={m[1]} süre_ms={m[2]}"
    if total:
        yield summary()


def clock(s):
    t = stamp(s + ".000 ")
    if t is None or len(s) != 8:
        raise argparse.ArgumentTypeError("SS:DD:SS")
    return t // 1000000


def test():
    host = "frame {0} presented ({0} so far) at interval 0, Present 00000000, menu {1}, frame generation 1"
    tr = "00:00:01.000 LemmyTrace220 end=5 n=5 current=1 missing=2 unconfirmed=1 ready_lt300=2 frames=03N03R09C05U10G"
    rows = ["23:59:55.000 " + host.format(600, 1), "00:00:05.000 " + host.format(1200, 0),
            "[00:00:01.012] NR perf per thread wait=1/300/300/0 gpu=2/16485/22800/2",
            "[00:00:01.020] XeFG_Dx12::Run SetEnabled: true, result: XEFG_SWAPCHAIN_RESULT_SUCCESS",
            "00:00:01.022 Interpolation count changed 1 -> 2", "00:00:01.031 menu visibility changed 1 -> 0",
            "00:00:01.024 OpenFG pacer: last 5.0 s: 120 presents/s (60 real/s, 300 generated, 300 real shown",
            "00:00:01.025 late start: 0 of 3600 frames held, 0.00 ms a frame, then waited 1.22 ms for the host, ready 0.25 ms before the card was free, 0 too late",
            "00:00:01.028 LemmyTiming220 frame=120 input=1 source=1 jobs=120 size=16x16 reset=0 dispatches=1 sample=119 network_ema_ms=8.000 total_ema_ms=9.705",
            "00:00:01.030 network ready at 16x16 (model 16x16, up to 2 passes) in 20.7 s",
            "00:00:06.001 network-only average 99.99 ms", tr, tr[:-1], tr.replace("missing=2", "missing=1")]
    text = "\n".join(report(rows, clock("23:59:55"), clock("00:00:05")))
    for expected in ("kaynak_FPS=60.00", "uçlar_farklı", "gpu_ms=16.485", "wait_ms=0.300", "XeFG=on",
                     "XeFG_çarpan=3", "menü=0", "OpenFG sunum_FPS=120", "tutma=0/3600", "ağ_EMA_ms=8.000",
                     "toplam_EMA_ms=9.705", "hazırlık_s=20.7", "NR n=5", "kesme_ve_eksik=1", "hazır<300us=2"):
        assert expected in text, expected
    assert "99.99" not in text and text.count("geçersiz NR") == 2
    assert not list(report([rows[0], "00:00:00.001 host 1 for game 2, OptiScaler.dll loaded", rows[1]]))
    builds = "\n".join(report([
        "23:02:54.256 [mochizuki] building CC_SILVER_AARDWOLD_OPTIMIZED (layers: quality) at 2560x1440, VkFormat 37",
        "23:02:54.552 [nr] network CC_SILVER_AARDWOLD_OPTIMIZED (caller)",
        "23:03:11.403 [mochizuki] NR cache: ACO hits=2 miss=32 invalid=0 rejected=0 rebuilt=32 saved=32 write_failed=0",
    ]))
    assert "yeniden_derlenen=32" in builds and "biçim=37" in builds and "yüklenen=CC_SILVER_AARDWOLD_OPTIMIZED" in builds
    probe = "LemmyTrace220 end=3 n=3 ready_lt300=1 current=1 missing=1 unconfirmed=1 frames=23N02U03R"
    c, _ = trace(probe)
    assert c["scene"] == 3 and c["cut_with_current"] == c["cut_unconfirmed"] == c["scene_missing"] == 1
    assert c["f5"] == 1 and c["no_motion"] == 1
    print("PASS incele220")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("logs", nargs="*", type=history["local_path"])
    cli.add_argument("--start", type=clock, default=0)
    cli.add_argument("--end", type=clock, default=86399)
    cli.add_argument("--self-test", action="store_true")
    args = cli.parse_args()
    if args.self_test:
        test()
    elif not args.logs:
        cli.error("Günlük gerekli.")
    if args.logs:
        print("Dosyalar bağımsız. Saatler özetin yazıldığı anı gösterir. Host FPS iki örneğin ortalamasıdır.")
        print("GPU birleşik süredir. EMA gecikmeli ölçümdür. Farklar doğrudan bekleme veya giriş gecikmesi ölçümü değildir.")
    for index, path in enumerate(args.logs, 1):
        print(f"--- {index} ---")
        found = False
        try:
            for record in report(history["records"](path), args.start, args.end):
                found = True
                print(record)
        except (OSError, ValueError):
            cli.error(f"{index}. günlük okunamıyor.")
        if not found:
            print("Bu aralıkta tanınan kayıt yok.")
