# Gerçek 2 Geçiş için küçük tahmin modeli

2.1.17 Ekstrapolasyon kaynağından ayrılmış deney. Ürün kodu ve yayınlar değişmez.
Bu ilk kayıtta modeli yalnız eğitim ve doğrulama verisiyle seçtik. Seçilen ağırlıklar ve GLSL sabit.
Bağımsız test ve hareket sonuçları bir sonraki kayda girecek.

Claude karşılaştırması için Witcher 3, World at War, satranç, uzay istasyonu ve karlı dağ
eğitim ve model seçimine kapalı. Test çıktısına göre model seçilmemeli.

`from student import load, predict` ardından `predict(src, p1, load())` çağrısı yeterli.
İki girdi de aynı kareye ait, ağ uzayında 0–1 aralığında H×W×3 float32 RGB dizileridir.
Dönüş aynı biçimde ikinci geçiş tahmini. Model kimliği `fit.json` içindedir.
