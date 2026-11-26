"""Build freestanding AMD64 Windows fixture with the release's recovered MSVC SDK + LLVM."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess

p = argparse.ArgumentParser(__doc__)
p.add_argument("--toolchain", type=Path, required=True)
p.add_argument("--out", type=Path, required=True)
a = p.parse_args()
out, cross = a.out.resolve(), a.toolchain.resolve()
out.mkdir(parents=True, exist_ok=False)
sdk = cross/"msvc"
compiler = cross/"usr/lib/llvm-20/bin/clang"
linker = compiler.with_name("lld-link")
here = Path(__file__).resolve().parent
sources = [here/"native.cpp", here.parents[1]/"OptiScaler/framegen/lifecycle/FrameBundle.h", Path(__file__)]
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
env = os.environ.copy()
env["LD_LIBRARY_PATH"] = str(cross/"usr/lib/x86_64-linux-gnu")+os.pathsep+env.get("LD_LIBRARY_PATH","")
cmd = [str(compiler),"--driver-mode=cl","--target=x86_64-pc-windows-msvc","/nologo","/std:c++20",
       "/EHsc","/MT","/utf-8","/DNOMINMAX","/clang:-fms-compatibility-version=19.44","/O2",
       *["/imsvc"+str(sdk/x) for x in ["crt/include","sdk/include/ucrt","sdk/include/um","sdk/include/shared","sdk/include/winrt"]],
       "/c","/Fofixture.obj","--",str(sources[0])]
link = [str(linker),"/MACHINE:X64","/SUBSYSTEM:CONSOLE","/Brepro","/OUT:Stability103.exe","fixture.obj",
        "d3d12.lib","dxgi.lib","dxguid.lib","user32.lib","kernel32.lib",
        *["/LIBPATH:"+str(sdk/x/"x86_64") for x in ["crt/lib","sdk/lib/ucrt","sdk/lib/um"]]]
before = {x.name:digest(x) for x in sources}
for name, command in [("compile",cmd),("link",link)]:
    result = subprocess.run(command, cwd=out, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (out/(name+".log")).write_bytes(result.stdout)
    if result.returncode:
        raise SystemExit(result.stdout.decode(errors="replace"))
exe = out/"Stability103.exe"
image = exe.read_bytes()
offset, = struct.unpack_from("<I",image,60)
assert image[offset:offset+6] == b"PE\0\0\x64\x86"
assert before == {x.name:digest(x) for x in sources}
(out/"build.json").write_text(json.dumps(dict(sources=before,commands=[cmd,link],tools={x.name:digest(x) for x in (compiler,linker)},
                                              sha256=digest(exe),windows_executed=False),indent=2)+"\n")
print(exe)
