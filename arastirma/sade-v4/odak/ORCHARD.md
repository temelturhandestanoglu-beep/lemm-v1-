# 23. seri · İki renk ekseni · 3,00

**V3 kullanımda kalacak. Olive, Cherry, Plum ve Quince elendi.** Dört aday da koyu dokudaki izi ve dalgalanmayı ortalamada azalttı. Düz koyu duvarda ikisi de arttı. Aynı sahnenin ayrılmış bölgelerinde NVIDIA’nın üçüncü değerlendirmesine uzaklık azalırken birinci değerlendirmesine uzaklık arttı. Tek bir yöntemin bütün eşikleri geçtiği gösterilemedi.

[Ön kayıt](ORCHARD-PLAN.md) · [Tekrarlama](ORCHARD-REPLAY.md) · [Özet](evidence/orchard_summary.json) · [Aday başına gerilemeler](evidence/orchard_regressions.json) · [İki CI işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52076094567)

## Geçersiz geçmişte yalnız güncel renk yönü

Olive ve Cherry ilk katkıdaki renk değişimini, Plum ve Quince ayrıca iki geçişin girişe göre değişimlerinin toplamını kullanır. Cherry ve Quince’te eksik katkının henüz açıklanmamış kısmı güncel katkı doğrultusuna izdüşürüldü. İki çifte de aynı geçerli geçmiş işlemi uygulandı. Bu ortak değişiklik ile 22. seriye göre renk değişikliğinin etkisi tek başına ayrıştırılamaz. Ek düzeltmenin toplam etkisi aynı seri içindeki eşlerden ölçülebilir.

## Yazılımsal Vulkan · İki ağ

İz ve dalgalanma ölçülerinde daha düşük değer daha iyi. Son sütun ışıkta ilk altı kareye ait ortalama hata. Birim RGB8 kodu. [Tüm koşullar](evidence/orchard_motion.json) ve [yerel yüzey ölçümü](ORCHARDSURFACE.md) ayrı.

| Yöntem | Düz iz | Dalga | Dokulu iz | Dalga | Renkli iz | Dalga | Işık |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Hazel | 0,10918 | 0,12169 | 0,49448 | 0,62150 | 0,34721 | 0,49544 | 0,37483 |
| Holly | 0,14078 | 0,22188 | 0,49608 | 0,63706 | 0,39211 | 0,58385 | 0,37117 |
| Aspen | 0,08063 | 0,08444 | 0,46956 | 0,61589 | 0,34550 | 0,48785 | 0,35202 |
| Rowan | 0,17603 | 0,29990 | 0,47057 | 0,62955 | 0,39460 | 0,58593 | 0,34871 |
| Olive | 0,12937 | 0,08923 | 0,45414 | 0,62045 | 0,33649 | 0,47473 | 0,46942 |
| Cherry | 0,13123 | 0,15843 | 0,45570 | 0,63113 | 0,36277 | 0,52836 | 0,46676 |
| Plum | 0,12920 | 0,10770 | 0,46016 | 0,60977 | 0,34183 | 0,48372 | 0,37568 |
| Quince | 0,12429 | 0,16185 | 0,46066 | 0,61918 | 0,37545 | 0,55365 | 0,37313 |

Plum’da koyu dokuda iz %43,90 ve dalgalanma %6,08 düştü. Düz duvarda iz %33,94, dalgalanma %44,42 arttı. Düz duvarda sekiz dalgalanma kaybı var. En büyük artış ilk ağda 60 kare/sn’de +0,06716 kod. Renkli duvarda sekiz koşulun altısında dalgalanma arttı. Işıkta düzeltme ortalama hatayı %47,42 azalttı, ikinci ağda kararma ve beş karelik parlama sonrası kayıp kaldı.

[İki ağdaki yerel ölçümde](ORCHARDSURFACE.md) 1.344 kare ve 144 CI satırı eşlendi. İkinci ağda düz 30 koşulunda Quince’in Plum’a göre fazladan 5.191 kod kare zamansal hatasının 4.091’i ek düzeltmenin kapanışında oluştu. Bu nedenle geçersiz geçmişte izdüşümü varsayılan yöntem olarak seçmedik.

## Gerçek görüntü · Aynı Witcher 3 sahnesinden üç stil

[96 eğitim ve 288 ayrılmış bölge](ORCHARDENERGY.md) ayrı tutuldu. N1 ve N3 birinci ve üçüncü değerlendirmeler. Bunlar Sade’nin güç seviyeleriyle eşlenmedi. Aynı sahnenin farklı bölgeleri farklı oyunlara genelleme kanıtı sağlamıyor.

| Yöntem | N1 RMS | N3 RMS | N3’te kötü bölge / 288 |
|---|---:|---:|---:|
| V3 | 7,61032 | 4,05875 | 0 |
| Shield | 8,77165 | 3,52203 | 104 |
| Hazel | 7,62818 | 4,05286 | 187 |
| Aspen | 7,55611 | 4,07855 | 199 |
| Olive | 7,62464 | 4,03445 | 195 |
| Cherry | 7,62464 | 4,03445 | 195 |
| Plum | 7,62075 | 4,03031 | 188 |
| Quince | 7,62075 | 4,03031 | 188 |

Plum’ın N3 ortalaması %0,70 daha iyi. Sürekli hassasiyette 188 bölgede, aday ve V3 birlikte FP16 üzerinden RGB8’e saklandığında 195 bölgede N3 hatası daha yüksek. Saklanan iki sonuçta N1 için kayıp sayısı 86. Yerel gölge ve materyal kayıpları ortalamada gizlenebilir. Hareketli gerçek NVIDIA görüntüsü ve derinlik algısında üstünlük doğrulanmadı.

## CPU · Uzun dizi ve bağımsız sahne

[43.200 karelik dizi](evidence/long_orchard.json) 32 koşulda doğru ve bozuk hareket rehberini ayrı tutar. Doğru rehberle kamera durduğunda Plum’ın zamansal RMS değeri 0,7073’ten 0,5396’ya düştü. RGB hatası 5,3330’dan 5,7357’ye çıktı ve 32 koşulun tamamı geriledi. Bozuk rehberde duruş sırasındaki RGB hatası 5,4526’dan 5,7896’ya çıktı.

[İki kez dönüşte](LOOPSHADE.md) olaylı, karaktersiz ve ışığı sabit üç akışın her biri 816 kare. İlk dönüşteki ortalama RGB farkı 0,9003’ten 0,5486–0,5553 aralığına indi. Son durağan bölümde dört aday da 32 koşulun tamamında hedefin daha uzağında. Plum için en büyük yerel artışlar aşağıda, indisler sıfırdan.

| Hata artışı | Koşul | Kare | Merkez | V3 | Plum |
|---|---|---:|---|---:|---:|
| Tüm kare | 35×25, 39, fine, faz 1, doğru | 22 | — | 5,5299 | 7,4561 |
| 5 × 5 bölge | 28×20, 39, wide, faz 0, bozuk | 22 | 9, 11 | 0,8086 | 4,5980 |
| Tek kanal | 35×25, 39, wide, faz 0, bozuk | 12 | 14, 5 | 1 | 8 |

[Önceki çit](ORCHARDLATTICE.md) ve [Prism](ORCHARDPRISM.md) sahnelerinde de durağan hata bütün koşullarda arttı. [Hata bileşenleri](PAIRERROR.md) yeni sahnenin son karesinde geçmiş etkisinin sürekli çıktıda bile tam sıfır olduğunu gösterdi. RGB hatasının kaynağı aynı karedeki iki geçişin görüntüye dönüştürülmesi. Bu tanı [fazı değiştiren yeni girdinin](RETURNLIGHT-SCENE.md) ve [iki açık kaynağın](ORCHARD-RESEARCH.md) incelenmesine yol açtı.

## Renk ve hesap maliyeti

İnce çizgilerin rengi değişirken V3 sabit kaldığı halde Olive ve Cherry 32, Plum ve Quince 42 yeni renk adımı oluşturdu. Çizgi çekilince 16 ve 108 olay kaldı. [Tek kanal hareketinde](ORCHARDJAC.md) ikinci renk ekseni P adımındaki olay sayısını 377’den 5.515’e çıkardı. Ayrı [tamsayı yolu deneyinde](ENDSPAN.md) tüm RGB kutusuna ilişkin alt sınırın yalnız V3’ün sabit olduğu adımlara taşınamadığı gösterildi.

[13 giriş bankası](ORCHARDPARITY.md) ve 53.056.320 kanal. Ham fark sınırı aşılmadı. 81 FP16 farkı ve Quince için bir RGB8 farkı kaydedildi. [Derlenmiş kodda](evidence/cost-orchard.json) 674 görüntü okuma, 131 yazma ve 15 bariyer korundu, matematik komutları %3,23–3,94 arttı. [İkinci derleme denemesi](FASTPAIR.md) Plum’ın ton hesabı tekrarlarını azalttı. Ana sonuçlara bu denemenin komut sayıları aktarılmadı.

## 24. seri için karar

[Üçüncü katkının yönü](ORBITFIT.md) denemesinde doğrudan sınırlanan dönüş hesabı 105 eğitim kontrolünü geçti. [72 yeni koşulda](HELDFIELD.md) ortalama RGB hatası 4,6620’den 4,3814’e indi. 46 koşulda V3’ün üzerinde kaldı. [Q hareketinde](GUARDPROBE.md) V3 renginin sabit kaldığı 2.424 adımdan 1.409’unda ham renk farkı sınırı aştı. [Sonraki deney](ORBITBAND-PLAN.md) bu adımların ham duyarlılığını inceliyor. Bu yöntem henüz yeni bir Vulkan adayı değildir.

Fiziksel RX 9070 XT, gerçek oyunda ortalama ve düşük yüzdelik FPS, kare süresi, mikro takılma, giriş gecikmesi ve uzun süreli kararlılık ölçülmedi. 2,00 ve 1,00 değerlendirmeleri başlamadı. Ürün, ayarlar, ana dal, etiketler ve yayımlanmış sürümler değiştirilmedi.
