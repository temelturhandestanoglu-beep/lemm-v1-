# 21. seri öncesi · Renk yönüne iki koşul

**Altı yeni eğitim denemesinin hiçbirinde RGB8 kaydından sonra X için 14,03 kod alt sınırı sağlanmadı.** İki yön kısıtı ve yeni kutu, yuvarlama öncesinde renk normu azalmalarını sıfıra indirdi. FP16 ve RGB8 dönüşümlerinde azalmalar geri geldi. X’e yaklaşarak etki gücünü düşüren bir sonuç geçiş sayılmadı.

[Yalnız eğitim verisi](evidence/wedgefit.json) kullanıldı. Üç stilin her birinde `(2i+j) mod 4 = 0` olan 32 bölge, toplam 96 × 108 × 108 = 1.119.744 piksel. X başlangıç, P ve Q ilk iki geçiş. N1 ve N3 yalnız eğitim hedefi. Bu deneyde yeni aday, ayrılmış bölge, hareket veya Vulkan ölçümü yok.

## Geometri

C bir RGB vektöründen kanal ortalamasını çıkarır. O(z) = (R−G, B−G). Başlangıç yönü u = C(Q−X), renk düzlemindeki karşılıklar v = O(u) ve t = O(Q). İstenen yön w için

```text
O(w)·t ≥ 0       O(w)·v ≥ 0       ort(w) = 0
```

İlk koşul, herhangi bir ortak gri kayma ve negatif olmayan a için renk normunun karesindeki değişimin `2a O(w)·t + a² ‖O(w)‖² ≥ 0` olmasını sağlar. İkinci koşul, katkının X’ten Q’ya renk değişimine ters düşmesini engeller. Her ikisi de sıfır yönüne izin verir. Bu koşullar N3 ile uyumu garanti etmez.

* **Opp** renk düzleminde v’ye en yakın uygun noktayı alır. `d=t·v≥0` ise w=u. Aksi halde `z=v−(d/‖t‖²)t`. Böylece `z·v=‖z‖²≥0` ve `z·t=0`. RGB’ye dönüş `w=C((z₁,0,z₂))`. t sıfırken bölme yapılmaz.
* **RGB** aynı iki koşulla `‖w−u‖` RGB uzaklığını küçültür. d negatifse ilk yarı düzlemin normali `h=(t₁,−t₁−t₂,t₂)` ile `w=u−(d/‖h‖²)h` hesaplanır. İkinci koşul bozulursa w sıfır alınır. Çünkü u ikinci yarı düzlemdedir. Uygun kümedeki en yakın nokta ilk sınır üzerinde olmak zorundadır. Merkezlenmiş RGB düzleminde bu sınır bir doğrudur. İkinci koşulun seçtiği yarı doğruya izdüşüm karşı tarafa düşerse en yakın nokta köşedir.

## Renk doğrultusunu bozmayan kutu

[20. serinin](CROWN-PLAN.md) Peak eğrisinin 3, 9, 24 ve 56 kod kırılmaları korundu. Eski `255 max|Q−X|` girdisi, beş negatif olmayan eğim ve aynı 16 parlaklık terimiyle ortak eğitim yapıldı. Ham düzeltme `g·1 + H`, renk katkısı H = a w. [RGB sınırları](rgbprojection.py) L ve U değişmedi. Önce renk adımının mümkün olan en büyük oranı λ, sonra g’ye en yakın mümkün ortak kayma m seçildi.

```text
λ = min({1} ∪ {(Uⱼ−Lᵢ)/(Hⱼ−Hᵢ)  |  Hⱼ>Hᵢ})
m = clip(g, maxᵢ(Lᵢ−λHᵢ), minⱼ(Uⱼ−λHⱼ))
Y = Q + m·1 + λH
```

Her alt sınır, bütün üst sınırlardan küçük veya onlara eşit olmalı. Kutuda sıfır bulunduğu için yalnız pozitif paydalı çiftler λ’yı sınırlar. λ=0 gereken piksellerde yalnız ortak kayma kalır. [Betik](wedgefit.py) sonlu hassasiyetten kalan kanal taşmasının 10⁻¹⁴’ten küçük olmasını denetler.

**Joint**, ilk iki çalışmanın X alt sınırının altında kalmasından sonra eklenen üçüncü tanıdır. RGB yönünü kullanır. Aynı kutuda bu kez `3(m−g)²+‖H‖²(1−λ)²` küçültülür. Verilen λ için en yakın m yine aynı aralığa kırpılır. 0 ve en büyük λ değeri, alt veya üst sınır doğrularının kendi aralarındaki kesişimleri ve her sınır parçasının durağan noktası denenir. Örneğin `m=Lᵢ−λHᵢ` parçasının durağan noktası `(‖H‖²+3Hᵢ(Lᵢ−g))/(‖H‖²+3Hᵢ²)`. H sıfırsa λ seçimi sonucu değiştirmez. [Test](test_wedgefit.py) rastgele örneklerde ayrıca 257 noktalı bağımsız taramayı denetler.

## Eğitim ve kayıt

[Önceki çözücü](crownfit.py) ile etkin eğim kümeleri tarandı. Bulunan çözüm için ikinci dereceden kısıtlar, ikil alt sınır ve dışarıda kalan eğimlerin türevleri denetlendi. Gram matrisinde gri ile renk terimleri arasındaki çarpımlar sıfırdır. Bu sonuç ortalaması sıfır w için de geçerlidir. Sürekli çözüm yalnız ham doğrusal uzayı kapsar. 1/8192’ye yuvarlanan katsayıların [yedi aşamadaki](lockfit.py) sonuçları ayrıca ölçüldü. Yalnız iç hedefler başarısız marj kadar ve 0,002 kod ek payla sıkılaştırıldı. Kabul koşulları üç stilin birleşik RMS değerlerinde her aşamada N1 ≤ 7,46 veya 7,38, X ≥ 14,03 ve Q ≥ 1,94 olarak kaldı. Stil başına sonuçlar da kayıtta.

`raw` ham istek, `projected` kutudaki sonuç, `guarded` [eski yarım kod koruması](lockops.py) sonrasıdır. `half` ve `stored` korumasız yolun FP16 ve ardından RGB8 çıktılarıdır. `half_guarded` ve `stored_guarded` ikinci yolun karşılıklarıdır. Koruma ve sayısal dönüşümler kanalları bağımsız etkileyebilir. Bu nedenle yedi aşamada `‖O(Y)‖<‖O(Q)‖` sayıları, Q=N3 alt kümesi ve iki yönle negatif iç çarpım sayıları ayrı tutuldu. Önceki norm ölçümüyle aynı 10⁻⁹ kod sayısal payı kullanıldı. İç çarpım için pay 10⁻⁹ kod².

## Sonuçlar

Kontrol olarak [önceki Peak eğitimi](evidence/crownfit.json) tekrarlandı. Her adımda katsayılar aynı kaldı. Üç stilin yedi aşamadaki ölçümleri 10⁻¹¹ kod içinde eşleşti. Aşağıdaki iki tabloda Peak’in geçen nihai adımı ve yeni yöntemlerin **ilk** ölçülebilen adımı gösteriliyor. Daha sonraki başarısız iç adımlar altta ayrıca verildi.

| Yöntem ve bütçe | Ham X | Kutuda X | Stored N1 | Stored X | Stored Q | Stored N3 |
|---|---:|---:|---:|---:|---:|---:|
| Peak 7,46 | 14,032210 | 14,034097 | 7,459350 | 14,035532 | 1,958433 | 3,837918 |
| Peak 7,38 | 14,031768 | 14,044365 | 7,377200 | 14,046576 | 1,958586 | 4,018765 |
| Opp 7,46 | 14,030332 | 13,917686 | 7,362847 | 13,917292 | 1,961472 | 4,036651 |
| Opp 7,38 | 14,029823 | 13,863864 | 7,237350 | 13,863638 | 2,041831 | 4,307734 |
| RGB 7,46 | 14,029957 | 13,954385 | 7,394852 | 13,952647 | 1,967343 | 4,012188 |
| RGB 7,38 | 14,030347 | 13,919522 | 7,287445 | 13,917648 | 2,052625 | 4,270115 |
| Joint 7,46 | 14,029957 | 13,955272 | 7,394931 | 13,952832 | 1,967439 | 4,011610 |
| Joint 7,38 | 14,030347 | 13,920932 | 7,287384 | 13,918204 | 2,053604 | 4,269870 |

Ham X hedefe yakınken kutu uygulanınca tüm yeni yöntemlerin ilk adımında X belirgin düştü. Örneğin ilk 7,46 RGB denemesinde 14,029957’den 13,954385’e indi. Aynı istekle kare hatayı küçülten Joint 13,955272 verdi. İlk adımdan sonra daha sıkı iç hedefler de gerekli sınırı karşılamadı.

### Q ve N3 aynıyken renk normu düşenler

Her satırdaki payda 76.719 piksel. Yedi sütun yukarıda tanımlanan aşamalara karşılık geliyor. FP16 ara sonucundaki küçük farkların çoğu tam sayıya yuvarlandığında kalıcı olmadı.

| Yöntem ve bütçe | Ham | Kutu | Koruma | FP16 | Kor. FP16 | RGB8 | Kor. RGB8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Peak 7,46 | 15.085 | 15.090 | 15.108 | 43.402 | 43.601 | 4.063 | 4.041 |
| Peak 7,38 | 15.074 | 15.080 | 15.101 | 44.152 | 43.939 | 4.833 | 4.809 |
| Opp 7,46 | 0 | 0 | 1.379 | 32.681 | 33.492 | 1.938 | 1.878 |
| Opp 7,38 | 0 | 0 | 2.772 | 14.165 | 15.814 | 3.866 | 3.864 |
| RGB 7,46 | 0 | 0 | 1.275 | 31.839 | 32.559 | 2.194 | 2.161 |
| RGB 7,38 | 0 | 0 | 2.595 | 15.246 | 16.841 | 3.735 | 3.729 |
| Joint 7,46 | 0 | 0 | 1.274 | 31.971 | 32.690 | 2.186 | 2.153 |
| Joint 7,38 | 0 | 0 | 2.594 | 16.863 | 18.458 | 3.723 | 3.717 |

İlk 7,46 Opp ve RGB isteklerine eski kutu uygulandığında aynı alt kümede sırasıyla 18 ve 20 renk kaybı vardı. Yeni kutuda her iki yöntemde sıfır. Tüm eğitim pikselleri üzerinde de yeni yöntemlerin ölçülebilen tüm adımlarında ham ve kutudan sonraki negatif iç çarpım sayıları sıfırdı. Ancak 7,46 Opp ilk adımında RGB8 sonrasında Q yönünde 139.170, u yönünde 20.720 negatif iç çarpım oluştu. Bunlar yön ölçüleri, aynı piksel iki sayıya da girebilir. Renk normu kaybıyla eşdeğer değiller.

## Son iç hedeflerin üst sınırı

Sıkılaştırmanın sonunda çözücünün uygun bir etkin küme bulamamasını bağımsız olarak sınadık. A ve B, sırasıyla N1−Q ve X−Q vektörlerinin 21 terimli doğrusal alt uzaya dik izdüşümleri olsun. İzdüşüm dışında kalan bileşenlerin ortalama kareleri e₁ ve eₓ. Ham N1 üst sınırı L iken her uygun doğrusal tahmin A merkezli, yarıçapı √(L²−e₁) olan kürededir. B’ye en uzak nokta üçgen eşitsizliğiyle bulunur. Dolayısıyla

```text
X ≤ √(eₓ + (‖A−B‖ + √(L²−e₁))²)
```

Bu üst sınır Q koşulunu ve eğim işaretlerini de serbest bırakan daha geniş uzayda geçerli. Gram verisiyle **son iç adımı** denetler. Özgün eğitim sınırlarının her olası çözümde çeliştiğini göstermez.

| Yöntem ve bütçe | Ölçülebilen adımlarda stored X | Son iç N1 | Son iç X hedefi | Ham X üst sınırı |
|---|---|---:|---:|---:|
| Opp 7,46 | 13,917292 → 13,906848 | 7,457653 | 14,270380 | 14,191987 |
| Opp 7,38 | 13,863638 | 7,380000 | 14,198390 | 14,117898 |
| RGB 7,46 | 13,952647 → 13,983983 → 13,979516 | 7,460000 | 14,209918 | 14,203326 |
| RGB 7,38 | 13,917648 | 7,377632 | 14,144386 | 14,124413 |
| Joint 7,46 | 13,952832 → 13,986217 → 13,980550 | 7,457734 | 14,206454 | 14,201155 |
| Joint 7,38 | 13,918204 | 7,377632 | 14,143897 | 14,124413 |

Örneğin en yüksek stored X olan 13,986217, 7,46 Joint’in ikinci adımındaydı. Burada N3 4,254287 ve ham N1 7,460266 oldu. Bu adımda hem ham N1 hem kayıt sonrası X koşulu ihlal edildi. Tablodaki son iç hedefler için çözüm bulunamadığından bu adımlar ölçüm sütununda yer almıyor.

## Tekrar

[Denetimler](test_wedgefit.py) yönleri, kutuyu, kontrolün tüm adımlarını, her Gram çözümünü, ham RMS değerlerini ve yedi aşamanın ortak marjını sınar. Arşiv denetiminde ikinci komut tek başına yeterli. Aşağıdaki komutlar Odak dizininden çalıştırılır.

```bash
source /workspace/scratch/env.sh
taskset -c 0-4 python3 -B wedgefit.py /workspace/scratch/data
taskset -c 0-4 python3 -B test_wedgefit.py
```

Son aşamada çözüm bulunamayan satırların ham X üst sınırları arşivden yeniden hesaplanabilir.

```bash
taskset -c 0-4 python3 -B - <<'PY'
import wedgefit as w
import numpy as np
for name, row in w.read('wedgefit')['results'].items():
    end = row['history'][-1]
    if 'error' not in end:
        continue
    L, target, _ = end['limits']
    M = np.array(row['gram'])
    ids = [-4, -2]
    B = M[:21, ids]
    H = B.T @ np.linalg.solve(M[:21, :21], B)
    e1, ex = M[ids, ids] - np.diag(H)
    dist = np.sqrt(H[0,0]+H[1,1]-2*H[0,1])
    bound = np.sqrt(ex+(dist+np.sqrt(L*L-e1))**2)
    print(name, target, bound)
    assert bound < target
PY
```
