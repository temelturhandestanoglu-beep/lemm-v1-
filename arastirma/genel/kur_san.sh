#!/bin/bash
# kur_san.sh W H : karma uzun kosunun bellek ve tanimsiz davranis denetimli hali (ASan + UBSan)
. /home/claude/hiz/ortam.sh; T=/dev/shm/karma; W=$1; H=$2; mkdir -p $T/$W; cd /home/claude/sade/kaynak; core=third_party/mochizuki/windows/src/core
sed -e "s/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = $W, H = $H,/" -e "s/W==128 \&\& H==72/W==$W \&\& H==$H/" -e 's/^int main(/int fast217Main(/' tests/fast217.cpp > $T/$W/fast217_fixture.inc
F="-std=c++20 -O1 -g1 -w -pthread -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=undefined -I$LEMMYLEVNI_VULKAN_HEADERS -I$core -I$T/$W -Itests"
[ -e $T/motor-san.o ] || g++ $F -c $core/nr_renodx.cpp -o $T/motor-san.o || exit 1
g++ $F -c /home/claude/son9/uzun/karma.cpp -o $T/karma-san.o && g++ -fsanitize=address,undefined $T/karma-san.o $T/motor-san.o -pthread -l:libvulkan.so.1 -o $T/karma-san-$W && rm -f $T/karma-san.o && ls -la $T/karma-san-$W | cut -c24-90
