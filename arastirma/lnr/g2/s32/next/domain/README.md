# R31 ve R32 • eski tip yüzey renklerine uyarlama

Amaç, özgün doygun ve düşük ışıklı karo yüzeyleri tanıtarak renk ölçerinin film uzmanına geçmesini sınamak. Oyundaki eski açık karelerdeki kapı hatasını gördükten sonra bu varsayım kuruldu. Deney bu nedenle geliştirmedir.

## Eğitim

R31'in ebeveyni R17, R32'ninki R25. İki ağda yalnız mevcut ölçer değişti. Önce ve sonra iki uzmanın parametre özeti aynı. İki eğitimde seçilen kare ve renk indisleri de birebir aynı. Ölçer girdi düzeni korunur. Her yeni sahne, 32×32 ızgarada ufuk eğimi değişen perspektif yer karoları, siyah boşluklar, renkli duvar yüzeyleri ve ızgaralı gökyüzünden oluşur. Işık çarpanı 0,45 ile 1,72 arasında. 391000 ile başlayan 768 deterministik tohum. Doğrusal renkler, sRGB8 gidiş dönüşü ve renk işlemlerinin kod değerinde yapıldığı yaklaşım ayrı örneklendi. Yeni alan yalnız renk dağılımı üretir. Fiziksel ışık referansı kapsamı yoktur. Eğitime oyun malzemesi ve görüntüsü katılmadı.

Eski eğitim örnekleri chroma.fit.gather içinden X ve iki kodlama ile gelir. Çapraz entropi logit ölçeği 0,37. Adam adımı ilk 1900 güncellemede 0,011, son 500 güncellemede 0,00275. Son adım kaydedildi. Rastgelelik tohumu 391. Ağırlıklar ±7,95 ile sınırlı. Örneklem ve kaynak özetleri ile kayıp eğrileri iki result.json dosyasında.

## Bulgular

R31 ve R32'nin kapısı 12 açık karede de tam 0 oldu. Önceki ebeveynlerin tamamında 1 idi. Eski G32 grubunda ve yeni R17 grubunda doğrusal RGB Taa MAE sırasıyla R31 için 0,007315 ve 0,008050, R32 için 0,006884 ve 0,007624. R32 iki grupta da G32'yi geçti. X ile F iki grupta da daha iyi. Oturumlar ve Taa kısıtları routepick belgesindeki gibi.

Doğal geliştirme karelerinde hedef kapıdan ortalama mutlak sapma. İlk değer FP32, ikincisi sRGB8.

| Model | ray2 | Light32 | field |
|---|---:|---:|---:|
| R17 | 0,00064 / 0,00073 | 0,04827 / 0,04791 | 0,01725 / 0,01725 |
| R25 | 0,00344 / 0,00349 | 0,05694 / 0,05690 | 0,00954 / 0,00957 |
| R31 | 0,01677 / 0,01744 | 0,06378 / 0,06354 | 0,00024 / 0,00023 |
| R32 | 0,01053 / 0,01059 | 0,04190 / 0,04181 | 0,00056 / 0,00055 |

Eşparlaklıklı nesne renkleri arasında kararın 0,5 eşiğinin iki tarafına geçtiği ray2 kare oranı R25'te %1,39 iken R32'de %87,5. R31 de %90,28. Bu, normal karelerdeki kapı ortalamasının gizlediği belirgin bir dayanıklılık kaybı. R32'nin oyun tanısı daha güçlü olsa da dayanıklılık varsayımı geçmedi. Ayrıntılar dev.json.gz içinde.

G2 kökünde örnek komutlar

```sh
export PYTHONPATH=s32/next:s32:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m domain.fit .work/lumen/new-domain
python3 -m domain.audit .work/lumen/new-domain .work/lumen/new-domain/dev.json.gz
python3 -m unittest domain.test_domain
```

Tanı için özel açık oyun oturumları gerekir. Eğitim ve birim testleri bu oturumları açmaz.
