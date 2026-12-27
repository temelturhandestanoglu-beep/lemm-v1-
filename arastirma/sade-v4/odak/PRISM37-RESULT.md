# PRISM37 · İlk bağımsız ince çizgi sınavı

**Spar, V3’e göre 32 koşulun tümünde iz ve karşıt renk hatasını düşürdü. Altı koşulda zamansal dalgalanma arttı.** Bu altısında da ikinci vekil ağ ve doğru hareket kılavuzu kullanıldı. Spar’ın Mast’a göre sağladığı ek fark çok küçük. Yeni renk adımları, taşma ve yerel kayıplar sürüyor. V3 kullanımda kalıyor.

[Ön kayıt](PRISM37-PLAN.md) · [Seçim](evidence/selection37.json) · [Çekim](evidence/prism37_record.json) · [Puan](evidence/prism37_score.json) · [C++ denetimi](evidence/prism37_check.json) · [Sonuçlar](evidence/prism37_review.json)

## Gözlem kapsamı

Güç 3,00. Tek aday Spar, daha önce açılmış 52 geliştirme koşulu ve 12 Drift tekrarından seçildi. Yard ve Jib aynı sıralama değerini aldı. Önceden belirlenen sıra Spar’a öncelik verdi. Mast ve V3 sabit karşılaştırmalardı. Bu ilk açılış sonrası aynı görüntülerle yapılacak ayarlar geliştirme sayılır.

Tek sentetik sahne ailesinde iki paralaks katmanı renkli saç ve bitki çizgilerini örtüp açıyor. İki yazılımsal Vulkan vekil ağı (`base`, `alt`), 30 ve 60 kare/sn örnekleme, iki yön, RGB ve BGR, doğru ve kenara taşmış hareket vektörleri 32 koşul oluşturuyor. Bu koşullar aynı sahnenin eşli dönüşümleridir. Gerçek oyun ağı, fiziksel ekran kartı veya donanım hızı ölçülmedi.

368 × 208 çözünürlükte toplam 3.648 kare ve 3.840 çağrı. Her yöntem için 842.624 merkez gözlemi, her merkezde altı açık yaş ve beş geçiş var. Örtücülü çıktıdan yöntemin kendi temiz eşi çıkarılıyor. İz MAE, dalga RGB geçiş RMS, renk R−G ve B−G artıklarının RMS değeri. Önce tamsayı toplamları birleştirildi, sonra ilgili paydalara bölündü. Düşük hata daha iyi.

| Yöntem | İz | Dalga | Renk | V3’e göre kayıp koşul | Yeni renk adımı | Yeni taşma |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 1,049747 | 2,197123 | 1,947814 | — | — | — |
| Mast | 0,523482 | 1,903145 | 1,326913 | 6 | 33.636 | 27.878 |
| Spar | 0,523482 | 1,903147 | 1,326907 | 6 | 33.636 | 27.878 |

Spar’da toplam hata azalması sırasıyla %50,13, %13,38 ve %31,88. Kayıp koşulda üç ortalamadan en az biri V3’ü aşıyor. Renk sayımının paydası V3’te iki karşıt bileşenin de sabit kaldığı 1.695.211 olay geçişi. En az biri bir kodu aşınca tek adım sayılıyor. Taşma için V3’te taşmayan 3.482.005 merkez-yaşta 3×3 temiz çevrenin parlaklık aralığından bir kodu aşan yeni çıkışlar sayıldı.

**Mast ile Spar’ın hizalanmış olay ve temiz RGB8 dilimleri 28 koşulda aynı.** Dört farklı dilim `alt`, 30 kare/sn ve RGB birleşiminde. Spar bu dördünde iz ve renk hatasını azalttı. Dalga iki taşmış kılavuzda azaldı, iki doğru kılavuzda arttı. Mast’a göre toplam mutlak iz farkı −10 kod, hareket farkı +94 kod², karşıt renk farkı −176 kod². Spar’ın genel kazanımının tamamını kendi ek kuralına bağlayamayız.

## Kaybın yeri

| İkinci vekil, doğru kılavuz | Yön | Kanal | V3 dalga | Spar dalga |
|---|---|---|---:|---:|
| 30 kare/sn | Normal | RGB | 2,4223 | 2,6629 |
| 30 kare/sn | Normal | BGR | 2,3973 | 2,6275 |
| 30 kare/sn | Ayna | RGB | 2,3213 | 2,4186 |
| 30 kare/sn | Ayna | BGR | 2,2875 | 2,4808 |
| 60 kare/sn | Ayna | RGB | 2,3745 | 2,4691 |
| 60 kare/sn | Ayna | BGR | 2,3338 | 2,4368 |

Her iki yön ve kanal sıralamasında da iz kazancı görüldü. Yeni renk adımları RGB’de 14.751, BGR’de 18.885. Saç çizgilerindeki 133.216 merkezde üç ölçüden kaybeden alt koşul yok. Bitki çizgilerindeki 91.808 merkezde altı alt koşul kaybediyor. Aynı koşul farklı alt kümelerde yer alabilir.

En büyük yerel hareket kayıpları aşağıda aynı konumdaki V3 ile karşılaştırıldı. Birim kod². Kare sıfırdan, açık yaş birden başlıyor.

- **Tek piksel** ikinci ağ, 60 kare/sn, ayna, RGB, taşmış kılavuz, dünya (208,75), kare 14, yaş 2. V3 53, Spar 2.366. Aynı merkezde bir önceki karede renk enerjisi 128’den 7.696’ya çıkıyor.
- **5×5 yama** ikinci ağ, 30 kare/sn, normal, RGB, doğru kılavuz, dünya merkezi (125,76), kare 6, yaş 2. Toplam 179’dan 9.098’e çıktı.
- **Kare ortalaması** ikinci ağ, 30 kare/sn, ayna, RGB, doğru kılavuz, kare 8. 19.672 merkezde toplam fark +374.995, merkez başına +19,0624.

## Temiz çizgi ve fiziksel zaman

Aynı yaşta açılan çizgi ile zemin komşularında temiz çıktının karşıt renk vektörü, temiz oyun girdisiyle karşılaştırıldı. Aşağıdaki yön dönüşü negatif iç çarpım, silinme ise girişte sıfır olmayan vektörün sıfırlanmasıdır. Mast ile Spar’ın bu toplamları aynı.

| Komşuluk | Yöntem | Çift × yaş | Kontrast hatası RMS | Genliği azalan | Yönü dönen | Silinen |
|---|---|---:|---:|---:|---:|---:|
| Yatay | V3 | 944.064 | 24,9572 | 280.466 | 96.880 | 1.236 |
| Yatay | Spar | 944.064 | 25,9961 | 233.536 | 102.022 | 818 |
| Düşey | V3 | 566.592 | 21,1180 | 122.368 | 88.376 | 1.132 |
| Düşey | Spar | 566.592 | 21,4238 | 104.930 | 92.186 | 1.806 |

Spar’da genlik daha az sıklıkla düşüyor. İki eksende de yön dönüşü ve temiz kontrast hatası artıyor. Düşeyde daha çok çizgi siliniyor. İz azalması tek başına çizgi sadakati göstermiyor.

İki hızda 1.168.896 ortak dünya ve zaman örneği, 779.264 ortak 2/60 saniyelik geçiş var. Bu alt kümede V3 ve Spar dalgası 30 kare/sn’de 3,0263 ve 2,6802, 60 kare/sn’de 2,7136 ve 2,2049. Taşmış kılavuz eksi doğru kılavuz artık farkının dalgası duruşa girerken her iki hızda da Spar’da daha yüksek. 30 kare/sn’de 1,8778’den 2,4993’e, 60 kare/sn’de 1,4915’ten 2,0622’ye çıktı. Duruştan sonra aynı değerler 1,6494’ten 0,3905’e ve 1,1834’ten 0,3338’e indi.

## Doğrulama sınırı

[Okuyucudaki](PRISMREAD38.md) seçim, kilit, hazırlık, çekim, puan ve C++ kaydı özetleri saklanan dosyalarla eşleşti. C++ ile 96 yöntem-koşul satırının tamsayıları eşleşti, en yüksek ortalama farkı 2,22 × 10⁻¹⁶. C++ ekran izdüşümünü ve temel sayaçları ayrı hesaplıyor. Dünya merkezleri aynı üreticiden, yama ve temiz çizgi ayrıntıları Python puanından geliyor. Bu kontrol fiziksel GPU testi veya ürün onayı sağlamaz.
