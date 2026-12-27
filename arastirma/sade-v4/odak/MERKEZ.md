# Merkez ve renk tepkisi · 3,00

**V3 kullanımda.** 11 serideki 43 V4 araştırma adayının her biri en az bir koşulda geriledi. İki yeni seri [Merkez](JOINT.md) ve [Renk tepkisi](TONAL.md) ile devam edildi. 2,00 ve 1,00 henüz bağımsız geliştirmeye açılmadı. Araştırma çıktısı ürüne alınmadı.

## Tek adayda neler değişti?

Ochre, aşağıdaki yedi yazılımsal Vulkan ölçümünün ortalamasında V3’ün altına indi. Ortalamadaki kazanç her koşula taşınmadı. Küçük değer daha iyi. Son sütunda her ölçünün ayrı karşılaştırıldığı, V3’ten kötü çıkan koşul sayısı var.

| Ölçüm | V3 | Shield | Relief | Ochre | Ochre kayıp |
|---|---:|---:|---:|---:|---:|
| Koyu düz iz | 0,09646 | 0,10645 | 0,05341 | 0,06554 | 1 |
| Koyu düz dalgalanma | 0,07458 | 0,10023 | 0,06142 | 0,07224 | 5 |
| Koyu doku izi | 0,82018 | 0,63933 | 0,60031 | 0,61941 | 0 |
| Koyu doku dalgalanması | 0,64926 | 0,63797 | 0,62882 | 0,61204 | 0 |
| Renkli duvar izi | 0,40768 | 0,34247 | 0,34439 | 0,33694 | 0 |
| Renkli duvar dalgalanması | 0,43249 | 0,47808 | 0,45011 | 0,42569 | 3 |
| Işık sonrası ilk altı kare | 0,71453 | 0,52756 | 0,49979 | 0,62003 | 7 |

Düz duvardaki en büyük iz artışı ilk vekilde 30 kare/sn hızda +0,01564, en büyük dalgalanma artışı aynı vekilde 45 kare/sn hızda +0,01476. Sekiz düz duvar koşulu var. Koyu dokuda dört koşulun ikisinde tepe hata arttı. En yüksek hata 16 koddan 17 koda çıktı. [Bütün koşullar ve en kötü örnekler](evidence/tonal_motion.json) ortalama hesabının yanındadır. Relief’in düz duvar izi daha düşük, renkli duvar dalgalanması ise V3’ten yüksek. İki yöntemin iyi sonuçları tek adayda toplanmadı.

## Geçişi ne engelliyor?

- [Sabit görüntü](TONALENERGY.md). Ochre’ın N3 hatası 4,05875’ten 3,98253’e düşerken N1 hatası 7,61032’den 7,65443’e çıktı. 288 bölgenin 201’inde N3 geriledi. N3’e karşı ayrıntı hatası 1,99260’tan 1,92815’e indi, 42 bölgede yükseldi. 64.119 pikselde V3’te görülmeyen bir koddan büyük yerel parlaklık aşımı var. Bu sayı doğrudan görünür halo sayısı değildir. Dokuz JPEG aynı sahneye aittir. Statik güç ile eşleşen bir NVIDIA ayarı veya oyunlar arası üstünlük doğrulanmadı.
- [İnce çizgiler](evidence/lines_tonal.json). 18.432 renk geçişinde V3 sabitken 492 yeni renk adımı var. 192 koşulun 164’ünde renk adımı büyüdü. Ayrı [2.304 koşulda](evidence/transfer_tonal.json) 7.136 yeni renk adımı ve 2.002 kayıp var.
- [Kısmi örtü](UNSEEN.md). 120 yeni işlemci akışının 96’sında Ochre’ın RGB hatası arttı. Hedefe göre ortalama mutlak hata 2,1292’den 2,3161’e çıktı. Kayıtlar her koşulun en kötü karesini, pikselini ve 5 × 5 bölgesini içeriyor. 10 girdili CPU ölçümü ile yeniden örneklenmiş önceki renk sağlanan karşı deney ayrıdır.
- [Merkez işareti](JOINTDIAG.md). Aynı Vulkan sahnesinde yalnız bir satır çıkarıldığında Relief’in yeni renk adımı 13.676’dan 14.203’e çıktı. Bu bilgi ilk açılmayı değiştirmedi. [Ayrı 176 CPU akışında](SURFACE-CPU.md) aynı işaretle yeni RGB adımları azalırken ikinci açık kare hatası arttı. [Uzun harekette](JOINTLONG.md) duruş kayıpları 32 koşulun tamamında izlendi.
- [Aritmetik](TONALPARITY.md). Dört sayısal sınavda Vellum 57, Agate 8 kanal karşılaştırmasında 0,0001 kodu aştı. İki işlem sırası değişikliği toplam ihlali azaltsa da yok etmedi. Özgün kayıt [42e0718](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/42e071878440b6e63a7389e309ba0e5194cbdc2e) içinde saklandı. İlk kaynak listesinde ortak shader.py özeti tonalshader.py özetinin üzerine yazılmıştı. Anahtarları ayırıp iki deneyi tekrarladık. Dört temiz kaynak, çekirdekler, SPIR-V dosyaları, tüm ihlal konumları ve ölçümler önceki kayıtla birebir eşleşti. İki adayın reddi değişmedi.
- [Maliyet](evidence/cost-tonal.json). Ochre’ın eniyilenmiş SPIR-V programında 674 okuma, 131 yazma ve 15 bariyer korundu. Aritmetik komut sayısı 10.754’ten 10.885’e çıktı. FPS, düşük yüzdelik FPS, kare süresi, mikro takılma, giriş gecikmesi, uzun oyun kararlılığı ve fiziksel RX 9070 XT ölçülmedi. llvmpipe üzerinde eğitilmiş ağ denetimi 77 koduyla reddedildi. 32’li yürütme ve açık bellek yerleşimi eksik. Bu ret yazılım vekil ölçümlerinden ayrıdır.

## Kaldığımız yer

[İki katkıyı güncel tutan kontrol](SYNCED.md) ölçülen hatayı üç parçaya ayırdı. Koyu örtü altında V3’ün tam güncel iki katkıda kalan ortalama kare hatası 6,0821 kod². Ochre’da bu değer 9,3729. Geçmişin etkileşim dahil net etkisi 3,9365’ten yaklaşık 0,5022’ye indi. Sadece geçmişi düzeltmek bu veri üzerinde yeterli olmayacak.

Bir sonraki mimari için koyu merkezde iki ardışık katkının örtüştüğü sabit cevabı ve yeni ölçülen katkının güvenilirliğini ayrı modelle. Durağan renk hatasını azaltırken toplam etkiyi, ek etkiyi ve ince doku kazancını her stilde ölç. Süreklilik için 120 akışı artık bilinen karşı örnek olarak kullan. Katsayı hesabına katma. Yeni akışları model ve sınav aynı anda dondurulduktan sonra aç. İlk dört simülasyon grubunu, 288 görüntü bölgesini, 32 uzun hareket koşulunu, yeni işaretli karşı deneyleri, [önceki kayıpları](evidence/all_regressions.json), [Merkez kayıplarını](evidence/joint_regressions.json) ve [renk tepkisi kayıplarını](evidence/tonal_regressions.json) koru.

[Tekrar adımları ve kayıtlar](MERKEZ-REPLAY.md)
