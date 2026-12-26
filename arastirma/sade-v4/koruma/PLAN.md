# Sade V4 · Dört komşu, üçüncü tur

Yerel temel 9d3286b. Vulkan deneyi için GitHub'daki 87afe19e ağacı yereldeki edf31ad ile birebir aynı. Dosyalar yalnız V4 araştırma dalında. V3, ağ, zamanlama, varsayılan ayarlar ve kurulum dosyaları korunur. [Önceki kabul kuralları](../ON-KAYIT.md) geçerlidir.

## Hedef ve sınırlar

- 1,00 ve 2,00'da V3 ile aynı görüntü ve ağ girdisi. Ek ağ, doku, geçiş, bariyer veya bekleme olmamalı. Statik komut sayımı performans kanıtı sayılmaz.
- Yerleşmiş düz bir karede önceki dört komşu katkısının tamamını koru. Açılan yüzey ve işaretlenmiş eski katkıda V3'e dön. V3 zaten temiz değilse bunu sıfır iz başarısı sayma.
- İlk üç açık karenin iz şiddeti, iki kod üstündeki alan, hiç kapanmamış kontrol, zamansal değişim, dur-kalk, aydınlatma, en kötü durum, A/B sırası, renk ve kenar ayrı değerlendirilecek. V3'ten kötüleşen koşula onay verilmeyecek. Eski katkı kusursuzca güvenilir görünürken ve yaşı sıfırken de sınanacak. Modelin bulamadığı bozulma saklanmayacak.
- Aynı sabit NVIDIA kayıtları üzerinde eski dört komşunun N3 sonucuna eşitlik aranacak. N1 ve N3 farklı hedeflerdir. Görülmüş tek sahne bağımsız kabul kanıtı değildir.

## Önceden belirlenen kollar

1. V3, ek müdahale yok. raw, önceki dört komşu.
2. risk, merkez ile dört komşunun en zayıf güveni ve en yeni yaşı. Her iki sırada aynı kural.
3. calm, o anda ölçülen geçiş ile aynı geçişin taşınmış son değerinin farkı ve hareket hızı. Slot 0'da B'yi saklanan diğer katkıdan, slot 1'de yeni B'den al. Katkıyı slot numarasıyla açıp kapatma.
4. both, iki korumanın birlikte çalışması. Birleşik aday birincil, diğerleri etkinin kaynağını anlamaya yarar.

Hareketli bileşenleri sınayan CPU deneyi, mevcut A ve B katkılarının ekran formülünü inceler. Gerçek güven, görünürlük ve yeniden doldurma V3 Vulkan yolunda ayrıca denenecek. Gerçek kart ve oyun ölçümü olmadan V3 değiştirilmeyecek.
