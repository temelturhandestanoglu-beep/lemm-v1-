#!/bin/bash
# boyut_kur.sh : alti boyun karma programini tek surecte, tek aygitta birlestirir
. /home/claude/hiz/ortam.sh; T=/dev/shm/karma; mkdir -p $T/b; cd /home/claude/sade/kaynak; core=third_party/mochizuki/windows/src/core; I="-I$LEMMYLEVNI_VULKAN_HEADERS -I$core -Itests"; o=
[ -e $T/resim.rgb ] || /home/claude/son9/uzun/kur.sh 640 360 > /dev/null
for b in "426 240" "640 360" "704 400" "853 480" "1280 720" "1472 480"; do set -- $b; mkdir -p $T/$1; sed -e "s/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = $1, H = $2,/" -e "s/W==128 \&\& H==72/W==$1 \&\& H==$2/" -e "s/^int main(/static int fast217Main(/" tests/fast217.cpp > $T/$1/fast217_fixture.inc
g++ -std=c++20 -O2 -w -pthread $I -I$T/$1 -DORTAK -DANA=ana_$1 -Dreno216_main=reno216_main_$1 -c /home/claude/son9/uzun/karma.cpp -o $T/b/k$1.o || exit 1; o="$o $T/b/k$1.o"; done
g++ -std=c++20 -O2 -w -c /home/claude/son9/uzun/boyut.cpp -o $T/b/boyut.o && g++ -std=c++20 -O2 -w -pthread $I -c $core/nr_renodx.cpp -o $T/b/motor.o && g++ $T/b/boyut.o $o $T/b/motor.o -pthread -l:libvulkan.so.1 -o $T/boyut && ls -la $T/boyut | cut -c24-90
