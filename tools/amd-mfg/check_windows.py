"""Isolated process per test. Query the actual built ABI before packaging."""
import ctypes, hashlib, shutil, subprocess, sys, tempfile
from pathlib import Path
from prepare import CORE

directory = Path(sys.argv[1]).resolve()
if len(sys.argv) == 3:
    module = ctypes.WinDLL(str(directory / "LemmyAmdMfg.dll"))
    for export in ("ffxCreateContext", "ffxDestroyContext", "ffxConfigure", "ffxQuery", "ffxDispatch"):
        getattr(module, export)
    if module.LemmyAmdReady22() != int(sys.argv[2]):
        raise RuntimeError("Wrong status for " + sys.argv[2])
    if not 2 <= module.LemmyAmdMultiplier22() <= 6:
        raise RuntimeError("Invalid AMD MFG selection")
else:
    core = directory / "LemmyFsr402.dll"
    if hashlib.sha256(core.read_bytes()).hexdigest() != CORE:
        raise ValueError("Unverified core")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copy2(directory / "LemmyAmdMfg.dll", root)
        for mode in ("absent", "invalid", "official"):
            if mode == "invalid":
                (root / core.name).write_bytes(b"invalid")
            elif mode == "official":
                shutil.copy2(core, root)
            subprocess.run([sys.executable, "-B", __file__, str(root), "22" if mode == "official" else "0"],
                           check=True, timeout=60)
            print("PASS AMD-MFG isolated load", mode)
