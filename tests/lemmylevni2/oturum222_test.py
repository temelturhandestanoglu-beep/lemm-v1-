"""Test offline rules with verified clean, broken and boundary fixtures. No game or network."""
import contextlib
from collections import Counter
import csv
import io
import json
from pathlib import Path
import runpy
import tempfile

api = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tools" / "oturum222.py"))
MAIN, CRASH, MZ, AMD, PROXY, HOST, TRANSFER, EXTRA = api["FILES"]
totals = dict(cases=0, expected=0, detected=0, false_positive=0, missed=0)
ids = Counter()


def event(kind, t=1000, phase="active", **values):
    r = dict(pid=32, session=9, event=kind, phase=phase, t_ms=t)
    if kind in ("nr", "fg", "origin", "queue"):
        r.update(generation=3, provider="OpenFG")
    return {**r, **values}


def fixture(want="", samples=(), logs=None, sha=None):
    totals["cases"] += 1
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        out = folder / "readout"
        if samples:
            (folder / EXTRA).write_text("".join(json.dumps(r) + "\n" for r in samples), encoding="utf8")
        for name, data in (logs or {}).items():
            (folder / name).write_bytes(data.encode())
        with contextlib.redirect_stdout(io.StringIO()):
            code = api["run"](folder, out, sha)
        findings = json.loads((out / "bulgular.json").read_text(encoding="utf8"))
        with (out / "zaman.csv").open(encoding="utf8") as src:
            rows = list(csv.DictReader(src))
        all_text = "".join(path.read_text(encoding="utf8") for path in out.iterdir())
        assert "GizliDizin" not in all_text
        expected = sorted(want.split())
        caught = sorted(r["kural"] for r in findings)
        totals["expected"] += len(expected)
        totals["detected"] += len(caught)
        totals["false_positive"] += sum((Counter(caught) - Counter(expected)).values())
        totals["missed"] += sum((Counter(expected) - Counter(caught)).values())
        assert caught == expected, (totals["cases"], expected, findings)
        assert code == (2 if "OT90" in expected else int(bool(expected))), (code, findings)
        for r in findings:
            ids[r["kural"]] += 1
            assert r["esik"] and r["gerekce"] and r["baglam"] and r["ornek"] >= 0 and "sure_ms" in r
        return rows, findings


for kind, rule in (("crash", "OT01"), ("device", "OT03")):
    fixture(rule, [event(kind)])
    fixture("", [event(kind, phase="test")])
for kind, rule, extra in (("stall", "OT02", {}), ("host", "OT05", {"game": 86})):
    for d in (4999, 5000):
        fixture(rule if d == 5000 else "", [event(kind, duration_ms=d, **extra)])
for d in (4999, 5000):
    for progress in (0, 1):
        fixture("OT04" if d == 5000 and not progress else "",
                [event("queue", 0, completed=1, pending=2), event("queue", d, completed=1+progress, pending=1)])
for kind, rule, data in (("nr", "OT06", dict(state="R")), ("fg", "OT08", dict(generated=0))):
    events = [event(kind, i*20, frame=100+i, **data) for i in range(4)]
    fixture(rule, events)
    fixture("", events[:2])
    for key, value in (("phase", "startup"), ("phase", "pause"), ("phase", "scene"),
                       ("phase", "test"), ("phase", "fallback"), ("generation", 4),
                       ("provider", "XeFG"), ("pid", 17), ("session", 8), ("frame", 109)):
        fixture("", events[:2] + [{**events[2], key: value}])
    fixture("OT90", events[:1] * 2)
    fixture("", events[:2] + [{**events[2], **(dict(state="N") if kind == "nr" else dict(generated=1))}])
model = event("model", requested="Silver", current="Small", state="active")
fixture("OT07", [model])
fixture("", [{**model, "current": "Silver"}])
fixture("", [{**model, "t_ms": 1, "state": "fallback"}, model])
fixture("OT09", [event("settings", state="no_input")])
fixture("", [event("settings", state="user")])
for age in (0, 2, 3):
    fixture("OT10" if age == 3 else "", [event("origin", frame=9, input=9, source_id=9-age)])
for t in (30000, 30001):
    fixture("OT11" if t == 30000 else "", [event("restart", i) for i in (0, 1000, t)])
for n, t, growth in ((5, 60000, 32), (6, 59999, 32), (6, 60000, 31), (6, 60000, 32)):
    samples = [event("memory", i*t//(n-1), private_mib=32+i*growth//(n-1)) for i in range(n)]
    fixture("OT12" if n == 6 and t == 60000 and growth == 32 else "", samples)
fixture("", [event("memory", 10000*i, private_mib=32+min(i, 4)*10) for i in range(10)])
for d in (50000, 50001):
    fixture("OT13" if d > 50000 else "", [event("gap", gap_us=d)])

# Formats emitted by Fault222.h, AmdBridge.cpp, FrameAudit221.h and the Mochizuki runtime.
journal = ("tick_ms=1000 pid=32 tid=12 exception=0xc0000005 module_offset=0x809 device_age_ms=unknown\r\n"
           "  890 + api=3 id=4 feature=12\r\n")
device = "tick_ms=1000 pid=32 tid=12 HRESULT=0x887a0005 GetDeviceRemovedReason=0x887a0006 device_age_ms=550\r\n"
fixture("OT90", logs={CRASH: journal})  # append-only, no link to a current process
fault = event("fault", journal_line=1)
fixture("OT14", [fault], {CRASH: journal})
fixture("OT03", [fault], {CRASH: device})
rows, _ = fixture("OT03", [{**fault, "journal_line": 3}], {CRASH: journal + device})
assert rows[1]["phase"] == "previous" and rows[2]["phase"] == "active"
fixture("OT90", [{**fault, "pid": 33}], {CRASH: journal})
fixture("OT90", [{**fault, "t_ms": 2000}], {CRASH: journal})
fixture("OT90", [fault])
for data in ("PASS\n", "", "no newline", '{"pid":3,"pid":4}\n', '{"event":"crash"}\n'):
    fixture("OT90", logs={EXTRA: data})
fixture("OT90")
fixture("OT90", logs={MAIN: "PASS\n"})
fixture("OT90", logs={MAIN + ".1": "PASS\n"})
fixture("OT90", logs={MAIN: "10:00:05.000 LemmyTrace220 n=1"})

header = "[10:00:00.000000] [I] OptiScaler v0.7.2-lemmylevni-2.1.22 (63312fbb) loaded\n"
start = "[10:00:00.101] [I] currentPid:32 targetPid:86\n"
stamp = "[10:00:04.000] [I] "
fg = "LemmyCompare221 provider=XeFG real=120 generated=0 unknown=0 us=1200000 p99_us=10000 stage=sdk stream=2\n"
enabled = "[10:00:01.120] XeFG_Dx12::Enable SetEnabled: true, result: XEFG_SWAPCHAIN_RESULT_SUCCESS\n"
fixture("OT08", logs={MAIN: header + enabled + stamp + fg})
fixture("", logs={MAIN: header + stamp + fg})  # No active state
fixture("", logs={MAIN: header + stamp + fg}, sha="63312fbb6eed0e4ce8f803119dc171c88f5ac9be")
fixture("OT90", logs={MAIN: header + stamp + fg}, sha="9532cdcd5d791e10b106ff6b1c886a3a044bd35a")
fixture("OT90", logs={MAIN: stamp + fg}, sha="63312fbb6eed0e4ce8f803119dc171c88f5ac9be")
fixture("", logs={MAIN: header + enabled + stamp + fg.replace("unknown=0", "unknown=1")})
fixture("OT90", logs={MAIN: header + stamp + fg + stamp + fg})
fixture("OT04", logs={MAIN: header + stamp + "AMD neural: source=gpu-stall enabled=false held_ms=6000 x\n"})
fixture("OT06", logs={MAIN: header + stamp +
        "NR pre-SR: enabled=true no-output reason=lost calls=4 elapsed_ms=620 failed_ms=250 status=x\n"})
fixture("OT03", logs={MAIN: header + stamp + "Device removed reason: DXGI_ERROR_DEVICE_HUNG\n"})
gap = "LemmyHitch217 series=XeFG-input epoch=1 id=11 start_us=1 end_us=50002 gap_us=50001 dropped_total=0 lost_events=0 phase=active pid=32\n"
fixture("OT13", logs={MAIN: header + stamp + gap})
fixture("", logs={MAIN: header + stamp + gap.replace("phase=active", "phase=startup")})
frame = "LemmyFrame213 series=XeFG-input n=100 peak_id=11 over50ms=1 gap_us=50001 dropped_total=0\n"
windows = header + stamp + frame + "[10:00:29.345] " + frame
fixture("", logs={MAIN: header + stamp + frame})
fixture("OT13", logs={MAIN: windows})
fixture("OT13", logs={MAIN: windows + "[10:00:29.346] " + gap})
fixture("OT13 OT90", logs={MAIN: windows + "[10:00:29.345] " + frame})
for delay in (4999, 5000):
    msg = f"OpenFG stall: a Present on thread 1 has been running {delay} ms, call stacks follow\n"
    fixture("OT02" if delay == 5000 else "", logs={MAIN: header + stamp + msg})

trace = "LemmyTrace220 end=3 size=128x72 n=3 current=0 missing=3 unconfirmed=0 ready_lt300=0 frames=01R01C01R stream=12\n"
fixture("OT06", logs={MAIN: header + stamp + trace})
fixture("", logs={MAIN: header + stamp + trace.replace("01C", "03C")})
fixture("OT90", logs={MAIN: header + stamp + trace.replace("missing=3", "missing=1")})
record = "10:00:05.101 [mochizuki] LemmyModel220 session=6 event=active requested=CC_SILVER building=none current=CC_SMALL size=4x4 reason=installed\n"
fixture("OT07", logs={MZ: record})
fixture("", logs={MZ: record.replace("active", "fallback") + record})
fixture("OT07", logs={MZ: record.replace("active", "fallback").replace("session=6", "session=4") + record})
timing = "10:00:01.105 [mochizuki] LemmyTiming220 frame=12 input=12 source=9 session=1 model=CC_SMALL\n"
fixture("OT10", logs={MZ: timing})
fixture("", logs={MZ: timing.replace("source=9", "source=10")})
fixture("OT03", logs={MZ: "10:00:01.105 [mochizuki] error (device lost): VK\n"})
fixture("OT11", logs={PROXY: "".join(
    f"{t} host {i} starting for window A\n"
    for i, t in enumerate(("23:59:58.001", "23:59:59.001", "00:00:00.021", "00:00:01.001"), 1))})
stage = "10:00:01.100 stage 1: 1024x768 format 87 through shared memory"
logs = {
    MAIN: header + start + "[10:00:00.501] EnsureSession mochizuki: runtime directory=C:\\GizliDizin\n" + stamp + fg,
    CRASH: journal,
    MZ: "10:00:01.000 [mochizuki] ACO: the network reads from C:\\GizliDizin\\dlssnr-amd\\aco\n" +
        record.replace("active", "fallback") + record,
    AMD: "1000 thread=22 OK\n",
    HOST: "10:00:00.010 host 32 for game 86, OptiScaler.dll loaded\n" + stage +
          "\n10:00:01.120 frame 1 presented (1 so far) at interval 0, Present 00000000, menu 0, frame generation 0\n",
    PROXY: "10:00:00.001 host 1 starting for window 0x9\n" + stage.replace("format", "D3D9 format") + ": ready\n",
    TRANSFER: "DX9Span217 proxy game=86 gen=1 n=600 invalid=0 ids=1-600 p95/p99/max_us=121/211/501\n"
              "DX9Frame217 proxy game=86 gen=1 id=1 hz=10000000 qpc=1/2/2/4\n"
              "DX9Frame217 host game=86 gen=1 id=1 hz=10000000 qpc=2/3/3/4\n",
}
rows, _ = fixture("", logs=logs)
assert set(r["source"] for r in rows) == set(logs)
assert all(not r["session"] for r in rows if r["source"] in (CRASH, AMD))
assert len({r["session"] for r in rows if r["phase"] != "unbound"}) == 1
assert [r["phase"] for r in rows if r["event"] == "transfer"] == ["candidate", "candidate"]
fixture("OT90", logs={**logs, TRANSFER: logs[TRANSFER] * 2})
fixture("OT90", logs={**logs, TRANSFER: logs[TRANSFER].replace("1/2/2/4", "1/2/1/4")})
old_rows, _ = fixture("", logs={**logs, MAIN: header + stamp + gap + logs[MAIN],
                              HOST: logs[HOST].replace("host 32", "host 33"),
                              MZ: record + record.replace("session=6", "session=7")})
assert not any(r["source"] in (MZ, HOST) for r in old_rows)
# host.cpp records one Present at 1, 600, 1200... and may append a trailer.
first = logs[HOST]
sample = first.splitlines(keepends=True)[-1]
next_sample = sample.replace("frame 1 presented (1", "frame 600 presented (600")
trailer = "10:00:07.005 host leaving with 0 after 600 frames\n"
pipe = "10:00:07.000 pipe closed or malformed request; leaving\n"
fixture("", logs={HOST: first + next_sample + trailer})
fixture("", logs={HOST: first + trailer.replace("600", "599")})
fixture("OT90", logs={HOST: first + trailer})
fixture("OT90", logs={HOST: first + sample})
fixture("OT90", logs={HOST: first + next_sample.partition(", menu")[0] + "\n"})
fixture("OT90", logs={HOST: first + pipe})
fixture("OT15", logs={HOST: first + next_sample + pipe + trailer.replace("with 0", "with 1")})
fixture("OT15", logs={HOST: first + first.splitlines(keepends=True)[0].replace("loaded", "missing")})
fixture("OT15", logs={HOST: first.replace("00000000", "80004005")})
fixture("", logs={HOST: first.replace("00000000", "087A0001")})  # DXGI_STATUS_OCCLUDED
for failure in ("frame 2: copy out of the game's frame did not finish", "ResizeBuffers failed 80004005",
                "cannot reach the game's pipe"):
    fixture("OT15", logs={HOST: first + "10:00:01.121 " + failure + "\n"})
fixture("OT90", logs={"OptiScaler.previous.log": header + stamp + fg})
# Partial or repeated native records do not become fresh samples.
clean_timing = timing.replace("source=9", "source=10")
fixture("OT90", logs={MZ: clean_timing * 2})
fixture("", logs={MZ: clean_timing + clean_timing.replace("session=1", "session=2")})
span = logs[TRANSFER].splitlines(keepends=True)[0]
fixture("OT90", logs={HOST: first, TRANSFER: span * 2})
fixture("", logs={HOST: first, TRANSFER: span + span.replace("proxy", "host")})
fixture("OT90", logs={HOST: first + stage + "\n"})
for failure in ("Cannot read the host swap chain description",
                "Host buffer does not match the new frame after resize",
                "D3D11CreateDevice failed 80004005",
                "OpenSharedResource failed for 0x1234",
                "CreateSwapChainForHwnd failed 80004005",
                "shared texture is 123x20 format 87, expected 124x20 format 87",
                "no adapter with the game's LUID 00000000:00000123",
                "stage 2 is for window 0000ABCD, the swap chain is on 00001234",
                "window 00000001 does not belong to the game (741)",
                "window 00000001 is not a child of the game's window"):
    fixture("OT15", logs={HOST: first + "10:00:01.121 " + failure + "\n" + trailer.replace("600", "1")})
starts = "".join(f"10:00:0{i-1}.001 host {i} starting for window 0x9\n" for i in range(1, 5))
fixture("OT11", logs={MAIN: logs[MAIN], HOST: first, PROXY: starts})
fixture("", logs={MAIN: logs[MAIN], PROXY: starts})
fixture("", logs={MAIN: logs[MAIN], HOST: first, PROXY: starts.replace("10:00", "19:49")})
fixture("", logs={MAIN: logs[MAIN], HOST: first, PROXY: starts.replace("10:00", "19:49") + logs[PROXY]})
fixture("OT90", logs={PROXY: starts.replace("host 3 ", "host 2 ")})
lost = ("10:00:02.102 host reports its device lost (reason 887A0006)\n"
        "10:00:02.102 host lost (device lost); this frame is presented natively\n")
host_lost = "10:00:02.101 frame 2: device lost, Present 887A0005, reason 887A0006\n"
fixture("OT03", logs={PROXY: logs[PROXY] + lost})
fixture("OT03", logs={HOST: first + host_lost})
fixture("OT03", logs={HOST: first + host_lost, PROXY: logs[PROXY] + lost})
fixture("", logs={MAIN: logs[MAIN], HOST: first, PROXY: (logs[PROXY] + lost).replace("10:00", "19:49")})
fixture("OT15", logs={PROXY: logs[PROXY] + "10:00:02.102 host lost (no answer to a frame); this frame is presented natively\n"})
# Native Present gaps only appear after a prior successful output (PresentExperimental.h).
outage = "NR Present: no output for 3 calls, 2560x1440, awaiting NR\n"
recovered = "NR Present: output resumed after 12 missing calls, 921 ms\n"
r, issues = fixture("OT06", logs={MAIN: header + stamp + fg + stamp + outage})
assert issues[0]["ornek"] == 3 and issues[0]["sure_ms"] is None
r, issues = fixture("OT06", logs={MAIN: header + stamp + outage + "[10:00:04.900] [I] " + recovered})
assert issues[0]["ornek"] == 12 and issues[0]["sure_ms"] == 921
assert r[-1]["event"] == "nr_resumed" and r[-1]["samples"] == "12"
fixture("", logs={MAIN: header + "[10:00:01.500] [I] " + outage})
fixture("", logs={MAIN: header + stamp + recovered})  # beginning absent, don't infer active phase
fixture("OT90", logs={MAIN: header + stamp + fg + stamp + outage.replace("3 calls", "2 calls")})
fixture("OT90", logs={MAIN: header + stamp + fg + stamp + outage.split(",")[0] + "\n"})
fixture("OT06 OT90", logs={MAIN: header + stamp + fg + (stamp + outage)*2})
fixture("OT90", logs={MAIN: header + stamp + fg + stamp + recovered.replace("921", "x")})
assert set(ids) == set(api["RULES"])
print("PASS oturum222", totals, "rules", dict(sorted(ids.items())))
