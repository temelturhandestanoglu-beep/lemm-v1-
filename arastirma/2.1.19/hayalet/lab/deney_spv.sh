#!/bin/bash
# deney_spv.sh AD 'sed ifadesi'.. : urundeki il.comp'un degistirilmis kopyasindan Sade golgelendiricisi (urun agacina dokunmaz)
. /home/claude/hiz/ortam.sh; S=/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast; O=/home/claude/hayalet/spv/$1; mkdir -p $O; cp --update=none /home/claude/son9/prog/urt3/spv/* $O/; cp $S/il.comp $O/il.comp; shift
for e in "$@"; do cp $O/il.comp $O/once.comp; sed -i "$e" $O/il.comp; cmp -s $O/once.comp $O/il.comp && { echo "degismedi: $e"; exit 1; }; done; rm -f $O/once.comp
for e in "" "_ga"; do D=""; [ -n "$e" ] && D=-DNR_STYLE_GRADE_CLOSED; glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE $D -I$S $O/il.comp -o $O/renodx_il_sade$e.spv > /tmp/hg.txt || { cat /tmp/hg.txt; exit 1; }; done; echo "$O tamam"
