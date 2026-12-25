#!/bin/bash
# gdene.sh AD 'sed ifadesi' : urundeki il.comp'un degistirilmis kopyasi ghost219'dan gecer (sinirlar urundeki)
. /home/claude/hiz/ortam.sh; S=/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast; D=/dev/shm/gt/$1; rm -rf $D; mkdir -p $D; cp -l /dev/shm/gt/spv/* $D/; rm $D/*ghost*; sed -e "$2" $S/il.comp > /dev/shm/gt/$1.comp
for e in "" "_ga"; do X=""; [ -n "$e" ] && X=-DNR_STYLE_GRADE_CLOSED; glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DLEMMY_SADE_GHOST $X -I$S /dev/shm/gt/$1.comp -o $D/renodx_il_sade_ghost$e.spv > /dev/null || exit 1; done
cd /home/claude/sade/kaynak; choom -n 1000 -- /home/claude/hayalet/gt2/ghost219 /dev/shm/gt/net.spv $D /dev/shm/gt/$1.bin check > /tmp/gd-$1.txt 2>&1; echo "$1 cikis=$?"; grep -v "^\[nr\]\|^Vulkan\|^maint" /tmp/gd-$1.txt | sed 's/what the figure leaves on the wall, mean (hardest) in codes by frames since://' | cut -c1-230; rm -f /dev/shm/gt/$1.bin
