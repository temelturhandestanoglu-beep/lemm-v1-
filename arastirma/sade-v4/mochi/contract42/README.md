# 3,00 V3 · İki yuvanın geçmişi hangi görüntüye benziyor?

**Son ikinci geçiş girdisini H₀ yerine koyma fikri, ölçülen şeritte çok az merkezi değiştirirdi.** Üç açılmada 6.456 merkezden Small'da 17'si, Silver'da 200'ü farklı. En büyük fark tek FP16 basamağı. Şeritsiz eşlerde H₀ ile son P₁ tam eşit. Bu sonuç, geçmişteki yanlış yüzeyin ortadan kalktığı anlamına gelmez. İki görüntü aynı önplanı içeriyor olabilir.

## Girdiler ve bağımsız denetim

[Small](../stages42/small-3-v3.json) ve [Silver](../stages42/silver-3-v3.json) için önceden alınmış 320 × 320 şerit ve şeritsiz ikiz kayıtları kullanıldı. [Hesap](contract.py) iki kaynak JSON'un SHA-256 değerini sabitliyor. Her modelin iki ayrı işlemindeki kayıt, başlatma bilgisi, durum kodu, günlük özeti, güç, yuva, çağrı ve geçmiş tüketim sırasını kontrol ediyor. Kullanılan sekiz ham FP16 akış ve sekiz RGBA8 çıkışın özetlerini yeniden hesaplıyor. Aynı satırları veren tekrarlar birer kez sayılıyor. Müdahale kollarından görüntü okunmuyor. İlk denetimde Small'ın 77 gönderimi Silver'a da beklenince denetim durdu. Silver için kayıttaki 153 gönderim ayrı sınandı.

P, H ve N sırasıyla o çağrının giriş, hareketle örneklenmeden önceki geçmiş ve ağ yanıtı. RGB16F değer farkları 255 ile çarpıldı. Y ekranın RGB8 kodu. Bir merkezde en az bir kanal farklıysa merkez bir kez sayıldı. RMS üç kanalın tümünü kapsıyor. Koordinatlar sıfır tabanlı (x,y). İlk fiziksel karede iki çağrı var. Sonraki t kareleri izde t+1 sırasında.

## İlk geçiş

H₀(t) önceki kare alanında kayıtlı olduğundan P₁(t−1) ile aynı koordinatta karşılaştırıldı. İkinci kez hareket taşınmadı. Her satırda 102.400 piksel ve [önceki ölçümle aynı](../stages42/score.py) 8 × 269 yeni açılan merkez var. Son iki sütun o güncel açılmada şeritli ve şeritsiz koşuların farkı.

| Ağ | t | H₀ ≠ P₁ tüm kare | H₀ ≠ P₁ açılma | N farkı RMS | Y farkı RMS |
|---|---:|---:|---:|---:|---:|
| Small | 2 | 11 | 0 | 1,048 | 2,268 |
| Small | 4 | 68 | 14 | 0,704 | 1,770 |
| Small | 6 | 10 | 3 | 1,078 | 1,520 |
| Silver | 2 | 226 | 69 | 1,774 | 2,546 |
| Silver | 4 | 97 | 51 | 2,943 | 5,957 |
| Silver | 6 | 204 | 80 | 1,297 | 2,206 |

Tüm görüntüde üç kare toplamı Small 89, Silver 527 farklı merkez. İki ağda da tepe 0,124512 kod. İki ağın her birinde 6.451 açılma merkezi ekran çıktısında şeritsiz ikizden farklı. Small t=2 örneğinde açılmada H₀ ve P₁ tamamen aynı olmasına rağmen Y farkı 6 koda ulaşıyor. Merkez eşliği, ağın çevreden veya hareketle kaydırılmış başka bir adresten etkilenmesini dışlamaz. Bu hesap H'yi değiştirip ağı yeniden çalıştırmadı.

## İkinci geçiş

H₁(1) ilk çift çağrıdaki clamp(P₁+D₁) ile tüm görüntülerde aynı. Burada D₁=N₁−P₁, dolayısıyla karşılaştırılan değer sınırlanmış son N₁. Sonraki t=3,5,7 için bu ölçüm artık t−2'den geliyor. H₁'in alanı t−1. Aynı ekran koordinatını doğrudan çıkarmak geçen sürede örtülen duvarı önplanla karşılaştırabiliyor. Örneğin Small t=3'te (64,21) farkı 212,370 kod.

Bu yüzden ikinci hesapta t−1 şeridini t−2'de sekiz piksel sola eşledim, görünür kalan duvarı yerinde tuttum. t−1'de yeni açılan 2.232 merkez eşsiz olduğu için dışarıda. M bu adres eşlemesi. Her satırda kalan yüzey sayısı 100.168. A, clamp(M(N₁)). B, clamp(N₀(t−1)+M(D₁)). B gözlenen daha yeni ilk yanıtı taban alıyor. İkisi de sıradan sayısal karşılaştırma. Saklanan iç artımın, güvenin, dolgunun veya stilin birebir ölçümü yok.

| Ağ | t | H₁−A RMS | H₁−B RMS | B ile duvar RMS | B ile önplan RMS | B ile en büyük fark ve adres |
|---|---:|---:|---:|---:|---:|---|
| Small | 3 | 0,644 | 0,306 | 0,113 | 1,107 | 7,782 (48,21) |
| Small | 5 | 0,720 | 0,250 | 0,105 | 0,886 | 5,603 (66,22) |
| Small | 7 | 0,568 | 0,236 | 0,079 | 0,863 | 5,479 (82,21) |
| Silver | 3 | 0,760 | 0,637 | 0,174 | 2,377 | 14,319 (48,299) |
| Silver | 5 | 0,645 | 0,603 | 0,221 | 2,182 | 11,704 (64,299) |
| Silver | 7 | 0,693 | 0,741 | 0,192 | 2,775 | 13,510 (81,298) |

Şeritsiz eşte B'nin farkı her iki ağda en çok 0,031128 kod. Şeritli Silver t=7'de B'nin tüm eşlenmiş yüzey RMS'i A'nın üstüne çıkıyor. En büyük farklar şeridin üst veya alt sınırına yakın. Bu, doğru geçmişin hangisi olduğunu veya farkın salt yuvarlama, güven, vektör ya da dolgu nedeniyle oluştuğunu kanıtlamıyor.

**Kapsam** yalnız V3, 3,00, bu sentetik şerit ve bu iki gerçek ağla sınırlı. V4'te ikinci girişin, taşınan artımın, ortak sayacın ve görüntü işlemenin eşliği ayrı doğrulanmalı. V4 kalite ya da hız sonucu çıkarılamaz.

## Tekrar

```bash
cd /workspace/sade/arastirma/sade-v4/mochi/contract42
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1
taskset -c 1 nice -n 13 python3 -B -m unittest -v test_contract
taskset -c 1 nice -n 13 python3 -B contract.py
```

[Sonuç](contract.json) ikinci hesapta birebir doğrulandı. [Dört birim testi](test_contract.py) geçti. Ölçülen en yüksek yerleşik bellek 41.140 KiB. Varsayılan komut kayıt yazmaz. İlk oluşturma için `--save` yalnız dosya yoksa kullanılabilir.
