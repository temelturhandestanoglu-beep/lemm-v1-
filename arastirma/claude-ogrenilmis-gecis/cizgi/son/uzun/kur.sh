#!/bin/bash
# kur.sh W H : karma uzun kosu programi (/dev/shm/karma/karma-W)
. /home/claude/hiz/ortam.sh; T=/dev/shm/karma; W=$1; H=$2; mkdir -p $T/$W; cd /home/claude/sade/kaynak; core=third_party/mochizuki/windows/src/core
sed -e "s/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = $W, H = $H,/" -e "s/W==128 \&\& H==72/W==$W \&\& H==$H/" -e 's/^int main(/int fast217Main(/' tests/fast217.cpp > $T/$W/fast217_fixture.inc
g++ -std=c++20 -O2 -w -pthread -I$LEMMYLEVNI_VULKAN_HEADERS -I$core -I$T/$W -Itests /home/claude/son9/uzun/karma.cpp $core/nr_renodx.cpp -l:libvulkan.so.1 -o $T/karma-$W || exit 1
[ -e $T/resim.rgb ] || python3 - <<'PY'
import cv2
M='/home/claude/src112/external/FidelityFX-SDK-v2/docs/samples/media/'
a=cv2.imread(M+'hybrid-reflections/hybrid-reflections.png')[45:,:,::-1]; a=cv2.resize(a,(1600,900),interpolation=cv2.INTER_AREA); a.tofile('/dev/shm/karma/resim.rgb'); print(a.shape)
PY
ls -la $T | cut -c24-90
