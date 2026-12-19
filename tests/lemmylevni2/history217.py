"""Offline history reader. Pass --logs DIR to check the four 2.1.16 sessions as well."""
import argparse
import contextlib
import io
import json
import runpy
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/history217.py"
HEADER = "[23:59:58.123456] [W] OptiScaler v0.7.2-opennr+lemmylevni-2.1.17-dev (1234567) (build) loaded"
SECRET = r"C:\Users\NoSharing\PrivateInstall"
RAW = f"""{HEADER}
[23:59:58.123457] [I] Setting DllPath to {SECRET}\\OptiScaler
[23:59:58.123458] [I] CheckQuirks Game's Exe: NeverExport.exe
[23:59:58.123459] [I] CheckQuirks Game Version: 1.2
[23:59:58.123460] [I] CheckQuirks Game Engine: Unreal
[23:59:58.123461] [I] DlssNr.Enabled: true
[23:59:58.123462] [I] hkD3D12CreateDevice Adapter Desc: AMD Radeon XX
[23:59:58.123463] [I] MochizukiBackend::EnsureSession mochizuki: runtime directory={SECRET}
[23:59:58.123464] [I] XeFG_Dx12::Dispatch Interpolation count changed -1 -> 3
[23:59:58.123465] [I] XeFG_Dx12::Activate SetEnabled: true, result: XEFG_SWAPCHAIN_RESULT_SUCCESS (0)
[00:00:02.000000] [I] NR perf per thread gpu=1/1000/1000/0
[00:00:03.000000] [I] NR perf per thread gpu=3/5000/8000/1
[00:00:28.200000] [I] LemmyFrame213 series=XeFG-input n=5 p99_upper_us=162500 over50ms=4 gap_us=162500 dropped_total=0
[00:00:41.000000] [I] XeFG_Dx12::Deactivate SetEnabled: false, result: XEFG_SWAPCHAIN_RESULT_SUCCESS (0)
[00:00:58.300000] [I] LemmyFrame213 series=XeFG-input n=20 p99_upper_us=72000 over50ms=1 gap_us=72000 dropped_total=3
[00:01:00.000000] [I] LemmyFrame213 series=NR-SR-call n=30 p99_upper_us=80000 over50ms=1 gap_us=80000 dropped_total=3
[00:01:05.000000] [I] LemmyFrame213 series=UnknownLeak n=5 over50ms=2
"""
EVENT = ("[00:01:04.000000] [I] LemmyHitch217 series=XeFG-input epoch=1 prev_id=1235432 id=1235433 "
         "start_us=1000000 end_us=1072000 gap_us=72000 sync_us=30000000 sync_qpc=300000000 qpc_freq=10000000 "
         "sync_error_us=1 prev_nr_us=0 prev_gpu_slot_us=0 prev_submit_offset_us=0 nr_us=0 wait_us=0 "
         "lock_us=0 alloc_us=0 record_us=0 model_us=0 gpu_slot_us=0 xefg_submit_offset_us=0 "
         "dropped_total=3 lost_events=1 phase=active\n")
MOCHI = f"""23:59:58.122 [mochizuki] ACO: the network runs ACO's machine code from {SECRET}\\dlssnr-amd\\aco
23:59:58.187 [mochizuki] Vulkan device 0 on the adapter: AMD Radeon XX, driver AMD proprietary driver (26.12.1 (LLPC)), driverVersion 0x008001A8, Vulkan 1.4.367
23:59:59.905 [mochizuki] network ready at 1708x960 in 1.7 s
00:00:10.007 [mochizuki] session end: float cache adaptive=1 hits=73 misses=1 stores=74 evictions=0 pressure_evictions=0 expired=0 size_rejects=0 cold_rejects=0 checks=147 low=0 unknown=0 peak_bytes=9000 resident_bytes=9000
"""


def run(*args, fail=False):
    r = subprocess.run([sys.executable, "-I", "-B", TOOL, *args], capture_output=True, encoding="utf8")
    assert not any(s in r.stdout + r.stderr for s in
                   ["NeverExport", "PrivateInstall", "NoSharing", "UnknownLeak", "1235433", "Traceback"]), r.stderr
    if fail:
        assert r.returncode != 0, r.stdout
        return
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def synthetic():
    with tempfile.TemporaryDirectory() as tmp:
        opt, mochi, db = [Path(tmp) / p for p in ("o.log", "m.log", "h.sqlite3")]
        args = ["--opti", opt, "--mochi", mochi, "--db", db]
        mochi.write_text(MOCHI, encoding="utf8")
        first = RAW.replace("2.1.17-dev", "2.1.16").replace("23:59:58.123456", "23:59:58.099000")
        raw = first + RAW + EVENT * 2 + EVENT.replace("72000 sync", "72001 sync")
        opt.write_text(raw, encoding="utf8")
        m = run(*args)
        assert m["version"] == "2.1.17-dev" and m["engine"] == "Unreal" and m["api"] == "DX12"
        assert m["gpu"]["mean_us"] == 4000 and m["gpu"]["n"] == 4
        assert m["mochi"]["cache"]["hits"] == 73
        x = m["series"]["XeFG-input"]
        assert (x["intervals"], x["over50"], x["after_startup_over50"]) == (25, 5, 1)
        assert x["phases"]["transition"]["over50"] == 1
        assert m["series"]["NR-SR-call"]["intervals"] == 30
        assert m["events"]["XeFG-input"]["active"] == 1 and m["lost_events"] == 1
        assert m["dropped"] == 3 and m["invalid"] >= 2
        assert run(*args)["session"] == m["session"]
        assert len(run("--db", db, "--list")) == 1
        older = run(*args, "--from-end", "2")
        assert older["profile"] != m["profile"] and older["environment"] == m["environment"]
        assert len(run("--db", db, "--list")) == 2
        for a, b in (("26.12.1", "26.12.2"), ("Radeon XX", "Radeon YY")):
            mochi.write_text(MOCHI.replace(a, b), encoding="utf8")
            other_hw = run("--opti", opt, "--mochi", mochi)
            assert other_hw["profile"] != m["profile"] and other_hw["environment"] != m["environment"]
        no_aco = MOCHI.split("\n", 1)[1] + f"23:59:58.490 unpacking weights from {SECRET}\\dlssnr-amd\\model\n"
        mochi.write_text(no_aco, encoding="utf8")
        assert run("--opti", opt, "--mochi", mochi)["profile"] == m["profile"]
        mochi.write_text(MOCHI * 2, encoding="utf8")
        assert run("--opti", opt, "--mochi", mochi)["mochi"] == {"unmatched": True}
        mochi.write_text(MOCHI, encoding="utf8")
        for a, b in (("PrivateInstall", "OtherInstall"), ("Version: 1.2", "Version: 1.3"),
                     ("(1234567)", "(abcdef9)")):
            opt.write_text(raw.replace(a, b), encoding="utf8")
            assert run("--opti", opt, "--mochi", mochi)["profile"] != m["profile"]
        mochi.write_text(MOCHI, encoding="utf8")
        opt.write_text(RAW, encoding="utf8")
        assert run("--opti", opt)["profile"] is None
        run("--db", db, "--list", "--opti", opt, fail=True)
        run("--opti", opt, "--db", opt, fail=True)
        assert opt.read_text() == RAW
        other = Path(tmp) / "other.sqlite3"
        with sqlite3.connect(other) as conn:
            conn.execute("CREATE TABLE other(t text)")
        before = other.read_bytes()
        run("--opti", opt, "--db", other, fail=True)
        assert before == other.read_bytes()
        assert b"NoSharing" not in db.read_bytes()
        etw = Path(tmp) / "trace.txt"
        event = EVENT.rstrip() + " pid=66\n"
        create = ("[00:01:05.123456] [I] LemmyCreate217 pid=66 api=committed origin=exe n=20 failed=0 "
                  "over2ms=2 ticks=190000 peak_start=10020000 peak_end=10120000 qpc_freq=10000000 dropped_total=2\n")
        opt.write_text(RAW + event * 2 + create, encoding="utf8")
        trace = ("D3D12Trace217 pid=66 qpc_freq=10000000 lost=0\n155 65 10100000 0\n"
                 "156 65 10300000 0\nD3D12End217 count=2\n")
        etw.write_text(trace, encoding="utf8")
        trace_db = Path(tmp) / "etw.sqlite3"
        result = run("--opti", opt, "--etw", etw, "--db", trace_db)
        assert result["creation"]["resource_calls"] == 20
        assert result["creation"]["pso_over_2ms"] == 1
        assert result["creation"]["overlap_by_series"] == {"XeFG-input": 1}
        assert result["creation"]["etw_status"] == "complete"
        etw.write_text(trace.replace("lost=0", "lost=2"), encoding="utf8")
        assert run("--opti", opt, "--etw", etw)["creation"]["etw_status"] == "trace_loss"
        run("--opti", opt, "--etw", etw, "--db", trace_db, fail=True)
        assert run("--db", trace_db, "--list") == [result]
        assert run("--opti", opt)["creation"]["etw_status"] == "not_recorded"
        # Simulated 15s polls. Only one write while stable, then update the same session when the tail is appended.
        watcher = runpy.run_path(str(TOOL))["watch"]
        params = argparse.Namespace(opti=opt, mochi=mochi, host=None, transfer=None,
                                    etw=None, from_end=1, db=Path(tmp) / "mon.sqlite3")
        output = io.StringIO()
        calls = []
        def wait(seconds):
            calls.append(seconds)
            if len(calls) == 3:
                opt.write_text(opt.read_text() + "[00:02:00.000000] [I] Unloading OptiScaler\n", encoding="utf8")
            elif len(calls) == 6:
                raise KeyboardInterrupt
        with contextlib.redirect_stdout(output), contextlib.suppress(KeyboardInterrupt):
            watcher(params, wait)
        assert len(output.getvalue().splitlines()) == 2 and calls == [15] * 6
        archived = run("--db", params.db, "--list")
        assert len(archived) == 1 and archived[0]["duration_ms"] > 120000
        opt.write_text("unrecognized\n", encoding="utf8")
        run("--opti", opt, fail=True)
        run("--opti", r"\\NoSharing\x\o.log", fail=True)
        print("PASS 217 history isolation, privacy, appended sessions, midnight, malformed records, duplicate events")


def supplied(folder):
    def find(pattern):
        path, = folder.glob(pattern)
        return path
    games = set()
    for opt, mochi, gpu, intervals, gaps, dx9 in [(1540, 1539, 5708, 5542, 10, 0),
                                                 (1554, 1554, 50612, 19981, 16, 52200),
                                                 (1610, 1610, 17008, 17134, 47, 0),
                                                 (1623, 1624, 11428, 6639, 8, 11400)]:
        args = ["--opti", find(f"Opti*{opt}*"), "--mochi", find(f"moch*{mochi}*")]
        if dx9:
            tr = "dx9-transfer.log" if opt == 1554 else "dx9-transfer(1).log"
            args.extend(["--host", find(f"dx9-host*{opt}*"), "--transfer", find(tr)])
        m = run(*args)
        assert m["version"] == "2.1.16" and m["gpu"]["n"] == gpu and m["profile"]
        games.add(m["game"])
        x = m["series"]["XeFG-input"]
        assert x["intervals"] == intervals and x["over50"] == gaps
        if dx9:
            assert m["dx9"]["proxy"]["n"] == dx9 == m["dx9"]["host"]["n"]
            if opt == 1554:
                assert m["dx9"]["host_fps"]["interval=0,fg=1"] == {"windows": 25, "median": 72.003}
            else:
                assert m["dx9"]["host_fps"]["interval=1,fg=1"] == {"windows": 5, "median": 65.782}
        if opt == 1610:
            assert m["mochi"]["format_changes"] == 74 and m["mochi"]["hits_min"] == 64
            assert m["engine"] == "Unreal" and x["after_startup_over50"] == 5
            assert x["phases"]["steady"]["over50"] == 5 and x["joined"] == 0
            assert x["phases"]["transition"]["intervals"] == 2429 and x["since_last_summary_ms"] == 13492
            assert m["source_fps"]["3"]["median"] == 43.6 and m["source_fps"]["4"]["median"] == 36
        print("PASS real 216 log analysis", gpu, intervals, gaps, dx9)
    assert len(games) == 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--logs", type=Path)
    logs = parser.parse_args().logs
    synthetic()
    if logs:
        supplied(logs)
