# 1,00 · Tek Akış

[Gerçek tek geçiş ölçümü](../one/control/README.md) ile karşılaştırılan ayrı bir sabit güç deneyidir. Önceki açık mod seçimi güç değiştirilince gereksiz sıfırlamalar ve ağ çağrıları üretiyordu. Chime ise ikinci girdideki artımı yanıtın sonunda çıkarıyordu. Bu işlem doğrusal olmayan ağın gördüğü girdiyi geri alamaz.

## Deney kuralı

Sill V4'ün yalnız özel kopyasından üretilir. İki yuva aynı ağda sırayla çalışır. İkinci yuvaya da güncel işlenmemiş renk gider. Adım 0 ve gerektiğinde bu görüntüyü yeniden yazan adım 4 aynı kuralı uygular. Önceki karede ölçülen artım, o karenin tabanına eklenir. Böylece iki kare önce aynı yuvanın katkısını aramak yerine son fiziksel karedeki güncel yanıtı yeniden oluşturmaya çalışır. Çıktıda yalnız o anki ağ yanıtına birinci geçişin stil işlemi uygulanır. İkinci bir ekran katkısı veya gizli V3 yolu yoktur.

Bu kestirim doğrudan ağın gerçek dahili geçmişiyle aynı olmak zorunda değildir. FP16 saklama, sınırlama ve ağ sonrası işlemler fark yaratabilir. Sıfırlama karesinde mevcut iki çağrı hâlâ yapılır. Sonraki yedi karede birer çağrı zorunludur. İlk karedeki gereksiz işi azaltma, ara güçler, dinamik değişim ve hız henüz doğrulanmadı. Yalnız 1,00 için bağlanabilen araştırma çiftidir.

## Denetim

İlk derleme, gösterim bölümünün koşullu derleme kapanışı çıkarıldığı için reddedildi. Bu kaynak kimliği `fb37aefbdf4e6cda311c7fcd6370f67d7e4b37e16f073279817522f4f64efe52`. İkili oluşmadı. Düzeltilmiş kaynak ve iki SPIR-V kimliği [derleme kaydında](build.json). [Üretici](build_stream.py) yalnız yeni ve özel çıktı dizininde çalışır. [Çalıştırıcı](run.py) ayrı süreçlerde P, H ve N düzlemlerini kaydeder. Kaynağın RGB8 değerine geri dönmeyen giriş sayısı, ilk karede iki çağrının yanıt farkı ve H'nin bir önceki yanıtla farkı ayrı raporlanır. Bu koşulda tanı amaçlı yerel müdahale yapılmaz. [Kıyaslama](evaluate.py) hem doğrudan ağ kaydını hem aynı güçteki V3 ve şeritsiz ikizini doğrular. Gözlem kopyaları ürün maliyetine katılamaz.

```bash
for model in small silver; do
  python3 -B stream42/run.py "$model" a --execute
  python3 -B stream42/run.py "$model" b --execute
  python3 -B stream42/run.py "$model" verify
  python3 -B stream42/evaluate.py "$model"
done
```
