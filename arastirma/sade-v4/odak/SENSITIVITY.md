# Renk duyarlılığı · 14. seri başlangıcı

[13. seride](BANDSTEPS.md) Q sabitken P’deki tek kodluk değişim Sector’da 5.259 yeni renk adımı üretmişti. Bu tanıdan hareketle renk değişimine duyarlı bileşenleri cebirsel olarak ayırdık. Yalnız 96 eğitim bölgesini kullandık. Sonuçlar bu aşamada oyun veya hareket kalitesi için geçiş kararı vermez.

## Matrisler

[Hesap](sensitivity.py) 44 bileşenli Bant tabanını F olarak kullanır. X giriş ve Q ikinci geçiş sabit tutulur. İlk geçiş P’nin tek kanalında ±1 kodluk fark üretilir. Fark matrisi ΔF, renk izdüşümü C(R,G,B) = (R−G, B−G), ortak seviye L(R,G,B) = (R+G+B)/3. L burada algısal parlaklık ölçüsü değildir.

- G, üç kanala göre ortalama FᵀF. Ölçek, çıktıdaki etkinin karesidir.
- H, geçerli değişimler üzerinde (CΔF)ᵀ(CΔF)/2 ortalaması. J, (LΔF)ᵀ(LΔF) ortalaması.
- H u = λ G u ve (H + 0,25 J) u = λ G u problemlerini çözüyoruz. Başlangıç renk duyarlılığı sıfır olan uzay 32, iki ölçüde birden sıfır olan uzay 20 boyutlu. 20 boyutlu uzayda yalnız X ve Q kullanılır. Diğer 12 doğrultu P’ye bağlı ortak kanal katsayılarıdır.

En düşük özdeğerlerden başlayarak iç içe uzaylar seçildi. Sıfır özdeğerli alt uzay parçalanmadı. Her uzayda özgün N1 ≤ 7,46, X ≥ 14,03, Q ≥ 1,94 koşulları altında N3 hatası en aza indirildi. 1/8192 adımlı katsayılara geçince ve son renk sınırlaması uygulanınca kısıtlar yeniden denetlendi. Gerektiğinde yalnız iç pay artırıldı. 13 tarama sonucu sekiz farklı katsayı vektörü verdi. 32 ve üzeri boyutlardaki iki tarama aynı katsayıları verdi. 44 boyutta Sector geri elde edildi. Bu eşitlik yeni model içinde Sector çağrısı gerektirmez.

## Son çıkışta ne kaldı?

[İkinci ölçüm](sensitivity_end.py) 1.119.744 merkezde kanal başına iki yön denedi. 6.614.692 geçerli değişim var. Sabit V3 kontrolü için bir piksellik sınır çıkarılınca 6.372.554 kalıyor. Bunların 4.892.795’inde kontrolün iki renk farkı da sabit. Sütunlarda eğitimdeki son RMS değerleri, tüm geçerli değişimlerdeki renk duyarlılığı ve FP16 ardından RGB8’te sabit kontrol üzerinde bir kodu aşan yeni renk adımları var.

| Boyut | Model | N1 | X | Q | N3 | Önce | Sonra | Yeni |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 20 | Basalt | 7,44785 | 14,03143 | 1,94086 | 3,95571 | 0 | 0 | 0 |
| 24 | Lumen | 7,44702 | 14,03142 | 1,94078 | 3,90670 | 0 | 0,01603 | 0 |
| 28 | Helium | 7,44932 | 14,03150 | 1,94050 | 3,87537 | 0 | 0,03764 | 1 |
| 32 | Horizon | 7,44943 | 14,03299 | 1,94290 | 3,85320 | 0 | 0,05575 | 0 |
| 36 | Tanı | 7,45320 | 14,03679 | 1,94635 | 3,83060 | 0,21088 | 0,21388 | 42.382 |
| 40 | Tanı | 7,45326 | 14,03303 | 1,94220 | 3,81720 | 0,27071 | 0,27100 | 76.724 |
| 42 | Tanı | 7,45160 | 14,03114 | 1,94051 | 3,81653 | 0,28833 | 0,28673 | 79.747 |
| 44 | Sector | 7,45396 | 14,03285 | 1,94156 | 3,79461 | 0,49818 | 0,48990 | 184.048 |

Sıfır görünen ön değerler 10⁻¹² altında. Tek kodluk olay görülmemesi renk hatasının sıfır olduğu anlamına gelmez. Sınırlamada kanallar farklı miktarda kesilirse ortak seviye değişimi renge dönüşebilir. Bu deneyde Q, geçmiş ve giriş rengi sabit. Hareketli dizide Q da değişebilir. Ek geçmiş düzeltmesi ve ışık reddi etkin olabilir. V3 yalnız ayrı ölçümde kullanıldı. [Katsayılar](evidence/sensitivity.json) ve [son çıkış denetimi](evidence/sensitivity_end.json) saklandı.

## Tekrar ve ilerleme

Sabit görüntü dosyalarının yolu DATA ile, derleme ortamı [Bant tekrarında](BAND-REPLAY.md) belirtildiği gibi tanımlanır. Kodların ve kayıtların geri okunması için ilk iki betik yol argümanı olmadan da çalışır.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B sensitivity.py "$DATA"
  python3 -B sensitivity_end.py "$DATA"
  python3 -B -m unittest test_null
)
python3 -B "$d/cost.py" nullspace
python3 -B "$d/nullparity.py"
~~~

[Boyut seçimi](nullplan.py) 20, 24, 28, 32. Aynı hareket düzeltmesiyle dört bağımsız program. Sonraki ölçümler için 288 bölge ve bilinen diziler yeni veri sayılmaz. Hareket halinde Q değişimine ve duruşa odaklanan ayrı bir sınav gerekiyor. Özellikle aynı ara değerlerden gelen renk farkı ile ikinci ve üçüncü karede değişen geçmiş katkısının etkisini ayır.
