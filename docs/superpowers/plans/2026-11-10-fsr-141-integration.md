# 1.4.1 FSR birleşimi — uygulama kaydı

Hedef: Kullanıcının Notion'da kayıtlı FSR yükseltme çalışmasını doğrulanmış
08f5abb 1.4.1 tabanına taşımak. Yeni FSR FG ertelidir.

Tasarım kaynağı: FSR geliştirme kaydı 01 ve Notion 414ce7dda3a88115aeccf7e68ad0d67c.
Doğrulanan durum: mevcut Present yolu son görüntü ve isteğe bağlı depth taşır;
oyunun gerçek render boyutu, sahne jitter, tam nesne MV, HUD/projection sözleşmesi yok.
Bu veriler türetilmiş akıştan veya sunum boyutundan uydurulmayacak.

- [x] Taban ZIP SHA/CRC ve 7771 dosya manifesti doğrulama.
- [x] Önceki FSR çekirdeğinin 84 CPU testini mevcut ortamda çalıştırma.
- [ ] Çekirdeği 1.4.1 build listesine katma; başlık include'larını yeni konuma uyarlama.
- [ ] Present kaynak kimliğinden eksik bilgileri koruyan Snapshot adaptörü.
      Render boyutunu display boyutundan türetme, x64 host adından DX9 çıkarma.
      Native/Unknown'da preserve; geçerli depth olmaması engine-depth sayılmaz;
      tahmini motion engine motion sayılmaz. Salt gözlem hiçbir GPU işi göndermez.
- [ ] Testler: gerçek SourceStamp tipleri, transport eşlemesi, bilinmeyen render,
      source generation, real/estimated depth ve flow, native bypass, güvenli
      negatif sonuç. Önce test, sonra implementasyon.
- [ ] Gerçek Present kodunda ölçülü tanılama çağrısı ve Windows hedef derlemesi.
- [ ] Bağımsız inceleme, ilgili CPU regresyonları ve kaynak patch/kanıt teslimi.

Açık uygulama engeli: Genel final-image hook'unda gerçek scene render kontrolü
bulunmuyor. Jitter/projection/nesne MV/HUD sağlayan renderer adaptörü olmadan
FSR dispatch veya çalışır kurulum paketi sunulmaz. Bu kayıt bu engeli kapatmış
sayılmaz. FSR çalışma yetkisi mevcut; rutin seçim için yeniden onay istenmez.

Karar: Bu birleşim ilk kaynak entegrasyonu ve eksik girdilerin gerçek yolda
saptanmasıdır. Kullanıcıya kurulabilir FSR veya FPS artışı olarak sunulmayacak.
