#!/bin/bash
# kururun.sh AD ['sed'] : urun agacindaki il.comp'un secenekli programi laboratuvar motoruna (w-hl-640, renodx_il_sade)
. /home/claude/hiz/ortam.sh; S=/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast; O=/home/claude/hayalet/spv/$1; mkdir -p $O; cp --update=none /home/claude/son9/prog/urt3/spv/* $O/; sed -e "${2:-;}" $S/il.comp > $O/il.comp
for e in "" "_ga"; do D=""; [ -n "$e" ] && D=-DNR_STYLE_GRADE_CLOSED; glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DLEMMY_SADE_GHOST $D -I$S $O/il.comp -o $O/renodx_il_sade$e.spv > /tmp/hg.txt || { cat /tmp/hg.txt; exit 1; }; done; echo "$1 tamam $(sha256sum $O/il.comp | cut -c1-16)"
