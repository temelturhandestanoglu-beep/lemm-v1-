"""Run the production HUD dispatch against an ordered D3D12 command/pixel fixture."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "OptiScaler/shaders/render_ui/RUI_Dx12.cpp").read_text()
start = source.index("bool RUI_Dx12::Dispatch(")
body = source[start:source.index("\n}", start)+2]
signature = body[:body.index("\n{")].replace("RUI_Dx12::", "")
has_region = "RuiRegion" in signature
call = "r.Dispatch(&sc,&cmd,&ui,0" + (",slot,region" if has_region else "") + (",resources" if "PresentDrawResources&" in signature else "") + ")"
helpers = source[source.index("namespace\n{"):source.index("} // namespace")]+"}\n" if "namespace\n{" in source else ""
fixture = (root / "tests/rui_region159.cpp.in").read_text()
with tempfile.TemporaryDirectory() as temp:
    cpp = Path(temp) / "region.cpp"
    cpp.write_text(fixture.replace("DECLARE_DISPATCH", signature)
                   .replace("PRODUCTION", helpers+body).replace("CALL_DISPATCH", call))
    exe = cpp.with_suffix("")
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-g", "-fno-omit-frame-pointer",
                    "-fsanitize=address,undefined", "-no-pie", str(cpp), "-o", str(exe)], check=True)
    env = os.environ.copy()
    # LeakSanitizer's process scan is unavailable on ptrace-restricted workers.
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    raise SystemExit(subprocess.run([exe], env=env).returncode)
