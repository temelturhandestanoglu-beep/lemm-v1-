#!/bin/bash
# san.sh TOHUM KARE DERINLIK [TAKAS] : ASan + UBSan ile karma kosu
. /home/claude/hiz/ortam.sh; export NR_RDX_DIRECT_READBACK=1 LP_NUM_THREADS=1 ASAN_OPTIONS=detect_leaks=1:halt_on_error=1:abort_on_error=0:protect_shadow_gap=0 UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1 LSAN_OPTIONS=suppressions=/home/claude/genel/lsan.txt; T=/dev/shm/karma; S=/home/claude/son9/prog/urt3/spv; N=/home/claude/son9/prog/urt3/net.spv
$T/karma-san-640 $N $S $1 ${4:-00} $2 $3 /dev/null $T/san-$1.oz $T/resim.rgb 1600 900 > /tmp/san-$1-$3.log 2>&1; echo "tohum $1 derinlik $3: cikis $? | $(tail -1 /tmp/san-$1-$3.log | cut -c1-160) | $(grep -c 'ERROR: AddressSanitizer\|runtime error\|ERROR: LeakSanitizer' /tmp/san-$1-$3.log) bulgu | $(date +%T)"
