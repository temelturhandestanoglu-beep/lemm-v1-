# Birleşik filtre deneyi

`tests/lab222/ghost_replay.py` geçici bir dizinde `d0cff78`, aday ve birleşik C++ yollarını hazırlar. Eski commit sığ kopyalarda ayrıca getirilir. Kaynak HLSL ve gömülü DXBC ile aynı WARP deneyi iki kez çalışır. Aday bağımsız programlar ürünün `LemmyGuardDxbc.h` dosyasından alınır. Eski ve birleşik programlar yalnızca geçici başlığa yazılır. MSVC geliştirici komut isteminde, D3D12 Agility SDK test klasörünü ve ürün başlığını hazırladıktan sonra şu komutu kullanın.

```bat
python -X utf8 -I -B tests\lab222\ghost_replay.py "%RUNNER_TEMP%\guard214" "%RUNNER_TEMP%\boil222"
```

A–D için 25’er kare, deney kurulumu hatası ve filtre geçişleri için 12’şer kare karşılaştırılır. İlk kare, yakın/eşit/ters derinlik, hareket ölçeği, 4 ve 16 piksel hız, kesme, ani ışık değişimi, ince tel, koyu zemin, geçersiz derinlik ve hareket, farklı etkin ve tahsisli boyutlar, eksik kılavuzlar ve geçmişin tekrar başlaması kapsanır. Girdi sentetiktir. Model, oyun ve FG çalıştırılmaz.

Her karede çıktı, alfa, etkin alan dışı, düzenleme ve giriş geçmişi, değişim dokusu ve yaşları içeren #503 kılavuzu bayt düzeyinde denetlenir. Bir baytlık bilinçli bozulmanın yakalanması zorunludur. Bağımsız yolda fark, çalışmayan geri dönüş, beklenmeyen dispatch sayısı veya D3D12 doğrulama hatası testi durdurur. Birleşik yolun ilk farkı ayrıca yazılır ve deney elenir. Shell komutunun başarıyla bitmesi birleşimin kabul edildiğini göstermez.

Yalnız D koşulunda birleşik aday kendi descriptor tablosuyla `Prepare` ve genişletilmiş `Filter` kaydeder. Beklenti 3 → 2 dispatch. Boiling düzenlemesi özgün haliyle önceki geçmişe aktarılır. #503 rengi ara FP16 dönüşümü sonrası hesaplanır. Ayrı çalışmaya dönebilmek için önceki iki tahsis de korunur. Teorik 1440p’de 28,13 MiB, 4K’da 63,28 MiB bu deneyde serbest bırakılmaz. Gerçek bellek tasarrufu yoktur.

İlk kurulum CPU süresi ve sıcak komut kaydı ayrıdır. Aynı test kuyruğunda zaman damgaları desteklenirse sonuçlar mevcut doğrulama fence’i geçtikten sonra okunur. DXBC geçici yazmaç sayısı ve komut sayısı derleyici verisidir. WARP süreleri ve küçük sentetik doku, RX 9070 XT’de yazmaç kullanımı, bant genişliği, FPS veya takılma hakkında karar vermeye yetmez. Üç HLSL kaynağı Linux’ta Slang ile SPIR-V üretmiştir. Fiziksel kartta eşdeğerlik ve gürültü üzeri fayda kanıtı eksik olduğundan birleşim ürüne alınmadı.
