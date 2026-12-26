#!/usr/bin/env bash
set -euo pipefail
base=${1:?directory of V3 shaders}
lab=arastirma/sade-v4/lab
fast=third_party/mochizuki/windows/shaders/renodx-fast
core=third_party/mochizuki/windows/src/core
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$lab/make.py" "$tmp"
python3 -B arastirma/sade-v4/flash/make.py "$tmp"
python3 -B arastirma/sade-v4/check/make.py "$tmp"
python3 -B arastirma/sade-v4/input/make.py "$tmp"
python3 -B arastirma/sade-v4/area/make.py "$tmp"
python3 -B arastirma/sade-v4/confirm/make.py "$tmp"
g++ -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests "arastirma/sade-v4/confirm/test.cpp" "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/test"
if [[ $base == --compile-only ]]; then exit 0; fi
for v in J; do
  mkdir "$tmp/$v"; cp "$base"/*.spv "$tmp/$v/"
  for style in base ga; do
    opts=(); suffix=''
    if [[ $style == ga ]];then opts=(-DNR_STYLE_GRADE_CLOSED); suffix=_ga; fi
    out="$tmp/$v/renodx_il_sade$suffix.spv"
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE "${opts[@]}" -I"$fast" "$tmp/$v.comp" -o "$out"
    spirv-val --target-env vulkan1.3 "$out"
  done
done
for v in "$base" "$tmp/J";do
  spirv-dis "$v/renodx_il_sade.spv" -o "$tmp/dis"
  awk -v label="$(basename "$v")" '
      /OpImage(Read|Fetch|Sample)/{reads++}
      /OpImageWrite/{writes++}
      /Op(Control|Memory)Barrier/{barriers++}
      /Op(FAdd|FMul|FSub|Dot|FDiv|VectorTimesScalar|ExtInst )/{ops++}
      END{print "STATIC",label,reads+0,writes+0,barriers+0,ops+0}' "$tmp/dis"
done
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
flags=()
if [[ ${EDIT:-base} == alt ]]; then flags=(-DALTERNATE_EDIT); fi
glslangValidator -V --target-env vulkan1.3 "${flags[@]}" tests/fast217.comp -o "$tmp/net.spv"
"$tmp/test" "$tmp/net.spv" "$base" "$tmp/J" 2>&1 | tee "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then exit 1; fi

# Temporary hook for the paired B-read experiment in this research branch.
bash arastirma/sade-v4/bkontrol/inject.sh "$base"
