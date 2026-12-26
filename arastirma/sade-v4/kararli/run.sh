#!/usr/bin/env bash
set -euo pipefail
base=${1:?V3 SPIR-V folder}
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
case "${2:-gate}" in
  gate) gen=make; methods=(balance ramp wide constant);;
  texture) gen=texture; methods=(balance grain tone limited);;
  light) gen=light; methods=(balance pulse beam arc);;
  stable) gen=stable; methods=(balance lead span pivot);;
  soft) gen=soft; methods=(balance soft shade slope);;
  guard) gen=guard; methods=(balance guard plain fence);;
  *) exit 2;;
esac
sha256sum -c arastirma/sade-v4/v3.sha256
lab=arastirma/sade-v4/lab
core=third_party/mochizuki/windows/src/core
fast=third_party/mochizuki/windows/shaders/renodx-fast
python3 -B "$lab/make.py" "$tmp"
python3 -B "$here/$gen.py" "$tmp"
python3 -B "$here/../denge/fixture.py" "$tmp"
sed -i 's/"V3","weave"/"V3","balance"/' "$tmp/after.cpp"
grep -q '"V3","balance"' "$tmp/after.cpp"
python3 -B - "$tmp" "$here/.." "${methods[@]}" <<'PY'
from pathlib import Path
import sys
tmp,root=map(Path,sys.argv[1:3])
for file,previous in [('bkontrol/inject.cpp','raw blend spatial balanced'),('koruma/pan.cpp','raw blend axis soft'),('koruma/follow.cpp','raw full center blend')]:
    src=(root/file).read_text()
    original=','.join('"'+m+'"' for m in previous.split())
    assert src.count(original)==1
    (tmp/Path(file).name).write_text(src.replace(original,','.join('"'+m+'"' for m in sys.argv[3:])))
PY
opts=(-std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests)
"${CXX:-g++}" "${opts[@]}" -c "$core/nr_renodx.cpp" -o "$tmp/nr.o"
for v in inject pan follow after; do
    if [[ $v == follow ]];then
        sed -n '/^int main(/q;p' "$lab/test.cpp" > "$tmp/lab.inc"
    else
        sed -n '/^int main(/q;s/^void paintLab(/void paintBase(/;p' "$lab/test.cpp" > "$tmp/lab.inc"
    fi
    if [[ $v == inject ]];then
        sed -i '/tap.take(calls++, p.image);/i\            require(pass==(i ? i%2u : calls), "unexpected pass order");' "$tmp/stage.inc"
        [[ $(grep -c 'unexpected pass order' "$tmp/stage.inc") == 1 ]]
    fi
    "${CXX:-g++}" "${opts[@]}" -DSADE_LIGHT_AGES "$tmp/$v.cpp" "$tmp/nr.o" -l:libvulkan.so.1 -o "$tmp/$v"
    if [[ $v == inject ]];then
        "$tmp/inject" --self-check
        sed -i '/unexpected pass order/d' "$tmp/stage.inc"
    fi
done
"$tmp/after" --self-check
if [[ $base == --compile-only ]];then echo 'All four fixtures linked, no Vulkan execution';exit 0;fi
paths=("$base")
variants=(v3_fault)
clean=()
for name in "${methods[@]}"; do
   variants+=("${name}_clean" "${name}_fault")
   clean+=("$tmp/${name}_clean")
done
for v in "${variants[@]}"; do
  mkdir "$tmp/$v"
  paths+=("$tmp/$v")
  cp "$base"/*.spv "$tmp/$v/"
  for style in base ga; do
    opt=(); suffix=''
    if [[ $style == ga ]];then opt=(-DNR_STYLE_GRADE_CLOSED); suffix=_ga; fi
    out="$tmp/$v/renodx_il_sade$suffix.spv"
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE "${opt[@]}" -I"$fast" "$tmp/$v.comp" -o "$out"
    spirv-val --target-env vulkan1.3 "$out"
  done
done
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
flags=()
if [[ ${EDIT:-base} == alt ]];then flags=(-DALTERNATE_EDIT);fi
glslangValidator -V --target-env vulkan1.3 "${flags[@]}" tests/fast217.comp -o "$tmp/net.spv"
spirv-val --target-env vulkan1.3 "$tmp/net.spv"
echo "MSTART ${EDIT:-base}"
"$tmp/inject" "$tmp/net.spv" "${paths[@]}" 2>&1 | tee "$tmp/log"
for kind in pan follow;do
   "$tmp/$kind" "$tmp/net.spv" "$base" "${clean[@]}" 2>&1 | tee -a "$tmp/log"
done
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log";then exit 1;fi
[[ $(grep -c '^IROW ' "$tmp/log") == 35 && $(grep -c '^ICOLOR ' "$tmp/log") == 35 && $(grep -c '^IACTIVE ' "$tmp/log") == 5 && $(grep -c '^ILOCK ' "$tmp/log") == 2 ]]
[[ $(grep -c '^PROW ' "$tmp/log") == 40 && $(grep -c '^KROW ' "$tmp/log") == 130 && $(grep -c '^KACTIVE ' "$tmp/log") == 4 ]]
grep -q '^IDONE 240 frames' "$tmp/log"
grep -q '^PDONE 1056 frames' "$tmp/log"
grep -q '^KDONE 3600 frames 26 scenes 4 protected' "$tmp/log"
echo "ASTART ${EDIT:-base}"
"$tmp/after" "$tmp/net.spv" "$base" "${clean[@]}" 2>&1 | tee "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log";then exit 1;fi
for tag in RROW AROW AAGE; do [[ $(grep -c "^$tag " "$tmp/log") == 110 ]]; done
grep -q '^ADONE 2880 frames 22 scenes 2 locked' "$tmp/log"
