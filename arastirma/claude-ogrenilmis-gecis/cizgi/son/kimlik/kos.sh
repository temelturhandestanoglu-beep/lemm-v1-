#!/bin/bash
# kos.sh W [az] : V1-V3'u yeni motorla ve ait olduklari paketin motoruyla; Ortak Hizli ve Ekstrapolasyon'u yeni ve yayimlanan motorla oynatir, ozetleri karsilastirir
. /home/claude/hiz/ortam.sh; export NR_RDX_DIRECT_READBACK=1; K=/home/claude/son9/prog/kim; W=$1; N=/home/claude/son9/prog/urt3/net.spv; Y=/home/claude/son9/prog/urt3/spv
AZ=$2
for t in "1 e1 V1" "2 e2 V2" "3 e3 V3" "0 p Ortak" "4 p Ekstra"; do [ -n "$ATLA" ] && [[ " $ATLA " == *" ${t##* } "* ]] && continue; set -- $t $AZ
 $K/$2-$W $N $K/s-$2 $1 $4 2>&1 | grep "ekran\|HATA" | sed 's/ sade .*//' > $K/a-$3-$W.txt; $K/y-$W $N $Y $1 $4 2>&1 | grep "ekran\|HATA" > $K/b-$3-$W.txt; sed 's/ sade .*//' $K/b-$3-$W.txt > $K/c-$3-$W.txt
 if cmp -s $K/a-$3-$W.txt $K/c-$3-$W.txt && [ -s $K/a-$3-$W.txt ]; then echo "$3 $W: $(wc -l < $K/a-$3-$W.txt) dizinin hepsi bit bit ayni ($2 motoru = yeni motor)"; else echo "$3 $W: FARKLI"; diff $K/a-$3-$W.txt $K/c-$3-$W.txt | head -6; fi; done
echo "V2 = V3 (yeni motor, $W): $(diff <(sed 's/ sade .*//' $K/b-V2-$W.txt) <(sed 's/ sade .*//' $K/b-V3-$W.txt) | grep -c '^<') dizi farkli"; date +%T
