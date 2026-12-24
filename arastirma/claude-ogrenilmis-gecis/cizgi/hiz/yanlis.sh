#!/bin/bash
# yanlis.sh : golgelendiriciye tek tek yanlis okuma konur; urun testinin yeni karsilastirmalari her birini yakalamali (kirmizi)
. /home/claude/hiz/ortam.sh; T=/dev/shm/yan; rm -rf $T; mkdir -p $T/third_party/mochizuki/windows; K=/home/claude/sade/kaynak; cp -r $K/tests $T/; cp -r $K/third_party/mochizuki/windows/{src,shaders} $T/third_party/mochizuki/windows/; F=$T/third_party/mochizuki/windows/shaders/renodx-fast
O=/tmp/yanlis.txt; : > $O
dene() { # ad boy sed
  cp $K/third_party/mochizuki/windows/shaders/renodx-fast/il.comp $F/il.comp; cp $F/il.comp $T/once.comp; sed -i "$3" $F/il.comp; if cmp -s $T/once.comp $F/il.comp; then echo "$1: yama tutmadi" >> $O; return; fi
  rm -rf $T/spv; mkdir $T/spv; cp -L /home/claude/leke/spv/h32/*.spv $T/spv/; glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -I$F $F/il.comp -o $T/spv/renodx_il_sade.spv | grep -i "error" >> $O; glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DNR_STYLE_GRADE_CLOSED -I$F $F/il.comp -o $T/spv/renodx_il_sade_ga.spv | grep -i error >> $O
  sed -e "s/^for size in '128 72' '131 75' '640 360'; do/for size in; do/" -e "s/^for size in '704 400' '1472 480'; do/for size in '$2'; do/" $K/tests/sade217.sh > $T/tests/sade217.sh
  (cd $T; timeout 400 bash tests/sade217.sh $T/spv > /tmp/yanlis-son.txt 2>&1; echo "$1 ($2): cikis=$? $(grep -m1 'FAIL\|PASS' /tmp/yanlis-son.txt | cut -c1-140) $(date +%T)" >> $O); }
#dene "cizginin yanlis degeri" "1472 480" 's/from\[q\] = to + ivec2(t\[q\], line\[q\] - total);/from[q] = to + ivec2((t[q] + 1) % 11, line[q] - total);/'
dene "ayrinti testinin yanlis komsusu" "704 400" 's/dot(colour_at(line_at(l\.y - 1) + x), y)), b = /dot(colour_at(line_at(l.y - 2) + x), y)), b = /'
#dene "agin girdisi yandaki pikselden" "704 400" 's/g_into = imageLoad(Put, ip)\.rgb;/g_into = imageLoad(Put, min(ip + ivec2(1, 0), last)).rgb;/'
dene "yanlis vektor" "704 400" 's/g_moves = texelFetch(Motion, ivec2(mt), 0)\.xy;/g_moves = texelFetch(Motion, ivec2(mt), 0).yx;/'
echo BITTI >> $O; rm -rf $T
