#!/bin/bash
# urunkur.sh AD : urun agacindaki (kaynak) Sade shader'lari -> spv/AD (paketteki set + iki dosya)
cd /home/claude/sade/cizgi; a=$1; S=/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast; G=/home/claude/iz/bin/glslangValidator; rm -rf spv/$a; mkdir -p spv/$a; for f in /home/claude/sade/yeni_spv/*; do ln -sf $f spv/$a/; done; rm -f spv/$a/renodx_il_sade*.spv
$G -V --spirv-val --target-env vulkan1.3 -DLEMMY_SADE -I$S $S/il.comp -o spv/$a/renodx_il_sade.spv | grep -i "error\|warn"; $G -V --spirv-val --target-env vulkan1.3 -DLEMMY_SADE -DNR_STYLE_GRADE_CLOSED -I$S $S/il.comp -o spv/$a/renodx_il_sade_ga.spv | grep -i "error\|warn"
$G -V --target-env vulkan1.3 -I$S $S/il.comp -o /dev/shm/il_ortak.spv > /dev/null; cmp /dev/shm/il_ortak.spv /home/claude/sade/yeni_spv/renodx_il.spv && echo "ortak shader 2.1.17 ile bayt bayt ayni"; ls -la spv/$a/renodx_il_sade*.spv | awk '{print $5,$9}'
