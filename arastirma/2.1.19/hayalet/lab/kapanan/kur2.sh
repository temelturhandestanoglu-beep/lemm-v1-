#!/bin/bash
# kur2.sh AD [k=v..] : v2.py ile kaynak, iki program (SPIR-V)
. /home/claude/hiz/ortam.sh; S=/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast; O=/home/claude/hayalet/spv/$1; mkdir -p $O; cp --update=none /home/claude/son9/prog/urt3/spv/* $O/; n=$1; shift
python3 -B /home/claude/hayalet/iz2/v2.py $O/il.comp "$@" || exit 1
for e in "" "_ga"; do D=""; [ -n "$e" ] && D=-DNR_STYLE_GRADE_CLOSED; glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DLEMMY_SADE_GHOST $D -I$S $O/il.comp -o $O/renodx_il_sade$e.spv > /tmp/hg.txt || { cat /tmp/hg.txt; exit 1; }; done; echo "$n tamam"
