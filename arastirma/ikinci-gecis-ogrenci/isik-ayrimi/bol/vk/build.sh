#!/bin/sh
# Inputs in ../{ortak,sade,bolgesel}.comp and ../orig/pair_boost.glsl.
# From repo revision 470134b9 point IL_PP at renodx-fast/il_pp.comp and
# STYLE_INCLUDE at rdna4/include/ under third_party/mochizuki/windows/shaders.
set -eu
cd "$(dirname "$0")"
TOOL=${TOOL:-/tmp/vktools}
INCLUDE=${VULKAN_INCLUDE:-$TOOL/include}
COMPILER=${GLSLC:-$TOOL/glslc}
STYLE=${STYLE_INCLUDE:-/tmp/mochi}
pids=""
for item in ortak sade bolgesel
do
 (
 for step in 0 1 4 6
 do
    if [ "$step" = 6 ] && [ "$item" != ortak ]; then continue; fi
    # Lock the same pipeline specialization before SPIR-V optimization.
    sed -e 's|../rdna4/include/||g' -e "s/^layout(constant_id = 0) const uint kStep = 0xFFFFu;/const uint kStep = ${step}u;/" ../$item.comp > "$item.$step.comp"
    grep -q "^const uint kStep = ${step}u;" "$item.$step.comp"
    "$COMPILER" -I../orig -I"$STYLE" -O --target-env=vulkan1.2 "$item.$step.comp" -o "$item.$step.spv"
 done
 ) &
 pids="$pids $!"
done
"$COMPILER" -O --target-env=vulkan1.2 "${IL_PP:-/tmp/ilsource/il_pp.comp}" -o pp.spv
for pid in $pids; do wait "$pid"; done
"${CXX:-g++}" -std=c++17 -fPIC -shared -O2 -I"$INCLUDE" driver.cpp -o new.so -l:libvulkan.so.1
mv new.so libinterleaved.so
