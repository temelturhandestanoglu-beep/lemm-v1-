# 25 Aralık 2026 · Hayalet izi · Birinci aday

Kural ve sahneler gerçek model çağrısından önce sabitlendi. İlk aday
`b6de8325027c6d2926cdf799ec077fd70da8f07a` üzerindeki değiştirilmemiş
`renodx-fast/il.comp` dosyasıdır. SHA-256 değeri
`5619263a91b6d600dd67ec9b5a9a786033f7b6560bffabfc3ae67dca040a5ce4`.
Araştırma dalı `35e85853`, ikinci iş emri §8 ve aynı kayıttaki gözlem araçları kullanılır.

## Ölçüm düzeni

- CC_SILVER_AARDWOLD, kurulu 2.1.18 modeli. Yazılımsal Vulkan, RDNA2 hesap yolu,
  FP16, 640×384, 12 kare, derinliksiz. Karakterli ve karaktersiz aynı kamera,
  alt piksel kayması ve aynı rastgele gren. S2 ve S3 birlikte, ağ girdilerinin eşliği denetlenir.
- V3 yayımlanan Sade, SADE=3. Y1 bugünkü seçenek, SADE=4.
  K kontrolünde yalnız even_here sonucu false olur. İlk tekrarda iki güç ve iki çizimde
  Y1 ile K bayt bayt aynıysa kapı açılmamıştır. Tek tekrar yeter ve iz artmış sayılmaz.
- Her etkin sahnede V3 ve Y1 tam **üçer** tekrar. İlk karenin tek bir kanalında bir kod
  oynar. dagilim.py ile aynı sıra, sıfır tabanlı (x, y, kanal) üçlüleri
  (4,380,0), (94,373,1), (184,366,2). 255 için bir azalt, öbürlerinde bir artır.
  Karakterli ve karaktersiz eşlere aynı müdahale uygulanır. Her gücün aritmetik
  ortalamaları karşılaştırılır. Sonuca göre tekrar eklenmez.
- sinav_h2.py ölçüleri kullanılır. Zorunlu ayrı karşılaştırmada sinav3_veri.py'nin
  on sahnesi ve on karelik özgün takvimi ile aynı girdinin Gerçek 2 çıktısı,
  zorunlu.py ve olcgen.py kullanılır. Özgün resimlerin tümü yayımlanmadığından
  yeni sonuçlar eski sayısal kalibrasyonun birebir tekrarı sayılmaz.

## Sahneler

Yeni sekiz sahnenin hareketi, ışığı, rengi ve karakteri bu kayıttaki [y1.py](y1.py)
ile donduruldu. [sahneler.tsv](sahneler.tsv) kaynak resimlerin özetlerini içerir.
Düz ve desenli alanı birlikte içeren ilk üç arka plan
[SuperTuxKart galerisinden](https://www.supertuxkart.net/Gallery) alındı.
SDK örnekleri GPUOpen FidelityFX-SDK 60f4ea81 ağacından. Görüntüler depoya eklenmez.

| Sahne | İçerik |
|---|---|
| y-buz | Karlı yol, ağaçlar ve ışık |
| y-iskele | Karanlık geçit, pencere ve çevre |
| y-teras | Açık saha, ağaçlar ve gölge |
| y-kirec | Açık sıcak duvar |
| y-alci | Daha koyu soğuk duvar |
| y-sis | Sis içinde dallar |
| y-atlas | Kıvrımlı kumaş, pozitif kontrol |
| y-kafes | Sert ızgara dokusu |

Gerileme takımı hayalet_veri.py'nin h2, h4, h5 ve h6 kümelerindeki 24 tarifin
tamamıdır. Kaynak resimler yerel ikameler olduğundan eski sınavın sonuçları değiştirilmez.
Bu sahneler yeni sınavın sekiz sahnesine katılmaz.

## Geçme sınırları

İki güç ayrı ayrı geçmelidir. Yuvarlama yalnız gösterimdedir.

1. Her sahnede 2 kod üstü iz payı artışı en fazla 0,2 yüzde puan, basamak artışı en fazla 0,05 kod.
2. İzli kumaşın payı en fazla kapalı hâlin yarısı. İz yoksa pozitif denetim kanıtlanmış sayılmaz.
3. Yakın, uzak ve boş titreme oranlarının her biri en fazla 1,03.
4. Duvar ve karakter ince ayrıntı oranlarının her biri en az 0,98.
5. Uzakta mutlak ton farkı ortalama en fazla 0,3 ve tek sahnede 0,6 kod. Karaktersiz en fazla 0,15 kod.
6. Güç 3,00 için zorunlu ortalama kenar izi ≤ 2,836, açık duvar ≤ 1,000, kask arkası ton ≤ 1,351.
7. Değişmemiş tests/ghost219.sh, en zor bölge 2 ve uzak bölge 1,5 kod.
8. Kapalı yolun dört yayımlanmış geçiş programı 2.1.18 ile aynı kalır. 2.1.19'a daha önce alınan
   iki siyah düzeyi değişikliğine dokunulmaz. NR gücü ve renk değiştirilmez.

Başarısızlıkta farklı sahnelerle en çok iki yeni aday önceden kaydedilir.
Gerçek model çalıştırılamazsa sonuç üretilmez, seçenek değiştirilmez ve kapalı kalır.

## İkinci aday · 25 Aralık 2026

İlk aday yeni sekizli içinde kumaş pozitif kontrolünü kanıtlayamadı. Kayıtlı
kumaşta iki kodu aşan iz iki tarafta da sıfırdı. Bu satır aynen korunuyor.
Gerilemede g-perde üçlü ortalaması hem iz hem titreme sınırını, g-gece de iz
sınırını aştı. İlk aday elendi. Kalan gerileme kümeleri ayrıca sürüyor.

İkinci aday yalnız LEMMY_SADE_GHOST içinde adım 4'teki
`smoothstep(0.2, 1.5, sum) * (1.0 - had.a)` ifadesinde 1.5 yerine 1.0 kullanır.
Böylece güvenilir çevre örneklerinin toplam ağırlığı bir tam örneğe ulaştığında
karakterden pay taşıyabilen piramit bilgisini bırakır. Amaç, geçiş anında yanlış
renk kalmasını azaltmak. Ek doku okuması yok. Yayınlanmış Sade, güç ve bölge
kararı değişmez. Deneysel il.comp SHA-256 değeri
`199f0cb23dd1c94c1a4d3358cc659ad8c4ce54559a7f26c7e3ccf6012adb5e8b`.
Deney ayrı çalışma dizininde yürütülür. İlk adayın derleme kaydı korunur.

İkinci adayın [sekiz tarifi](y2.py) ve [ek kaynakları](sahneler-y2.tsv)
önceden donduruldu. Tohum 251220. Kule, viraj ve arena karışık oyun zeminleri,
kil ve grafit düz duvar, pus sis, keten kumaş ve ızgara sert doku.
İlk adayın sekiz sınırı, derinliksiz gerçek standart Silver modeli, iki güç,
12'şer kare, çift çizim ve tek piksellik üç müdahale aynen geçerli. Her etkin
sahnede üç, K ile birebir eşit olanlarda bir tekrar. Keten kumaş pozitif kontrolü.
g-perde ve g-gece dahil daha önce görülen sahnelerin hiçbiri yeni sınava katılmaz.
Bir gerileme sınırında kalan aday, yeni sekizliyi geçse bile elenir.
Aynı girdi ve aynı programın daha önce hesaplanmış karşılaştırmaları, girdinin
ve programın eşliği doğrulanarak tekrar kullanılabilir.
