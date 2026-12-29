"""Locate the CoD2 synthetic gap using the same replay and two pinned product headers."""
import argparse
import csv
import hashlib
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = {"222": "63312fbb6eed0e4ce8f803119dc171c88f5ac9be",
           "221": "9532cdcd5d791e10b106ff6b1c886a3a044bd35a"}
PIVOT = b"                back = until = t;"
TRACE = br"""
                if (mode == Beat && (k == 999 || k == 1000 || k == 1099 || k == 1100))
                    std::fprintf(stderr, "%s,%s,%d,%.3f,%s,%lld,%lld\n", load.name, card.name, k, since,
                                 start.Reason(), (long long)start.Early(), (long long)start.After());
"""


def source(version, path):
    return subprocess.check_output(["git", "show", PRODUCT[version] + ":" + path], cwd=ROOT, timeout=30)


def replay(version, model, out, traced):
    name = version + ("-trace" if traced else "")
    output = out / (name + ".csv")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        tests = base / "tests"
        tests.mkdir()
        header = base / "tools/dx9-x86/Latency219.h"
        header.parent.mkdir(parents=True)
        header.write_bytes(source(version, "tools/dx9-x86/Latency219.h"))
        print(version, "Latency219.h", hashlib.sha256(header.read_bytes()).hexdigest())
        (tests / "latency219.cpp").write_bytes(model)
        driver = tests / "cod2_latency_audit222.cpp"
        driver.write_bytes((ROOT / "tests" / driver.name).read_bytes())
        exe = base / "replay"
        subprocess.run(["g++", "-O2", "-std=c++20", driver, "-o", exe], check=True, timeout=120)
        with output.open("xb") as stream, (out / (name + "-state.csv")).open("xb") as state:
            state.write(b"case,card,k,handed_interval_ms,reason,early_us,after_us\n")
            subprocess.run([exe], stdout=stream, stderr=state, check=True, timeout=180)
    with output.open(newline="", encoding="ascii") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 50364:
        raise RuntimeError(f"{name}: missing results")
    late = [(r["card"], int(r["gap"]), float(r["delta_ms"])) for r in rows
            if r["case"] == "aba" and r["stock_window"] == "1" and r["late"] == "1"]
    print(name, "late", late)
    return output.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    model = source("222", "tests/latency219.cpp")
    if model.count(PIVOT) != 1:
        raise RuntimeError("Unexpected reference test")
    original = replay("222", model, out, False)
    previous = replay("221", model, out, False)
    diagnostic = replay("222", model.replace(PIVOT, TRACE + PIVOT), out, True)
    if diagnostic != original or previous != original:
        raise RuntimeError("Different gap series in paired runs")
    with (out / "222-trace-state.csv").open(newline="", encoding="ascii") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 144:
        raise RuntimeError("Incomplete probe trace")
    print("PASS CoD2 synthetic pairs", hashlib.sha256(original).hexdigest())


if __name__ == "__main__":
    main()
