# Merkez serisinde yerel Vulkan tekrarının denetimi

**İki yerel kayıt da V3 kontrolünden geçmedi.** Puanlama yalnız [CI ana vekil](evidence/centre-base.txt) ve [CI alternatif vekil](evidence/centre-alt.txt) kayıtlarını kullanır. [Yerel ana vekil](evidence/local/centre-base.txt) ve [yerel alternatif vekil](evidence/local/centre-alt.txt) kayıtlarını farkların incelenmesi için ayrı tuttuk. Bu iki ek koşu CI kare toplamına girmez.

| Vekil | Kontrol | Farklı ölçüm satırı | Farklı sayısal alan | Kaydırmada en büyük `temporal` farkı |
| --- | --- | ---: | ---: | ---: |
| base | V3 | 42 / 135 | 238 / 2.180 | 0,00000701819115 |
| base | Shield | 57 / 136 | 443 / 2.184 | 0,00000300532269 |
| alt | V3 | 55 / 135 | 334 / 2.180 | 0,00000764755681 |
| alt | Shield | 64 / 136 | 494 / 2.184 | 0,00000838886036 |

Son sütun sekiz kaydırma hızında `PROW temporal` ölçüsünün yerel ve CI kayıtları arasındaki en büyük mutlak farkıdır. Bu ölçü, [kaydırma deneyinde](../koruma/pan.cpp) boş duvarın referanstan sapmasının hareket hizalaması sonrası kareler arasında ne kadar değiştiğini RMS cinsinden gösterir. Örneğin `alt` vekilinde 0,125 hızında Shield’ın değeri CI’da 0,51143470750056, yerel çalıştırmada 0,51144309636092 oldu.

Her dosyada 691 satır var. V3, Shield ve üç aday birlikte değerlendirildiğinde `base` için 258, `alt` için 318 satırda en az bir sayı farklı. Her iki vekilde de başlıklar, kilitler ve kare sayıları aynı. Ölçüm alanları sayılırken yöntem ve sahne kimlikleri, hız ve maske adları dışarıda bırakıldı. Toplamları, etkinlik sayaçlarını ve yinelenen ölçüleri de saydık. Bu sayılar bağımsız örnek sayısı veya fark görülen piksel sayısı olarak yorumlanamaz.

## Nasıl doğrulanır?

Depo kökünde çalıştırın.

```sh
python3 -B arastirma/sade-v4/odak/localcheck.py
```

[Betik](localcheck.py) dört dosyanın SHA-256 özetlerini doğrular. [Asıl okuyucu](replay.py) her iki CI kaydını kabul etmeli ve iki yerel kaydı da önceki V3 kontrolünün uyuşmadığı gerekçesiyle reddetmelidir. Başka bir hatayla durması denetimi geçirmez.

Okuyucu V3’te durduğu için Shield denetimini ayrıca sınadık. Her vekilde kabul edilmiş kaydın bellekteki kopyasına yerel Shield kaydından yalnız 0,125 hızındaki `temporal` değerini aktardık. İki kopya da Shield uyuşmazlığı nedeniyle reddedildi. Betiğin başarıyla bitmesi, bu retlerin beklendiği gibi gerçekleştiğini gösterir.

Her iki ortamda yazılımsal Vulkan kullanıldı. Kayıtlar farkın sürücüden, derleyiciden ya da başka bir etkenden kaynaklandığını ayırmaya yetmez. Eşitlik koşulunu gevşetmedik.
