# Run in g2 after exporting a locally generated ZIP and JSON with pack.py.
set -euo pipefail
name=$1
case "$name" in (""|*[!a-zA-Z0-9_-]*) exit 2;; esac
P="$PWD/s32/next/pixel"
N="$PWD/s32/next"
W="$PWD/.work/geometry_motion/game"
OLD="$PWD/.work/s32-probe/windows"
py="$PWD/../.work/fresh/bin/python3"
file="$W/$name-win.zip"
meta="$W/$name-zip.json"
pkg=$("$py" -B -c "import json,sys;print(json.load(open(sys.argv[1]))['package'])" "$meta")
mkdir -p "$W/zig" "$W/pshome"
if [ ! -e "$W/zig/global" ]; then
  cp -a "$PWD/.work/lumen/win/.tmp/global" "$W/zig/global"
fi
"$py" -B "$N/win/cross_check.py" "$file" "$OLD/Kullanıcı Ölçüm/Gerçek ıİ" "$OLD/tools/ziglang/zig" "$OLD/sdk" "$W/$name-build" "$W/zig" --package "$pkg" > "$W/$name-build.log" 2>&1
tail -1 "$W/$name-build.log"
env HOME="$W/pshome" DOTNET_CLI_HOME="$W/pshome" XDG_CACHE_HOME="$W/pshome" XDG_CONFIG_HOME="$W/pshome" POWERSHELL_TELEMETRY_OPTOUT=1 POWERSHELL_UPDATECHECK=Off DOTNET_CLI_TELEMETRY_OPTOUT=1 "$OLD/pscore/pwsh" -NoProfile -NonInteractive -File "$P/engine/ps_parse.ps1" "$W/$name-build/Özel ölçüm ıİ/LNR.ps1" > "$W/$name.ps"
"$py" -I -B "$P/engine/zip_check.py" "$file" "$meta" "$W/$name.ps" "$W/$name-build/cross.json" "$W/$name-checked.json"
