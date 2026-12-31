"""Offline timings. Process wall, host work and Vulkan timestamps are never added."""

import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time
from itertools import groupby

import numpy as np

from tools.common import ROOT, digest, read, safe, save

HEADER = struct.Struct("<8I4f")
MAGIC = 0x31524E4C


def _pattern(path, w, h):
    """One bounded synthetic frame, no targets. Write stripes to keep host memory modest."""
    with path.open("xb") as handle:
        handle.write(HEADER.pack(MAGIC, w, h, 0, 1, 15, 0, 0, 0.0, 1.0, 0.0, 0.0))
        x = np.arange(w, dtype=np.float32)
        for top in range(0, h, 64):
            y = np.arange(top, min(h, top + 64), dtype=np.float32)[:, None]
            a = np.zeros((len(y), w, 7), dtype="<f4")
            a[..., 0] = x / w
            a[..., 1] = y / h
            a[..., 2] = 0.15 + 0.75 * ((x // 17 + y // 19) % 2)
            a[..., 5] = 0.2 + 0.7 * (x > w / 2)
            a.tofile(handle)


def _inspect(path, expected=None):
    """Stream-validate dimensions, guide flags, timeline, and payload before timing."""
    sha = hashlib.sha256()
    frames = []
    last = None
    with path.open("rb") as handle:
        while head := handle.read(HEADER.size):
            if len(head) != HEADER.size:
                raise ValueError("Truncated header")
            magic, w, h, fid, scene, flags, a, b, ts, ex, c, d = HEADER.unpack(head)
            if (
                magic != MAGIC
                or not (0 < w <= 4096 and 0 < h <= 4096 and w * h <= 4096 * 2160)
                or flags & ~15
                or any((a, b, c, d))
                or not np.isfinite([ts, ex]).all()
                or ex <= 0
                or ts < 0
            ):
                raise ValueError(f"Invalid stream header at index {len(frames)}")
            if last and (fid != last[0] + 1 or ts <= last[1]):
                raise ValueError("Nonconsecutive real frames")
            last = fid, ts
            sha.update(head)
            for start in range(0, h, 64):
                count = w * min(h - start, 64)
                buf = handle.read(count * 28)
                if len(buf) != count * 28:
                    raise ValueError(f"Short payload at frame {fid}")
                sha.update(buf)
                m = np.frombuffer(buf, dtype="<f4").reshape(-1, 7)
                if not np.isfinite(m).all() or any(
                    np.min(v) < 0 or np.max(v) > 1 for v in (m[:, :3], m[:, 5:])
                ):
                    raise ValueError(f"Invalid linear SDR or guides at {fid}")
            frames.append((fid, w, h, scene, flags))
    if not frames or (expected is not None and len(frames) != expected):
        raise ValueError(f"Frame count {len(frames)}, expected {expected or 'nonzero'}")
    return frames, sha.hexdigest()


def _stats(series):
    a = np.asarray(series, dtype=np.float64)
    if not a.size or not np.all(np.isfinite(a) & (a >= 0)):
        raise ValueError("Invalid timing")
    return dict(zip(("p50", "p95", "p99", "max"), np.percentile(a, [50, 95, 99, 100]).tolist()))


def _summarize(frames, warmup, threshold):
    if len(frames) <= warmup:
        raise ValueError("Missing post-warmup frames")
    rows = frames[warmup:]
    fields = {k for r in rows for k in r if k.endswith("_ms")} | {"total_ms", "model_ms"}
    result = {
        k: _stats([r[k] for r in rows])
        for k in sorted(fields)
        if all(r.get(k) is not None for r in rows)
    }
    if not {"total_ms", "model_ms"} <= result.keys():
        raise ValueError("Missing timestamps")
    spikes = [r["total_ms"] > threshold for r in rows]
    runs = [len(list(g)) for hit, g in groupby(spikes) if hit]
    heap = [r["heap_bytes"] for r in rows if r.get("heap_bytes") is not None and r["heap_bytes"] >= 0]
    worst = sorted(range(len(rows)), key=lambda i: -rows[i]["total_ms"])[:5]
    result.update(
        n=len(rows),
        warmup=warmup,
        warmup_ms=_stats([r["total_ms"] for r in frames[:warmup]]) if warmup else None,
        spikes=sum(spikes),
        longest_streak=max(runs, default=0),
        consecutive=sum(n > 1 for n in runs),
        heap_bytes=_stats(heap) if heap else None,
        slowest=[dict(index=i + warmup, id=rows[i]["id"], ms=rows[i]["total_ms"]) for i in worst],
    )
    return result


def _thermal():
    # Public Linux hardware counters only. Report missing sensors as missing.
    paths = Path("/sys/class/drm").glob("card[0-9]*/device/hwmon/hwmon*/")
    readings = []
    for p in paths:
        try:
            if (p / "name").read_text().strip() == "amdgpu":
                readings.append(
                    {
                        q.name: int(q.read_text())
                        for q in (p / "temp1_input", p / "power1_average", p / "power1_cap")
                        if q.is_file()
                    }
                )
        except (OSError, ValueError):
            continue
    return readings or None


def bench(
    out: Path,
    binary: Path,
    model: Path,
    mode: int,
    vk: bool,
    precision: str,
    full: bool = False,
    input_path: Path | None = None,
):
    out = safe(out)
    cfg = read(ROOT / "configs/hardware.json")
    if full and (not input_path or mode == 0):
        raise ValueError("Full AB requires an input sequence and nonzero B mode")
    if precision not in ("fp16", "fp32") or (not vk and precision != "fp32"):
        raise ValueError("Precision not supported")
    report = dict(
        api="Vulkan compute" if vk else "CPU",
        model_sha256=digest(model),
        player_sha256=digest(binary),
        config=cfg,
        precision=precision,
        runs=[],
        source="external" if input_path else "synthetic",
        scope="offline paired LNR" if full else "ön inceleme",
        real_fps=None,
        generated_fps=None,
        display_latency=None,
        other_load=None,
        comparison="Silver Optimized karşılaştırması bekliyor",
        acceptance="ÖLÇÜLMEDİ",
    )
    sizes = [None] if input_path else [(65, 47), *cfg["sizes"]]
    for case, size in enumerate(sizes):
        if size:
            path = safe(out / f"pattern-{case}.lnr")
            _pattern(path, *size)
        else:
            path = Path(input_path)
        before = path.stat()
        expected = cfg["warmup"] + cfg["frames"] if full else None
        stream, sha = _inspect(path, expected)
        repeat = 3 if size else 1
        warm = cfg["warmup"] if full else (1 if size else 0)
        shapes = [key for key, _ in groupby((w, h) for _, w, h, _, _ in stream)]
        geometry = [
            dict(
                input=[w, h],
                output=[w, h],
                pixels=w * h,
                network=[w, h],
                context=[(w + 3) // 4, (h + 3) // 4],
            )
            for w, h in shapes
        ]
        for pair, order in enumerate(cfg["order"] if full else ["B"]):
            for label in order:
                stem = f"case-{case}-{pair}-{label}"
                variant = 0 if label == "A" else mode
                args = [
                    binary,
                    model,
                    path,
                    safe(out / (stem + ".out")),
                    str(variant),
                    "2",
                    precision,
                    str(repeat),
                ]
                thermal = _thermal()
                t = time.perf_counter()
                p = subprocess.run(args, capture_output=True, text=True)
                wall = time.perf_counter() - t
                sensor_end = _thermal()
                if p.returncode:
                    save(
                        out / (stem + "-error.json"),
                        dict(code=p.returncode, stderr=p.stderr, stdout=p.stdout),
                    )
                    raise RuntimeError(f"{stem} failed: {p.stderr[-500:]}")
                raw = json.loads(p.stdout)
                save(out / (stem + ".json"), raw)
                if raw["precision"].lower() != precision:
                    raise ValueError("Unexpected compute precision")
                frames = raw["frames"]
                if len(frames) != repeat * len(stream):
                    raise ValueError("Player frame count mismatch")
                for index, row in enumerate(frames):
                    fid, w, h, *_ = stream[index % len(stream)]
                    if (row["id"], row["w"], row["h"]) != (fid, w, h):
                        raise ValueError(f"Frame mismatch at {index}")
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise ValueError("Input changed during replay")
                report["runs"].append(
                    dict(
                        raw=stem + ".json",
                        label=label,
                        pair=pair,
                        mode=variant,
                        sha256=sha,
                        geometry=geometry,
                        repeat=repeat,
                        flags=sorted({r[4] for r in stream}),
                        seconds=wall,
                        offline_hz=len(frames) / wall,
                        thermal_before=thermal,
                        thermal_after=sensor_end,
                        engine={k: v for k, v in raw.items() if k != "frames"},
                        summary=_summarize(frames, warm, cfg["spike_ms"]),
                    )
                )
                save(out / "benchmark.json", report)
    if full:
        report["paired_p99_ms_B_minus_A"] = []
        for i in range(cfg["pairs"]):
            times = {
                r["label"]: r["summary"]["total_ms"]["p99"] for r in report["runs"] if r["pair"] == i
            }
            report["paired_p99_ms_B_minus_A"].append(times["B"] - times["A"])
        save(out / "benchmark.json", report)
    return report
