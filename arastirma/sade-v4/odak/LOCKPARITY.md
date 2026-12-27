# 18. seri · Yarım kod ve ayrık RGB aralıklarında parite

**33.204.096 kanal karşılaştırmasında 0,0001 kodu aşan ham fark, FP16 ayrımı veya RGB8 ayrımı görülmedi.** Yarım kod ve ayrık aralıkları zorlayan ek bankada da sonuç aynı. Dört yöntemin her birinde en büyük ham fark 0,0000151992 RGB kodu. Geçmişin kapalı olduğu `disabled` bankasında iki faz da FP32 düzeyinde tam eşleşti.

| Yöntem | Ek bankada FP16 orta noktası, faz 0 | Faz 1 | Sekiz bankada ham aşım | FP16 ayrımı | RGB8 ayrımı |
|---|---:|---:|---:|---:|---:|
| Flint | 12.389 | 12.450 | 0 | 0 | 0 |
| Slate | 12.243 | 12.246 | 0 | 0 | 0 |
| Jasper | 12.304 | 12.315 | 0 | 0 | 0 |
| Chert | 12.196 | 12.213 | 0 | 0 | 0 |

Tablodaki ilk iki sayı, bitişik iki FP16 değerin tam ortasındaki çıktı kanallarını sayar. NumPy ve Vulkan sayımları eşit. RGB8 yarım kodları ayrı bir sınırdır.

[Betik](lockparity.py) dört temiz gölgelendiriciden grup içi `v4_picture` işlevini ayırır, SPIR-V derlemesi ve doğrulaması yapar, çekirdekleri aynı girdilerle çalıştırır. Deney CPU4 üzerinde NumPy 2.3.5, glslang 15.2.0 ve llvmpipe LLVM 19.1.7 kullandı. [Dört kontrol testi](test_lockparity.py) geçti. Sonuç aynı yöntemin iki uygulaması arasındaki aritmetik uyumu gösteriyor. Farklı sürücülerde tam yarım kod eşiğinin aynı tarafta kalacağı garanti edilemez.

Girdiler ve sıra `60a2b30` ile, adaylar `fe265d4cfa594413fa765174ea7760bb07844675` ile donduruldu. Kaynak ve sınama betikleri bu sürümlerle eşleşti. [Katsayı kaydındaki](evidence/lockfit.json) 21 girdi özeti ayrıca doğrulandı. [Parite kaydının](evidence/parity_lock.json) SHA-256 özeti `b175948c26b035b8f874b5cf29e2542ab36b9c8e0eb6f559534d98f684bd4031`.

## Önceden sabitlenen sınama

Yöntem sırası Flint, Slate, Jasper, Chert. Güç 3,00. Grup içi piksel hesabında aynı girdiler ile NumPy FP32 ve yazılım Vulkan sonuçları karşılaştırılır. Her kanalın yuvarlanmamış mutlak farkı 255 ile çarpılır. Tek kanalda bile 0,0001 kodu aşan sonuç kayda geçirilir ve betik başarısız çıkar. FP16 ayrımı, tam orta noktada görülen ayrım ve FP16 sonrasında en yakına (eşit uzaklıkta çift tam sayıya) yuvarlanan RGB8 ayrımı ayrıca sayılır. V3 girdi olarak kullanılmaz.

İlk yedi bankanın her biri [17. seri kaydındaki](evidence/parity_support.json) SHA-256 özetiyle eşleşmelidir. Sıra `slots`, `measured`, `independent_raw`, `disabled`, `dark_motion`, `edge_gap`, `micro_gap`. Yöntem başına 7.514.592 kanal. Sekizinci `lock_box` bankası 786.432 kanal ekler. Yöntem başına toplam 8.301.024 kanal.

`lock_box` tohumu 1825031, SHA-256 özeti `1256278ac662042271adcffb705a6530de5bb2ea46c038a30df02c36bfe2f79b`. Dört kesitin her birinde 1.024 merkez bulunur.

- `half_code` içinde Q, 0,5 ile 254,5 arasındaki 255 yarım kodun FP32 karşılıklarına ve bunların hemen altı ile üstüne getirilir.
- `half_fp16` içinde Q, farklı RGB8 sonuçlarına giden komşu FP16 sayılarının tam ortasına veya bitişik FP32 değerlerine getirilir. İlk iki kesitin her dördüncü merkezinde X = P = Q. Diğerlerinde X ve P, Q'dan en fazla 0,501 kod ayrılır.
- `opposite` içinde Q'nun iki kanalı 0 ve 255. X bu iki kanalda 18 ile 56 kod içeride. P, X'ten Q'ya giden yolun dörtte biri, yarısı veya dörtte üçünde.
- `near_opposite` aynı düzeni uçlardan 0,125 ile 7,5 kod içerideki Q ile sınar. Son iki kesitte üçüncü kanal serbest. RGB kanallarının altı sıralaması kullanılır.

Son iki kesitte modelden bağımsız olarak d = Q − X için `rgbprojection.bounds(Q)` sınırlarından elde edilen üç ortak kaydırma aralığının kesişimi boştur. Koşul, max(alt − d) > min(üst − d). Bu üretim denetimi her adayın her satırında aynı dalın çalışacağını garanti etmez.

Her merkez iki fazda ve geçmiş kullanılabilir veya kapalı olarak denenir. Boşluk ağırlığı 16 değer alır. Bunlar 0, 2⁻²⁴, 0,125, 0,25 ile 0,5 ve 0,75'in kendileri ve bitişik iki FP32 değeri, 0,875, 0,999, 1−2⁻²⁴ ve 1. Her fazda merkez, boşluk ve geçmiş sırası sabittir. Ölçüm gerçek trafik sıklığını temsil etmez. Gruplama öncesindeki işlem hattını, fiziksel ekran kartını ve oyun performansını sınamaz.

## Kayıt okuma ve tekrarlama

`summary.combined` eski yedi bankayı, `summary.lock_box` sekizinciyi, `summary.total` bütününü sayar. Alt gruplar aynı satırların boşluk, geçmiş ve merkez tipi açısından ayrı dökümleridir. `failed_channels` sınırı aşan satır ve kanalı, `rounded_channels` ayrıca iki RGB8 sonucunu gösterir. İndisler sıfırdan başlar.

Depo kökünden yerel yazılım Vulkan ortamında aşağıdaki adımlar uygulanır.

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
taskset -c 4 python3 -B test_lockparity.py TestBanks
taskset -c 4 python3 -B lockparity.py --phase lock
taskset -c 4 python3 -B test_lockparity.py
```

## Ek bankada hangi dallar çalışıyor?

Ayrı NumPy denetiminde 4.096 özgün merkezin tam güven ve kapalı geçmiş durumunu aldım. Bu durumda hareket düzeltmesi yok ve gerçek istek `lockmodel.centres` sonucudur. Üç kanalın izin verdiği ortak kaydırmalar 32 terimli birleşik çözümde 1.983, orantılı çözümde 2.003 merkezde kesişmiyor. Her ikisinde de `opposite` kesitinin tamamı (1.024), `near_opposite` kesitinin ise sırasıyla 959 ve 979 merkezi bu durumda. İlk iki kesitte ortak kaydırma her merkezde mümkün.

Aynı ek bankada iki faz ve tüm geçmiş/boşluk koşullarını kapsayan NumPy karşılaştırmasında Flint'in 45.093 kanalı ve Jasper'ın 24.629 kanalı, 255 ile FP32 çarpımından sonra tam yarım kod üzerindeydi. Eşik koruması bunların sırasıyla 10.600 ve 172'sini değiştirdi. Örneğin düz bir pikselde ağırlık sıfır olabilir. **Yöntemler arası** FP16 sonrası RGB8 ayrımı Flint ile Slate arasında 19.841, Jasper ile Chert arasında 12.460 kanaldır. Bu iki karşılaştırma korumanın ne sıklıkta etkili olduğunu gösterir. Vulkan ile NumPy arasındaki hata sayımı ayrı yapılır.

Aşağıdaki tanı `odak` dizininde çalışır ve dosya yazmaz.

```bash
taskset -c 4 python3 -B - <<'PY'
import numpy as np
import lockparity as p, lockmodel as m
rows=p.lock_samples().reshape(2,p.COUNT,len(p.GAPS),2,8,4)
x,u,q=(rows[0,:,0,0,i,:3] for i in range(3))
lo,hi=p.bounds(q)
for mode,d in m.centres(x,u,q).items():
    empty=(lo-d).max(axis=1)>(hi-d).min(axis=1)
    print(mode,[int(v.sum()) for v in np.split(empty,4)])
def rgb8(z):
    return np.rint(z.astype(np.float16).astype(float)*255.)
for s,grid in enumerate(rows):
    v=p.reference(m,p.EXTRA,s,grid.reshape(-1,8,4))
    for a,b in (('flint','slate'),('jasper','chert')):
        z=v[a]*255.
        ties=(z-np.floor(z)==.5)
        print(s,a,b,ties.sum(),(ties & (v[a]!=v[b])).sum(),(rgb8(v[a])!=rgb8(v[b])).sum())
PY
```

## Hızlı harekette önceki girdiye erişim

Ağdan önceki adımda hareket etkinse [il.comp içinde hareket vektöründen kaynak konumu](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1415) hesaplanıyor. [around ve nine_moved](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1569-L1597) önceki girdinin o konumdaki çift doğrusal RGB örneğini `pq` ile veriyor. [Güven hesabı](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1782-L1800) aynı değeri sabit ekran öğeleri için `g_prev` ile karıştırıyor. Burada ek okumasız bir renk farkı ölçülebilir. Geçersiz hareket ve görüntü dışına taşan kaynaklar ayrıca ayıklanmalı.

[Ağ sonrası ayrı çalıştırmada](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1613-L1638) bu yerel değişkenler kayboluyor. `Trust` yalnız bir R16F güven değeri, D0 ve D1 ise ağ katkılarıyla ek durum bilgisi taşıyor. [joined](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L762-L767) erken dönmediyse ve hız 0,75 piksel/karenin altındaysa eski girdiyi sabit ekran konumlarında okuyor. [V4 merkez farkı](jointshader.py#L46-L47) bunun yalnızca 0,25 altındaki merkezini kullanıyor. Hızlı harekette mevcut görüntüleme yolunda taşınmış tam RGB için yeni okuma veya adımlar arasında yeni veri aktarımı gerekiyor. Yavaşlık koşulunu genişletmek derlenmiş komut sayısı aynı kalsa bile gerçek okuma sayısını artırır.
