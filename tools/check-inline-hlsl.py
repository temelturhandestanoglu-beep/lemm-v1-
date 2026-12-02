#!/usr/bin/env python3
"""Compiles the HLSL that Lemmylevni's FSR stage and upscale blit hand to D3DCompile at run time, with DXC
(argv[1] or "dxc"). A second compiler, not fxc: it catches syntax and type errors, it does not prove fxc accepts them."""
import pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = ["OptiScaler/dlssnr/amd/LegacyFsrStage.cpp", "OptiScaler/with_dx12/LegacyUpscaleBlit.h"]
PROFILE = {"vs": "vs_6_0", "ps": "ps_6_0", "cs": "cs_6_0"}
DXC = sys.argv[1] if len(sys.argv) > 1 else "dxc"

def shaders(text):
    pattern = (r'const char\*\s+(vs|ps|cs)\d?\s*=\s*'
               r'(?:R"([A-Za-z0-9_]*)\((.*?)\)\2"|((?:"(?:[^"\\]|\\.)*"\s*)+));')
    for match in re.finditer(pattern, text, re.DOTALL):
        kind, _, raw, literals = match.groups()
        yield kind, raw if raw is not None else "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', literals))

def main():
    failed = count = 0
    for name in FILES:
        for kind, source in shaders((ROOT / name).read_text(encoding="utf-8")):
            count += 1
            with tempfile.TemporaryDirectory() as d:
                src = pathlib.Path(d) / "s.hlsl"
                src.write_text(source)
                r = subprocess.run([DXC, "-T", PROFILE[kind], "-E", "main", "-Fo", str(pathlib.Path(d) / "s.bin"),
                                    str(src)], capture_output=True, text=True)
            ok = r.returncode == 0
            failed += not ok
            print(("PASS" if ok else "FAIL"), name, kind, len(source), "chars")
            if not ok:
                print(source)
                print(r.stdout, r.stderr)
    print(f"{count} shaders, {failed} failed")
    return 1 if failed or count != 6 else 0

if __name__ == "__main__":
    sys.exit(main())
