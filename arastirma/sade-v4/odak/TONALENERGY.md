# 3,00 · Tonal’ın son çıkıştaki etkisi

**Dört adayın da toplam etkisi ve üçüncü aşama katkısı üç stilin her birinde V3’ten yüksek.** Ayrılmış 288 bölgede genel N3 hatası dört yöntemde de azaldı, N1 hatası arttı. N3’e en yakın aday Timbre oldu. Ancak 198 bölgede N3 hatası arttı ve 178 bölgede toplam etki azaldı.

[Önceki ölçümdeki](ENERGY.md) gibi X giriş, Q ikinci geçiş, Y sınırlama sonrası son RGB çıkışı. İlk dört sütun 8 bit kod ölçeğinde RMS uzaklığı. Son üç sütun aynı bölgedeki V3 ölçüsüne göre toplam etkinin azaldığı, ek etkinin azaldığı ve N3 hatasının arttığı bölge sayılarını veriyor.

| Yöntem | Y−X | Y−Q | Y−N3 | Y−N1 | X azalan | Q azalan | N3 gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 14,341154 | 1,826603 | 4,058750 | 7,610320 | 0 | 0 | 0 |
| Timbre | 14,512541 | 2,034465 | 3,958922 | 7,678739 | 178 | 115 | 198 |
| Ochre | 14,496321 | 2,016276 | 3,982528 | 7,654427 | 178 | 118 | 201 |
| Vellum | 14,553495 | 2,064125 | 4,028911 | 7,713566 | 210 | 167 | 193 |
| Agate | 14,511079 | 2,051506 | 3,980656 | 7,681154 | 183 | 146 | 190 |

Natural’da N3 hatası dört adayda da 0,166–0,282 kod azaldı, N1 hatası 0,240–0,334 kod arttı. Cinematic’te dört adayın da N3 hatası arttı. Standard’da Timbre ve Agate her iki hedefe de yaklaştı. Tüm sonuçlar aynı sahnenin sabit JPEG görüntülerine ait.

[96 eğitim bölgesinde](TONAL.md) dördü de son çıkışta X ≥ 14,03, Q ≥ 1,94 ve N1 ≤ 7,46 tasarım koşullarını sağladı. Bu eşikler eğitim bölümünün tamamı için tanımlandı.

[Betik](tonalenergy.py) `c32b5a1` kaydındaki dört yönteme yalnız X, P ve Q verdi. V3 yalnız karşılaştırmada kullanıldı. [Yeni kayıtta](evidence/energy_tonal.json) önceki dokuz yöntem, bölge kimlikleri, hedef uzaklıkları ve eşlenmiş ölçüler [eski kayıtla](evidence/energy.json) birebir eşleşti. Odak dizininde tam tekrar ve ardından yalnız kayıt denetimi için şu komutları çalıştırın.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B tonalenergy.py "$DATA"
python3 -B tonalenergy.py
```
