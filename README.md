# Lemmylevni

Lemmylevni, AMD ekran kartları için geliştirilmiş Türkçe bir OptiScaler modudur. **Oyunun kendi menüsünde DLSS veya FSR seçeneği olmasa bile** uyumlu oyunlarda görüntüyü yapay zekâyla yeniden işleyebilir ve daha akıcı hareket için ara kareler üretebilir.

**[Lemmylevni-2.1.9-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.9/Lemmylevni-2.1.9-Tam-Kurulum.zip)** · 397 MiB · İki Mochizuki modeli dahil

## Ne işe yarar?

- **Görüntü işleme (NR)** — Mochizuki modeli sahnedeki ışığın, gölgelerin ve yüzey ayrıntılarının görünümünü değiştirir. Etkinin gücünü ayarlayabilir, renk kayması veya gölgelerde ayrıntı kaybı görürseniz ilgili görüntü korumasını açabilirsiniz.
- **Kare üretimi (FG)** — XeFG, oyunun çizdiği iki kare arasına yeni kareler ekler. Örneğin 30 FPS çalışan bir oyunda 2× seçeneğiyle ekranda saniyede 60 kare görebilirsiniz. Oyun motoru saniyede 30 kare üretmeye devam eder.

## Standart OptiScaler’dan farkı ne?

Lemmylevni, OptiScaler’ın çözünürlük yükseltme seçeneklerini, Mochizuki modellerini ve **eski 32 bit oyunlar için bir köprüyü** tek pakette birleştirir. Örneğin *Call of Duty: World at War* gibi bir DirectX 9 oyununda bu köprü, oyunun çizdiği görüntüyü 64 bit bileşenlere aktarır. Böylece oyunun kendi çözünürlüğünde Mochizuki NR ve XeFG’yi birlikte kullanabilirsiniz.

Köprü DirectX 9, 10, 11 ve OpenGL kullanan uyumlu 32 bit oyunları destekler. Modern 64 bit oyunlarda ise oyunun sunduğu DLSS, FSR veya XeSS bağlantısından yararlanabilirsiniz. Kullanılabilen özellikler oyuna ve ekran kartına göre değişir.

## Kurulum

1. Oyunu kapatın. ZIP’in tamamını oyun klasörünün dışında boş bir klasöre çıkarın.
2. **KUR.bat** dosyasını açın ve **1 · Kur / güncelle** seçeneğini kullanın.
3. Oyunun çalıştırılabilir dosyasının bulunduğu klasörü seçin. Onarım ve kaldırma için aynı paketi saklayın.

Oyun içinde **Insert** tuşuyla Türkçe menüyü açın. Görüntü işleme için **NR**, kare üretimi için **FG** sayfasını kullanın.

[Kurulum kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.9/lemmylevni/OKU.md) · [Sürüm notları ve SHA-256](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/latest) · [Kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.1.9)

## Geliştirme

[Geliştirme dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-mochizuki-only) · [Araştırmalar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.1.9/arastirma) · [Testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49569865384) · [Proje geçmişi](DAL-ENVANTERI.md)

OptiScaler tabanı GPL-3.0, Mochizuki NR kodu MIT lisanslıdır. Modeller ve diğer bileşenler kendi lisanslarına tabidir. Çevrim içi veya hile korumalı oyunlarda kullanmayın.
