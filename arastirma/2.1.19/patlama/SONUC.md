# Patlama ve bulanıklık sırasında NR

26 Aralık 2026. Soru: Call of Duty'de patlama ya da yaralanma efektinde NR neden kayboluyor gibi görünüyor? ChatGPT'nin saydığı dört ihtimal: (1) NR çıktı vermiyor, (2) Sade geçmişi reddediyor, (3) ağ bulanık resme zaten az dokunuyor, (4) XeFG ara karede bozuyor.

**Kurulum.** Gerçek standart Silver ağı, 640×384, yazılımsal Vulkan, SDR, derinliksiz (eski oyun yolu). İki resim, her biri 30 kare, aynı kamera ve gren iki kez: efektsiz ve 10-17. karelerde patlama (beyaz parlama, bulanıklık, kırmızı karartma, sarsıntı; 18'de birden biter). 18. kareden sonra iki koşunun girdisi bit bit aynı, yani kalan fark yalnız geçmişten gelir. Oyun, gerçek kart, Mustafa'nın OPTIMIZED ağı ve XeFG **denenmedi**; hareket vektörü kusursuz verildi.

## NR'nin resme müdahalesi (ortalama fark, kod)

| | Efektten önce | Efekt sırasında | Efekt bittiği kare | Bir kare sonrası | Aynı karelerde efektsiz |
|---|---:|---:|---:|---:|---:|
| Koyu sahne, Gerçek 2 | 9,2 | 1,3–5,0 | 8,0 | 8,0 | 9,6 / 9,7 |
| Koyu sahne, Sade 2,00 | 9,3 | 1,2–3,2 | 5,9 | 7,1 | 9,8 / 9,8 |
| Koyu sahne, Sade 3,00 | 11,1 | 1,4–4,1 | 6,3 | 8,0 | 11,6 / 11,6 |
| Aydınlık sahne, Gerçek 2 | 13,6 | 3,3–6,9 | 15,2 | 15,5 | 14,3 / 14,3 |
| Aydınlık sahne, Sade 2,00 | 13,5 | 2,6–6,0 | 10,7 | 14,8 | 14,4 / 14,3 |
| Aydınlık sahne, Sade 3,00 | 15,7 | 3,1–7,1 | 11,1 | 15,8 | 16,7 / 16,7 |

## Efekt bittikten sonra kalan fark (patlamalı − patlamasız, kod; 1., 2. ve 12. kare)

| | Geçmiş sürüyor | Geçmiş tam o karede sıfırlanıyor |
|---|---|---|
| Koyu, Gerçek 2 | 5,4 / 5,2 / 5,1 | 3,9 / 3,8 / 3,7 |
| Koyu, Sade 3,00 | 8,0 / 6,6 / 5,7 | 4,9 / 4,8 / 4,7 |
| Aydınlık, Gerçek 2 | 4,2 / 3,3 / 1,5 | 4,1 / 3,1 / 1,5 |
| Aydınlık, Sade 3,00 | 6,9 / 4,5 / 1,9 | 4,8 / 3,9 / 1,9 |

Fark ince ayrıntıda değil, geniş ton alanlarında.

## Okuma

- **(3) baskın.** Efekt sırasında müdahale yaklaşık yarıdan %87'ye kadar azalıyor, Gerçek 2'de de. Sade'ye özel değil.
- **(1) laboratuvarda yok:** her karede ağ çalıştı.
- **(2) küçük ama gerçek:** Sade efektin bittiği ilk karede zayıf (efektsizin %54-74'ü; Gerçek 2 %83-106). İkinci karede aydınlık sahnede arayı kapatıyor, koyu sahnede %69-72'ye çıkıyor (Gerçek 2 %82).
- Efektten sonra ton birkaç kod başka yere oturuyor ve koyu sahnede 12 karede geri gelmiyor. Gerçek 2'de de aynı: ağın kendi geçmiş döngüsü.
- **Geçmişi korumak çare değil.** Efektin bittiği karede geçmişi sıfırlamak iki resimde de onu sürdürmekten kötü çıkmadı, çoğunda daha iyi. Eski F5 korumasını geri getirmek bu ölçüde kazandırmaz.
- Efekt sırasında eski NR katkısını tutmak, bulanık resme eski keskin ayrıntıyı yapıştırmak olur. Önerilmez.

Sınır: iki resim, tek efekt eğrisi, tek koşu. Betikler `/home/claude/...` yollarına bağlı; resimler depoya konmadı.
