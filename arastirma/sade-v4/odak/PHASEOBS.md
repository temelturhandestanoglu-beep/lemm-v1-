# Açılan yüzeyde ilk iki ağ çağrısı · 25

[Ön kayıt](PHASEOBS-PLAN.md) · [ham değerleri kaydeden geçiş](phasecapture.py) · [ölçüm](phaseobs.py) · [sayısal kayıt](evidence/phaseobs.json) · [geçiş alt sınırı](SETTLEMENT.md)

3,00. İki vekil ağ, bilinen dört koşul, karakterli ve karaktersiz eş, on iki kare. On iki farklı okuma geçişi ile toplam 2.304 yazılımsal Vulkan karesi. Bunların 192’si değişmemiş Variance. Tüm merkezin altı yaştaki RGB8 özeti eski deneyle birebir tutuyor. Altı bayrak, iki eşin kaynak renkleri ve FP16(R − I) = N doğrulandı. Beş RGB alanı, kontrol ve bayraklar için tam kare SHA-256 kayıtları saklandı. Herhangi bir oyun veya fiziksel GPU ölçülmedi.

## Düz yüzeydeki arıza

60 koşulunda her yuvada 2.373 merkez var. İlk yaşta yuva 0'ın I girdisi her iki ağda da karaktersiz eşle aynı. Yuva 1'de 2.373 girdinin **tamamı farklı**. Hiçbirinde olaylı taraf X ile başlayıp eş farklı bir girdiden başlamadı. Yanlış öncül renk I üzerinden geçerli görünen yeni bir N üretiyor. Sırf N güncel diye ona güvenmek bu hatayı korur.

| Koşul ve ağ | İlk yaş, yuva 0 | İlk yaş, yuva 1 | İkinci yaş, yuva 0 | İkinci yaş, yuva 1 | Son sütunda I,N,O eşitken kalan |
|---|---:|---:|---:|---:|---:|
| Düz 60 A |1424|2923|1242|183|165|
| Düz 60 B |1109|3054|1433|1084|984|
| Düz 30 A |2687|6839|2258|1488|1482|
| Düz 30 B |2739|4757|1941|166|164|

Hücreler olaysız Variance RGB8'e mutlak kanal hatasının toplamı. İkinci yaşta iki yuvada da I düzeliyor. Yuva 1'in katkıları da eşitse geriye gösterim, geçerlilik veya duvar düzeltmesinin bıraktığı fark kalıyor. Yuva 0'ın O alanında ise önceki yanlış çağrının sonucu kalabiliyor.

## Bilginin sınırı

Aynı ağ ve koşulda yuva + X ile düz 60 için mümkün olan en küçük mutlak hata 424 ve 152. N eklenince örnek içinde sıfır. Bu sonuç bilinen veriyi ezberleyebilen bir tablo için alt sınırdır. Gölgede değişen ışık ve doku için yeterli olmaz. Koyu doku 30'da X,N ile 1.094 ve 478, I ve O da eklenince 38 ve 1. Dört eksen komşusu ve R eklenince ilk ağda hâlâ 24 çelişkili küme ve 26 kod kaçınılmaz hata var. Her anahtarın örnekleri, tamsayı ve reel karesel sınırları kayıtta. [Yerel afin inceleme](PHASEIDENT.md) de eksik yanıtın her yüzeyde çözülemeyeceğini gösteriyor.

## Çoğaltma

Önceki Orchard ölçüm dizini ve aynı llvmpipe ile aşağıdaki iki komutu sırayla çalıştır. İkinci komut kaynak, ikili ve önceki kontrol özetlerini doğrular. Bağımsız değerlendirmede olaysız eş yalnız ölçüm için kullanılabilir.

```
python3 -B phasecapture.py "$ORCHARD" "$PHASE"
python3 -B phaseobs.py "$ORCHARD" "$PHASE"
python3 -B -m unittest test_phasecapture test_phaseobs
```

Sekiz yerleşik konumun bilgisi bundan sonraki ayrı incelemenin konusu. İlk sınanacak ayrım, ilk ve ikinci yuvada farklı katkının güvenilir olması.
