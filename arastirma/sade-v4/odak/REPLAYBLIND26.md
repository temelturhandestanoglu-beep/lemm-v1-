# Çift saçak sınavını çevrimdışı doğrulama

Echo, V3'e göre 16 koşulun tümünde ortalama izi azalttı. Dalgalanma yalnız 4 koşulda azaldı, 12 koşulda arttı. Karşıt renk hatası 9 koşulda düştü. V3'te iki renk farkı da sabitken Echo'da bir kodu aşan 2.315 renk adımı görüldü. En büyük yerel kayıp ikinci ağda, yakında sıcak renk ve ötelenmiş doğru hareketle oluştu. İlk açık yaşta (260, 88) merkezli 5×5 pencerenin renk hata kareleri toplamı 783'ten 70.962 kod² değerine çıktı.

## Kullanım

`Sade-V4-Sacak-26.zip` dosyasını çıkarıp içindeki dizinde Python 3.10+ ve NumPy ile çalıştırın. Ağ bağlantısı ve Vulkan gerekmez. HTML dosyası sonuçları gösterir. Tam doğrulamayı Python betiği yapar.

```bash
python3 -B -m unittest -v test_replayblind26
python3 -B replayblind26.py > tekrar.csv
```

İlk komut arşivdeki SHA-256 listesini denetler, 112 satırı yeniden üretir ve `metrics.csv` ile bayt bayt karşılaştırır. İkinci komut aynı hesabı CSV olarak verir. Kaynak ağacından çalıştırırken betiğe `base.bin`, `alt.bin`, `base.txt`, `alt.txt` dosyalarını içeren dizini tek argüman olarak verin. Ham kayıtsız bir kaynak ağacında arşiv testi atlanır.

## Kapsam

Güç 3,00. İki yazılımsal Vulkan ağı, iki yakın renk sırası, iki vektör durumu ve iki konum 16 koşul verir. Her biri aynı sentetik sahnenin 8.486 merkezini kullanır. Her yöntem ve ağ için sekiz kez 12 olay karesi ve 12 örtücüsüz eş vardır. Toplam 2.688 kareden seçilen RGB8 örnekleri altı açık yaş boyunca izlenir. Altı sabit kontrol ve tek yeni yöntem Echo'nun sırası [yöntem kaydında](evidence/blind26_method.json) bulunur.

İz, yöntemin olay çıktısı ile kendi örtücüsüz eşi arasındaki ortalama mutlak RGB farkıdır. Dalgalanma bu işaretli farkın art arda yaşlardaki değişiminin RMS değeridir. Renk, aynı farkın R−G ve B−G bileşenlerinde RMS hatasıdır. Yeni adımlar doğrudan olay görüntüsünden sayılır. V3 aynı ölçüde sabit kalırken oluşan tüm değişimler ile bir kodu aşanlar ayrı sütunlardadır.

Betik önce [puan](evidence/scoreblind26.json), [yakalama](evidence/blind26_capture.json), sahne ve yöntem kayıtlarının SHA-256 değerlerini doğrular. Her koşulun bütün alanlarını özgün `phaseveilscore.analyse` ile denetler. Küçük adımları ve tek değişkeni farklı ikizlerin olay, örtücüsüz eş ve işaretli kalıntı farklarını ayrıca NumPy ile hesaplar. İki ağdaki 24 ikiz çifti ve tüm yöntemler kayıtla eşleşmelidir.

Kırpılmış izlerden tam kare fark sayıları ve sessiz şeridin tepesi türetilemez. Bu alanlar sabit günlüklerden okunur ve sınırları denetlenir. Arşiv yeniden görüntü üretmez. Sonuçlar tek sahne ailesiyle sınırlıdır. Fiziksel ekran kartı, oyun kalitesi ve süre ölçümü yapılmadı. V3 yerinde kalır.
