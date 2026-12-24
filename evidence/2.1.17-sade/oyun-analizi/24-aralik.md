# Sade V3 (test) · 24 Aralık akşamı, iki oyun

**Radeon RX 9070 XT · 26.12.1 · 2560×1440 · paket ve DLL [5dba0cd5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5dba0cd57ce243dc2ac42d4a2297559881c7886e)**

[Sade durumu](../README.md) · [Bir önceki akşam, V1](23-aralik.md) · [İlk paket](README.md) · [Oyun arşivi](../../README.md)

**World at War’da kaybolan FPS geri geldi.** Depo sahibinin sözü: “Genel olarak çok memnunum”. Güç 3,00, **Parlak kenar halelerini azalt** açık. İki oyunun günlüğünde çökme, NR veya XeFG hatası yok.

## Süre ve FPS

Gerçek kare, kare üretimi öncesi. Menünün kapalı, tek yöntemin açık olduğu pencereler. Sahneler aynı değil.

| Oyun, NR boyutu | İlk Sade, 22 Aralık | V1, 23 Aralık | V3, 24 Aralık |
|---|---:|---:|---:|
| World at War, 2560×1440 | 12,9 ms · 62 FPS | 16,0 ms · 51 FPS | **13,2 ms · 60–62 FPS** |
| Cronos, 1708×960 | 5,1 ms | 6,4 ms | **5,5 ms** |

- **World at War:** 19:50:43–19:54:20 arası 60 FPS, 19:57:56–20:00:11 arası 62 FPS. XeFG 3×. Ekran kartı süresi yalnız ikinci oturumda kayıtlı, 15 saniyelik pencerelerde 12,99–13,50 ms. İki oturumda köprüden geçen 34.200 karede düşen yok. İkinci oturumda açılıştan sonra 50 ms’yi geçen aralık yok.
- **V1 ve V2** aynı akşam yalnız 3–5 saniye açıldı, ayrı FPS’leri yok.
- **Cronos:** kare üretimi kapalıyken 51 FPS. V2 5,4–5,8 ms, V3 5,4–5,5 ms; V2 penceresinin bir bölümünde OpenFG açıktı.
- **Oyun içinde yöntem değiştirme sorunsuz.** World at War’da üç Sade, Ortak Hızlı ve Ekstrapolasyon; Cronos’ta V2 ve V3.

## OpenFG ve OpenSR, oyunda ilk kez

Cronos, DX12. Paketteki OpenFG 0.1.3 ve OpenSR 0.1.4, oyuncunun kendi NVIDIA dosyalarıyla.

| | Sonuç |
|---|---|
| OpenFG 3×, 20:03–20:06 ve 20:08 | Hatasız çalıştı. Gerçek kare 37–39, kapalıyken 51. Dün XeFG 3× ile 39–42 |
| OpenSR, K ön ayarı | 1,45 ms. İlk seçimde oyun 3,9 saniye dondu, ikinci seçimde donmadı (0,04 s) |
| OpenSR, L ön ayarı | 2,7–3,1 ms. İlk seçimde 3,5 saniye, ikincide 1,2 saniye dondu |

Donmanın nedeni günlükte: programlar o anda derleniyor (K’de 25, L’de 30 program). Oyuncu FSR’a döndü.

## Video

Cronos, 17 saniye, V3 3,00, kare üretimi kapalı. Hızlı dönüşte kaskın arkasında eski kenar çizgisi görülmedi, sınırda beyaz çizgi de görülmedi. Saniyede bir kareye, iki hızlı dönüşte yirmiye yakın kareye bakıldı. Telefon çekiminde birkaç oyun karesi üst üste biniyor, ince kusurlar ayırt edilemez.

## Denenmeyenler

Aynı yerde V1, V2, V3 ve Ekstrapolasyon. Parlak kenar koruması açık ve kapalı, aynı köşede. Ton ve renk eşleme (World at War’da kapalıydı). Kenar onarımının ayrı etkisi (World at War’da açıktı). Call of Duty 2.

Ham günlükler ve video eklenmedi. Kişisel dosya yolları ve oyun görüntüsü içeriyorlar.
