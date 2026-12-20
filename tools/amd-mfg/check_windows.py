"""Isolated process per test. Query the actual built ABI before packaging."""
import ctypes
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from prepare import CORE


def word(mode, vrr, hz, fps, manual=False):
    return mode | vrr << 3 | hz << 5 | fps << 15 | int(manual) << 25


def check(directory, mode):
    module = ctypes.WinDLL(str(directory / "LemmyAmdMfg.dll"))
    for export in ("ffxCreateContext", "ffxDestroyContext", "ffxConfigure", "ffxQuery", "ffxDispatch"):
        getattr(module, export)
    get = module.LemmyAmdGet221
    put = module.LemmyAmdSet221
    get.argtypes = []
    put.argtypes = [ctypes.c_uint]
    get.restype = put.restype = ctypes.c_uint
    read = module.LemmyAmdRead222
    read.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_uint]
    read.restype = ctypes.c_uint
    counts = (ctypes.c_uint64 * 16)(*([123] * 16))
    if read(counts, 16) or list(counts) != [123] * 16:
        raise RuntimeError("Telemetry available before initialization")
    defaults = word(2, 0, 144, 180)
    if get() or put(defaults):
        raise RuntimeError("Controls available before initialization")
    ready = mode in ("official", "settings")
    if module.LemmyAmdReady22() != (22 if ready else 0):
        raise RuntimeError("Wrong status for " + mode)
    if module.LemmyAmdMultiplier22() != 2:
        raise RuntimeError("Invalid AMD MFG selection")
    if read(None, 16) or read(counts, 15) or read(counts, 17) or list(counts) != [123] * 16:
        raise RuntimeError("Unexpected telemetry ABI")
    if read(counts, 16) != (16 if ready else 0) or list(counts) != [0 if ready else 123] * 16:
        raise RuntimeError("Unexpected startup counters")
    expected = word(0, 2, 165, 220, True) if mode == "settings" else defaults
    if get() != (expected if ready else 0):
        raise RuntimeError("Incorrect controls at startup")
    if not ready:
        if put(defaults):
            raise RuntimeError("Unavailable provider accepted a request")
        return
    for selection in (0, 2, 3, 4, 5, 6):
        for vrr in range(3):
            for manual in (False, True):
                expected = word(selection, vrr, 40, 600, manual)
                if put(expected) != 1 or get() != expected or module.LemmyAmdReady22() != 22:
                    raise RuntimeError("Provider failed to publish a complete selection")
    for value in (1, 7, 3 << 3, 1 << 31, word(2, 2, 39, 144), word(0, 0, 144, 601, True)):
        if put(value) or get() != expected:
            raise RuntimeError("Invalid settings changed provider state")
    if module.LemmyAmdMultiplier22() != 2:
        raise RuntimeError("An unsubmitted request changed the batch counter")
    if read(counts, 16) != 16 or any(counts):
        raise RuntimeError("A menu edit counted as a dispatch or a present")


directory = Path(sys.argv[1]).resolve()
if len(sys.argv) == 3:
    check(directory, sys.argv[2])
else:
    core = directory / "LemmyFsr402.dll"
    if hashlib.sha256(core.read_bytes()).hexdigest() != CORE:
        raise ValueError("Unverified core")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("MLFG_")}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copy2(directory / "LemmyAmdMfg.dll", root)
        for mode in ("absent", "invalid", "official", "settings"):
            if mode == "invalid":
                (root / core.name).write_bytes(b"invalid")
            elif mode == "official":
                shutil.copy2(core, root)
            elif mode == "settings":
                (root / "rdna3_mlfg.ini").write_text(
                    "[Settings]\nFrameGenMode=DFG\nAutoVrrCap=0\nManualVrrHz=165\nDfgAuto=0\nDfgTargetFps=220\n",
                    encoding="ascii")
            subprocess.run([sys.executable, "-B", __file__, str(root), mode],
                           env=env, check=True, timeout=60)
            print("PASS AMD-MFG isolated load and controls", mode)
