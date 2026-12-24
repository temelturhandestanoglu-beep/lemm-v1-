#!/bin/bash
# kur.sh W H : bes motorla kimlik programlari (/home/claude/son9/prog/kim/AD-W); eski: 470134b9 p, ea986d71 e1, f62a7741 e2, b744cd7f e3; yeni agac y
. /home/claude/hiz/ortam.sh; K=/home/claude/son9/prog/kim; mkdir -p $K; W=$1; H=$2; A=/home/claude/sade/kaynak; cd $A
for v in p:470134b9 e1:ea986d71 e2:f62a7741 e3:b744cd7f; do a=${v%%:*}; [ -d $K/k-$a ] || { mkdir -p $K/k-$a; git archive ${v#*:} third_party/mochizuki/windows/src | tar -x -C $K/k-$a; }; done
mkdir -p $K/f$W; sed -e "s/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = $W, H = $H,/" -e "s/W==128 \&\& H==72/W==$W \&\& H==$H/" -e 's/^int main(/int fast217Main(/' tests/fast217.cpp > $K/f$W/fast217_fixture.inc
for a in ${3:-p e1 e2 e3 y}; do c=$K/k-$a/third_party/mochizuki/windows/src/core; [ $a = y ] && c=$A/third_party/mochizuki/windows/src/core; ek=; [ $a = p ] && ek="-DYAYIN"
sed -e 's/^int main(int argc, char\*\* argv)$/int sade217Main(int argc, char** argv)/' tests/sade217.cpp > $K/f$W/sade217.cpp
[ $a = p ] && { mkdir -p $K/fp$W; cp $K/f$W/fast217_fixture.inc $K/fp$W/; sed -e 's/^int main(int argc, char\*\* argv)$/int sade217Main(int argc, char** argv)/' -e 's/^        s\.fast_sade = .*$//' -e 's/stage\.sade_active()/0u/' tests/sade217.cpp > $K/fp$W/sade217.cpp; i=$K/fp$W; } || i=$K/f$W
g++ -std=c++20 -O2 -w -pthread -I$LEMMYLEVNI_VULKAN_HEADERS -I$c -I$i -Itests /home/claude/son9/kimlik/kimlik.cpp $c/nr_renodx.cpp -l:libvulkan.so.1 -o $K/$a-$W || echo "$a HATA"; done; ls -la $K | grep -- "-$W" | cut -c24-90
