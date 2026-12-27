"""Verify a supplied, labeled, 30-source + 30-generated capture. Never constructs pixels."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

PINS = Path(__file__).with_name("inputs.json")
FRAME_BYTES = 320*320*4
LABELS = ("source", "generated")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clock(rows, origin):
    """Labels come from the provider trace. No classification by image, timestamp or index."""
    require(type(origin) is int and origin >= 0, "Bad origin_ns")
    require(isinstance(rows, list) and len(rows) == 60, "Expected 60 presents")
    stamps = {k: [] for k in LABELS}
    previous = None
    for row in rows:
        require(isinstance(row, dict), "Bad present record")
        kind = row.get("kind")
        require(kind in LABELS, "Explicit source/generated labels required")
        t, seq = row.get("time_ns"), row.get("present_id")
        require(type(t) is int and origin <= t < origin+1_000_000_000, "Outside capture window")
        require(type(seq) is int and seq >= 0, "Missing present_id")
        if previous is not None:
            require(seq == previous["present_id"]+1, "Missing or duplicated presentation")
            require(t > previous["time_ns"], "Nonmonotone timestamps")
            require(kind != previous["kind"], "Not a complete alternating 2x segment")
        if kind == "source":
            idx = row.get("source_index")
            require(type(idx) is int and idx == len(stamps[kind]), "Incorrect source index")
        else:
            require("source_index" not in row, "Generated frame marked as source")
        require(isinstance(row.get("sha256"), str) and re.fullmatch("[0-9a-f]{64}", row["sha256"]),
                "Missing frame SHA")
        stamps[kind].append(t)
        previous = row
    require(all(len(x) == 30 for x in stamps.values()), "Expected 30 source and 30 generated frames")
    return stamps


def input_file(parent, rec, length=None):
    require(isinstance(rec, dict), "Missing file record")
    file = rec.get("file")
    require(type(file) is str and file == Path(file).name and file not in ("", ".."), "Expected basename")
    p = parent / file
    require(p.is_file() and not p.is_symlink(), f"Invalid file: {file}")
    size = p.stat().st_size
    require(size > 0 and (length is None or size == length), f"Unexpected length: {file}")
    require(digest(p) == rec.get("sha256"), f"SHA mismatch: {file}")
    return p


def validate_file(path, expected):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 131072,
            "Missing or oversized manifest")
    require(digest(path) == expected, "Unpinned capture")
    m = json.loads(path.read_bytes())
    require(m.get("schema") == "cadence-capture-1" and m.get("real_capture") is True,
            "Requires a declared real recording")
    for field in ("provider", "capture_id", "method"):
        require(isinstance(m.get(field), str) and m[field].strip(), f"Missing {field}")
    require(m.get("source_fps") == 30 and m.get("multiplier") == 2 and
            m.get("format") == "RGBA8" and m.get("size") == [320, 320], "Wrong format or cadence")
    role = m.get("role")
    pins = json.loads(PINS.read_bytes())["rates"]["30"]
    require(role in ("event", "bare") and pins[role] == m.get("input_sha256"), "Wrong 30 Hz fixture")
    require(m.get("model") in ("small", "silver") and m.get("strength") in
            ("1", "1.25", "1.5", "1.75", "2", "2.25", "2.5", "2.75", "3"), "Model or strength")
    origin = m.get("origin_ns")
    rows = m.get("frames")
    stamps = clock(rows, origin)
    proof = input_file(path.parent, m.get("provider_trace"))
    source = input_file(path.parent, m.get("source_rgba"), 30*FRAME_BYTES)
    output = input_file(path.parent, m.get("presented_rgba"), 60*FRAME_BYTES)
    require(len({p.stat().st_ino for p in (path, proof, source, output)}) == 4, "Aliased capture files")
    with source.open("rb") as orig, output.open("rb") as mixed:
        for row in rows:
            block = mixed.read(FRAME_BYTES)
            require(sha256(block).hexdigest() == row["sha256"], "Frame order or bytes changed")
            require(block[3::4] == b"\xff"*(320*320), "Nonopaque alpha")
            if row["kind"] == "source":
                require(block == orig.read(FRAME_BYTES), "Source bytes changed or mislabeled")
    return {"manifest": expected, "capture_id": m["capture_id"], "role": role,
            "origin_ns": origin, "times_ns": stamps, "provider_trace": m["provider_trace"]["sha256"]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--sha256", required=True, help="independently pinned manifest SHA-256")
    args = p.parse_args()
    print(json.dumps(validate_file(args.manifest, args.sha256)))
