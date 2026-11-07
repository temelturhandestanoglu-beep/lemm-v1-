#!/bin/sh
# The DXGI proxy (i686) and the host (x86_64) with mingw-w64 GCC 13 (xpack-mingw-w64-gcc-13.2.0-1), statically linked:
# what Lemmylevni 1.2 Derinlik ships. MSVC builds the same sources with build-dx9-x86.cmd.
set -e
cd "$(dirname "$0")"
OUT=${1:-out}
mkdir -p "$OUT"
FLAGS="-std=c++20 -O2 -DWIN32_LEAN_AND_MEAN -DNOMINMAX -DUNICODE -D_UNICODE -D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00 -static -static-libgcc -static-libstdc++ -s -Wl,--no-insert-timestamp -frandom-seed=lemmylevni"
i686-w64-mingw32-g++ $FLAGS -shared -Wl,--disable-auto-image-base,--image-base,0x10000000,--dynamicbase proxy_dxgi.cpp exports_dxgi_mingw.def -o "$OUT/dxgi.dll" -luser32 -ldxguid -lpsapi
x86_64-w64-mingw32-g++ $FLAGS -municode -Wl,--dynamicbase,--high-entropy-va host.cpp -o "$OUT/OptiScalerDx9Host.exe" -ld3d11 -ldxgi -luser32 -lpsapi -mwindows
