#!/usr/bin/env bash
# Use identical fixtures and masks to the prior trials. Compile all shaders outside checkout.
set -euo pipefail
base=${1:?V3 shader directory}
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum -c arastirma/sade-v4/v3.sha256
lab=arastirma/sade-v4/lab
core=third_party/mochizuki/windows/src/core
fast=third_party/mochizuki/windows/shaders/renodx-fast
python3 -B "$lab/make.py" "$tmp"
python3 -B "$here/third.py" "$tmp"
sed -e 's/\<raw\>/hybrid/g' -e 's/\<blend\>/weave/g' -e 's/\<spatial\>/agree/g' -e 's/\<balanced\>/resolve/g' "$here/../bkontrol/inject.cpp" > "$tmp/inject.cpp"
sed -e 's/\<raw\>/hybrid/g' -e 's/\<blend\>/weave/g' -e 's/\<axis\>/agree/g' -e 's/\<soft\>/resolve/g' "$here/../koruma/pan.cpp" > "$tmp/pan.cpp"
sed -e 's/\<raw\>/hybrid/g' -e 's/\<full\>/weave/g' -e 's/\<center\>/agree/g' -e 's/\<blend\>/resolve/g' "$here/../koruma/follow.cpp" > "$tmp/follow.cpp"
opts=(-std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests)
"${CXX:-g++}" "${opts[@]}" -c "$core/nr_renodx.cpp" -o "$tmp/nr.o"
for v in inject pan follow; do
    if [[ $v == follow ]];then
        sed -n '/^int main(/q;p' "$lab/test.cpp" > "$tmp/lab.inc"
    else
        sed -n '/^int main(/q;s/^void paintLab(/void paintBase(/;p' "$lab/test.cpp" > "$tmp/lab.inc"
    fi
    if [[ $v == inject ]];then
        sed -i '/tap.take(calls++, p.image);/i\            require(pass==(i ? i%2u : calls), "unexpected pass order");' "$tmp/stage.inc"
        [[ $(grep -c 'unexpected pass order' "$tmp/stage.inc") == 1 ]]
    fi
    "${CXX:-g++}" "${opts[@]}" "$tmp/$v.cpp" "$tmp/nr.o" -l:libvulkan.so.1 -o "$tmp/$v"
    if [[ $v == inject ]];then
        "$tmp/inject" --self-check
        sed -i '/unexpected pass order/d' "$tmp/stage.inc"
    fi
done
if [[ $base == --compile-only ]];then echo 'All three fixtures linked, no Vulkan execution';exit 0;fi
paths=("$base")
for v in v3_fault {hybrid,weave,agree,resolve}_{clean,fault};do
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
   "$tmp/$kind" "$tmp/net.spv" "$base" "$tmp"/{hybrid,weave,agree,resolve}_clean 2>&1 | tee -a "$tmp/log"
done
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log";then exit 1;fi
[[ $(grep -c '^IROW ' "$tmp/log") == 35 && $(grep -c '^ICOLOR ' "$tmp/log") == 35 && $(grep -c '^IACTIVE ' "$tmp/log") == 5 && $(grep -c '^ILOCK ' "$tmp/log") == 2 ]]
[[ $(grep -c '^PROW ' "$tmp/log") == 40 && $(grep -c '^KROW ' "$tmp/log") == 130 && $(grep -c '^KACTIVE ' "$tmp/log") == 4 ]]
grep -q '^IDONE 240 frames' "$tmp/log"
grep -q '^PDONE 1056 frames' "$tmp/log"
grep -q '^KDONE 3600 frames 26 scenes 4 protected' "$tmp/log"
SADE_LIGHT_AGES=1 bash "$here/after.sh" "$base" "$tmp"/{hybrid,weave,agree,resolve}_clean
