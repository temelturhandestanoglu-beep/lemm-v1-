# Üçüncü tur • Uzamsal türev ve değişmeyen merkez

İkinci turda Ratio için N3 hatası 3,2566'ya düştü. Buna karşılık yatay ayrıntının hatası 2,6215 oldu. V3’te bu değer 2,4991. Çizgi deneyinde Ratio 52 yeni renk adımı üretti.

Yeni soru, üçüncü RGB artışını öğrenirken komşu renklerine çalışma anında ihtiyaç duymadan, eğitime uzamsal farkların hatasını ve sabit bir merkezin geçici değişimlerini de eklemenin sonucu iyileştirip iyileştirmeyeceği.

- Modelin girişleri önceki iki artış, giriş parlaklığı ve iki artışın göreli uyuşmazlığı. Ölçülen görüntünün rengini veya doygunluğunu sabit bir çarpanla bastırma. V3 ve Shield sadece değerlendirmede.
- Sabit eğitim alanı 0. grup, 96 bölge. Yatay ve düşey çiftlerin ikisi de karanlık olduğunda RGB farkı hedefi yine NVIDIA N3. İki komşu farklı bölgelere aitse bu çift kullanılmaz.
- Zamansal eğitim için iki vekilde dikey ve yatay çizgi akışları kullanılacak. Giriş merkezleri sabit olduğu için zaman türevinin hedefi sıfır. Çapraz çizgiler bu hesapta yer almaz. Eksen sınavları geliştirme verisi oldu. Yeni çapraz hareketli 48 koşul model seçimine girmeyecek.
- Dört seçenek. Birincisi yalnız yatay ve düşey hata terimini ekler. Diğer üçü uzamsal ve zamansal terimleri farklı ağırlıklarla toplar. Katsayılar 1/128 katlarıdır. Kabul koşulları değişmez. Tek bir gerileme veya eksik kanıtla geçiş yapılamaz.
