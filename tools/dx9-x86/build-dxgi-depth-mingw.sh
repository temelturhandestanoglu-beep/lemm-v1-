#!/bin/sh
# The DXGI and D3D9 proxies (i686) and the host (x86_64) with mingw-w64 GCC 13 (xpack-mingw-w64-gcc-13.2.0-1), statically linked:
# what Lemmylevni 1.2 Derinlik ships. MSVC builds the same sources with build-dx9-x86.cmd.
set -e
cd "$(dirname "$0")"
OUT=${1:-out}
mkdir -p "$OUT"
FLAGS="-std=c++20 -O2 -DWIN32_LEAN_AND_MEAN -DNOMINMAX -DUNICODE -D_UNICODE -D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00 -static -static-libgcc -static-libstdc++ -s -Wl,--no-insert-timestamp -frandom-seed=lemmylevni"
i686-w64-mingw32-g++ $FLAGS -shared -Wl,--disable-auto-image-base,--image-base,0x10000000,--dynamicbase proxy_dxgi.cpp exports_dxgi_mingw.def -o "$OUT/dxgi.dll" -luser32 -ldxguid -lpsapi
# Lemmylevni 1.3.1: the D3D9 proxy too (its scene depth, d3d9_scene_depth.h); mingw/ holds the d3d9on12.h it lacks.
i686-w64-mingw32-g++ $FLAGS -Imingw -shared -Wl,--disable-auto-image-base,--image-base,0x10000000,--dynamicbase proxy.cpp exports_d3d9_mingw.def -o "$OUT/d3d9.dll" -luser32 -ldxguid -lpsapi -ldxgi
x86_64-w64-mingw32-g++ $FLAGS -municode -Wl,--dynamicbase,--high-entropy-va host.cpp -o "$OUT/OptiScalerDx9Host.exe" -ld3d11 -ldxgi -luser32 -lpsapi -mwindows
