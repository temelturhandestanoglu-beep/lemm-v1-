# LNR yerel görüntü inceleme

G2 dizininde proje Python ortamını kullanın. Pencere Tk, Pillow ve yerel bir grafik oturumu gerektirir. İlk komut özel kayıt olmadan da çalışır. İkinci komut pencere açmadan kareleri ve kimlikleri denetler. Örnek yolları kendi Light32 geliştirme klasörünüzle ve aynı model için alınan `toggle` çıktısındaki `proof` yoluyla değiştirin.

```sh
PYTHONPATH=.:s32 python3 s32/viewer32.py --model n32
PYTHONPATH=.:s32 python3 s32/viewer32.py --model n32 --input .work/light/dev --input .work/s32/play-XXXX/proof.json --check
```

İkinci komuttan `--check` kaldırılırsa kayıtlar açılır. Python çağrısı `viewer32.open_view(name, inputs=(), check=False)`. Kaynaklar G2 içindeki özel `.work` ağacında kalır. Araç ağ hizmeti başlatmaz, görüntü kaydetmez. Sembolik bağlantıları ve sınav dizinlerini reddeder.

## Karşılaştırma

A ve B listelerinden iki görünüm seçin. Sol sürüklemeyle ayracı kaydırın. Sağ sürüklemeyle ortak bölgeyi taşıyın. Tekerlek veya artı ve eksi yakınlığı değiştirir. 1× kaynak pikselini tek ekran pikseliyle gösterir. Sığdır, en az 1× tam sayı seçer. Pencereden büyük resimlerde kaydırmak gerekir. İmleç konumu ve iki kaynak pikselinin değerleri aşağıda görünür.

* F3 iki görünüm arasında geçer. X ve Aday seçiliyken etkiyi açıp kapatır. A ve B tek görünüm, W ayraç, D fark haritasıdır.
* Sol ve sağ oklar bir kare ilerletir veya geri alır. Home ve End uçlara gider. Zaman çizgisinden kare seçilebilir. Boşluk oynatır ve durdurur. Hız seçimi 1, 2, 5, 12, 24 veya 30 kare/sn'dir. Sistem yetişemezse kare atlamaz, yavaşlar. Bu hız oyun performansı ölçmez.
* Tel, Ten, Koyu ve Gri aynı nokta etrafında iki görünümü birlikte büyütür. İlk üçü P1'den hareketli ve yön değiştiren sentetik çizgi profilleridir. Gri, keskin basamağı sekizde bir piksellik fazlarla ilerletir. Dört klip toplam 122 karedir.
* Esc pencereyi kapatır.

Kaynak RGB8 kodları ara sıkıştırma veya yumuşatma olmadan gösterilir. Doğrusal kayan noktalı kaynaklar ekrana tek sRGB8 dönüşümüyle gelir. Büyütme en yakın komşudur. Fark her kanalda iki **ekran kodunun** mutlak farkını sekizle çarpar ve 255'te kırpar. Ayraç çizgisi tek ekran pikselidir. Tam karşılaştırma için tek görünüm veya fark moduna geçin.

## Kaynak ve sıralama

* X giriş, S32 özgün model, Aday katalogdan seçilen modeldir. İkisi de aynı X üstünden CPU'da hesaplanır. Ad ve model özetinin ilk 16 hanesi başlıktadır. `--model s32` ile S32 ve Aday aynı olur.
* En iyi, Ortanca ve En kötü, Light32 geliştirme sahnelerinin tüm karelerindeki HUD dışı doğrusal RGB mutlak hatasının ortalamasına göre sıralanır. Ölçülen aday, hedef T ışık'tır. Eşitlikte giriş sırası ve çift sayıda üst ortanca kullanılır. Tüm sahneler açılır listede kalır. Geliştirme sahnesi verilmezse yalnızca dört sentetik kontrol X'i koruma hatasına göre sıralanır. Buradaki hedef T koruma, girişin kendisidir. Başsız özette seçim indisleri sıfırdan başlar.
* Oyundaki Y, HUD Z ve Sunum P ayrı seçeneklerdir. Aday oyun kaydındaki kapalı kareler için de hesaplanır. Gerçek açık veya kapalı durum ve oyun adımı altta yazar. Y açıkken CPU tahminine en fazla bir kod farkla uymalı, kapalıyken X'e eşit olmalıdır. Z ve P aynı olmalıdır. Araç aynı yerel kurulumun makbuzunu, günlüklerini, örnek kare özetlerini ve iz dosyasını denetler. Kurulum kaldırılmışsa kayıt bu yoldan açılmaz. Görüntülenen dizi yalnızca kayıtta bulunan kareleri kapsar.
* İsteğe bağlı `--input .work/yerel-silver` için `docs/silver32.md` biçiminde gerçek, doğrulanabilen geliştirme oturumları gerekir. R ve tekrarı R2 sadece o eşleşmenin X'i ile gösterilir. MAE yalnız geçerli, HUD dışı, kararlı evre piksellerindedir. Oyun ve Silver, Light32 sıralamasına karışmaz. Bu çalışmada gerçek R bulunmadığı için R karşılaştırması **ÖLÇÜLMEDİ**. Oyun ve Silver'da klip başına en fazla 16 milyon kare-piksel yüklenir.
