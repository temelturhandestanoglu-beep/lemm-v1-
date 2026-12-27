# İki farklı geçişte ölçümün yaşı

[Ön kayıt](RELAY-PLAN.md) · [Kaynak üretimi](relay25.py) · [Ham metrikler](evidence/relay25stats.json) · [Komut sayıları](evidence/relay25cost.json)

3,00, iki vekil ağ, altı açık yaş. Her koşul için V3'e göre mutlak iz ve zamansal RMS yüzdesi. Eksi iyileşme. Sekiz koşulun her birinde yöntem tek başına değerlendirildi.

|Koşul|Link|Chord|Relay|
|---|---:|---:|---:|
|Düz 30 A|−84,36 / −22,83|−84,42 / −22,76|−83,96 / −21,83|
|Düz 30 B|−61,83 / −23,53|−61,83 / −23,53|−65,11 / −26,52|
|Düz 60 A|−96,25 / −39,50|−96,55 / −39,92|−96,06 / −38,12|
|Düz 60 B|−23,18 / +6,69|−23,18 / +6,69|−49,51 / +5,75|
|Doku 30 A|−84,62 / −35,45|−84,62 / −35,45|−84,62 / −35,45|
|Doku 30 B|−71,91 / −10,41|−71,91 / −10,41|−71,91 / −10,41|
|Işık A|−77,99 / −47,02|−77,99 / −47,02|−77,99 / −47,02|
|Işık B|−76,31 / −44,87|−76,31 / −44,87|−76,31 / −44,87|

Relay’de 60 B için hata hareketi toplamı 3318, V3 için 2967 kod². İlk yaşta iki yuvanın mutlak hatası sırasıyla 1159 ve 189 kod. İkinci yaşta 949 ve 39 kod, üçüncüde 108 ve 0. Son üç yaş sıfır. İlk iki yaşta birinci yuvanın hata payı 2108/2444. İkinci yuvada iyileşen yaklaşım, artık ilk yuvada önceki karşı çağrının güvenine bağımlı.

Kaynakta destek yokken Chord ve Relay, Bridge’in ikinci denkleminde bölmeyi çarpmadan önce yapıyor. Yuvarlamanın eşitliği varsayılmıyor. Her üç yöntemin de olaysız eşi ve erken maske dışı çıktısı Variance ile bayt bayt aynı. Yerel renk sıçraması ve grup kenarı riskleri ayrıca sınanmalı. Link, Chord, Relay matematik komutu sayıları sırasıyla 11961, 11970, 12328. V3'te 10754. 674 okuma, 131 yazma, 15 bariyer aynı. Statik sayı, performans sonucu vermez.

```
python3 -B relay25.py "$ORCHARD" "$RELAY"
python3 -B -c "import transportstats as t,relay25 as r;t.main(r,'relay25stats')" "$ORCHARD" "$WEIGHT" "$RELAY"
python3 -B phasecost.py --out relay25cost "$RELAY"
```

768 yeni yerel yazılımsal Vulkan karesi. Gerçek NVIDIA görüntüsü veya fiziksel GPU hakkında sonuç yok. 60 B'deki kayıp tek başına geçişi engelliyor.
