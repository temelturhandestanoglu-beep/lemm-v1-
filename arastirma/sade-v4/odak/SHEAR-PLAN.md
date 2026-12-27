# İlk açık ikinci yuvada simetrik yerel eğim

[Bridge](TRANSPORT-PLAN.md) üzerinde üç yöntem karşılaştırılacak. Aynı Plum, Variance ve Bridge zinciri korunacak. Yalnız güç 3,00, gruplu gösterim, boşluk sıfır, g_new pozitif, v4_valid yanlış, yuvanın 1 ve merkez güveninin tam sıfır olduğu noktalar değişebilir. Bridge'in dört bir piksel uzaklıktaki eksen komşusunun X değerini merkezle birebir eşleştirme koşulu aynen kalacak.

Bu hipotezler bilinen düz 30 ve 60 kayıtlarını inceledikten sonra, yeni gölgelendirici ölçümü öncesinde yazıldı. Bu koşullarda ilk yaşta güven sıfırken bile I−X ile O farkının RMS değeri 0,009 koddan küçük çıktı. Yalnız eğrilik terimi eşli güncel katkı hatasını belirgin biçimde azaltmadı. Bu sonuç tüm yüzeylere veya başka stillere genellenemez. [Gözlem kaydı](PHASEOBS.md) ile [yerel modelin sınırları](PHASEIDENT.md) ayrı verilmiştir.

## Sabit denklem

X merkez rengi, I gerçek ağ girişi, n ağın bu girişteki güncel katkısı. Paylaşılan bellekteki konumlarda J = kırp(X + O, 0, 1) girişin yaklaşık değeri. Güvensiz komşu da kullanılacak. N o konumun güncel katkısı. Dört komşu artımı doğrudan merkeze eklenmez. İki eksende simetrik değişimler ölçülür.

```
u = (J_artı − J_eksi)/2
v = (H_artı − H_eksi)/2
c = J_merkez − (J_artı + J_eksi)/2
B(d) = Σ v (u·d) / Σ (u·u + v·v + c·c)
```

Toplam iki eksen üzerinde. Payda sıfırsa B = 0. U ve V sırasıyla u ve v sütunlarını taşıyan 3 × 2 matrisler. ‖V Uᵀ‖₂ ≤ ‖V‖F ‖U‖F olduğundan operatör normu en fazla 1/2. Ortak ölçek değişiminde aynı eğim kalır. Güçlü eğrilik tek bir doğrusal ilişkiye güveni azaltır.

- **Shear** H = N ve D(z) = n + B(z−I).
- **Gain** kanal başına h(z) = z(1−z) + 1/255. Uçlarda sıfıra bölmeyi önlemek için aralığa bir kod eklenir. H = N h(I)/h(J). D(z) = [n + B(z−I)] h(z)/h(I). Eğim sınırı yalnız normalize edilmiş terime uygulanır.
- **Ridge** H = N. İki yönün ilişkisini koruyan B(d) = V (UᵀU + λI₂)⁻¹ Uᵀd, λ = Σ(v·v + c·c). λ = 0 iken V = 0 ve B sıfır alınır. λ > 0 için σ/(σ² + λ) ≤ 1/(2√λ) olduğundan ‖B‖₂ ≤ 1/2. D(z) = n + B(z−I).

Üçünde de D(I) = n. Sırasıyla P = kırp(post(0,X,X+D(X))) ve Q = kırp(post(1,P,P+D(P))) hesaplanacak. Mevcut üçüncü katkı ve saklanan durum korunacak. Yeni görüntü örneklemesi, V3 çağrısı, ağ çağrısı veya geçmiş yazımı eklenmeyecek.

## Denetim

Önce NumPy ile sınırlılık, sabit alanlar, tekil yönler, bağımsız matris çözümü, kanal ve eksen değişimi, aralık uçları ve üretim kaynağı doğrulanacak. Ardından aynı iki ağ ve dört eşli koşulda Plum ve üç yöntem önceki yakalama düzeneğiyle sınanabilir. Bridge ile maskenin dışındaki eşitlik, ilk iki yaş, altı yaş, uzamsal ayrıntı ve zamansal kayıp ayrı incelenmeli. Bu geliştirme tanısı yeni sahneye taşınabilirlik veya ürün kararı sağlamaz.
