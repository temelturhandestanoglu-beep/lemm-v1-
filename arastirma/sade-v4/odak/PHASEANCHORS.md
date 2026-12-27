# Sekiz komşunun yetersizliği

[Ön kayıt](PHASEOBS-PLAN.md) · [inceleme](phaseanchors.py) · [kayıt](evidence/phaseanchors.json)

Hedef, olaysız eşteki iki artımın FP16 bit değerlerini aynı anda bulmak. Geçişteki sekiz adresi sırasıyla dört çapraz (±4,±4) ve dört eksen (9 piksel) olarak aldım. Tam karede karşılık gelen merkez işaretlerinin güveni en az 0,999 ve RGB8'e çevrilen eskilik kanalı sıfır. Bu örnek seçimi komşunun yerleşik olduğu yönünde bir tahmindir. İki artımın birden eşit olması gösterimden sonra sıfır hata garantisi vermez. Uygulanan analiz, paylaşılan bellekteki gerçek komşu okumasını ayrı bir geçişle doğrulamıyor.

Düz 60'ta ilk yaşın ikinci yuvası en sorunlu yer. O yuvada erken maskede A ağının 2923 kodluk toplam hatasının 576'sında en az bir aday tam aynı X değerine sahip. İlk aday seçilirse 342 kodluk bölgede iki artım da doğru. B için 3054 koddan 805'inde destek, 506'sında iki doğru artım var. Dört yakın komşu rengi de eşleşsin koşulu bunu 361 ve 521'e çıkarıyor. Eş X ve N ya da yer değiştirmiş artım eşliği iki ağda da hatalı tek bir bölgeyi kapsamıyor.

Koyu doku 30'da aynı X ile ilk adayın iki artımı doğru verdiği hatalı bölge yok. Bu yüzden komşu artımlarını görüntüye taşımayı seçmedim. Merkezin **gerçek ağ girdisine** bağlı dönüşüm ayrı denenmeli. Olaysız RGB8, koşul adı ve adresler yalnız laboratuvarda kullanılıyor.

```
python3 -B phaseanchors.py "$PHASE"
python3 -B -m unittest test_phaseanchors
```
