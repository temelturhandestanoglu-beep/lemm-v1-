# 21. seri öncesi · Yeni yüzey düzeltmesinin süresi

**İki kural da Cedar’ın hareketli duvar kaybını azalttı. İkisi de ilk karedeki hatayı korudu.** İlk karenin aynı müdahalesi koyu zeminde aydınlanırken yarar sağlıyor. [İşaretlerin dağılımı](FRESHTRACE.md) her iki olayın aynı işaretleri üretebildiğini gösteriyordu.

## Deney

[Hipotez](SURFACE-RESEARCH.md) · [Ek shader ve ölçüm](freshgate.py) · [Ham sonuçlar](evidence/freshgate.json) · [Ayrıntılı doğrulama](gateaudit.py) · [Her koşul ve en kötü fark](evidence/gateaudit.json)

Elm ve Cedar sabit. Cedar’da iki ayrı müdahale var. `unused` yalnız çevre dahil geçmiş reddedildiyse yeni yüzey ekini kullanıyor. `empty` yalnız merkez güveni tam sıfır olduğunda kullanıyor. Kadrajın geri kalanı, eksik katkının olağan onarımı ve renk hesabı aynı. İki müdahale de tanı amaçlı. Bu deneyde V3 ayrı kontrol. V4 içinde V3 çağrısı yok.

Yerel llvmpipe, Mesa 25.2.8 ve LLVM 20.1.2. İki vekil ağda 22 olay × beş yöntem × olay ve eş × 12 kare, toplam 5.280 kare. Her ağda üç kontrol × 22 koşul × üç ölçüm satırı, toplam **396 satır** GitHub ile birebir aynı. Derleyici ve SPIR-V doğrulamasından sonra çalıştırıldı. Ham kayıt için her yaşın altı kare ortalaması, ilk ve son üç kareler, her renk kanalının değişimindeki ters dönüş eşitlikleri yeniden denetlendi.

## Aynı duvar merkezinin altı karesi

Düz yüzeyde iki yürüyüş hızı ve iki ağın dört koşuluna eşit ağırlık verildi. Ana serilerin sekiz koşullu düz yüzey ölçümünde örnek grubu ve zamansal ölçü farklı. Bu tablodaki değerler o tablodakilerle birleştirilemez.

| Yöntem | 1 | 2 | 3 | 4 | 5 | 6 | Ortalama | Zamansal | Tekrar belirme |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,1422 | 0,0926 | 0,0772 | 0,1064 | 0,1083 | 0,0902 | 0,102826 | 0,197459 | 0,0061 |
| Elm | 0,1318 | 0,0755 | 0,0867 | 0,0841 | 0,0362 | 0,0141 | 0,071397 | 0,214831 | 0,0043 |
| Cedar | 0,3123 | 0,3149 | 0,3334 | 0,2736 | 0,1702 | 0,0824 | 0,247802 | 0,682915 | 0,3535 |
| Geçmiş reddedildi | 0,3123 | 0,2543 | 0,1115 | 0,0841 | 0,0362 | 0,0141 | 0,135432 | 0,428177 | 0,0455 |
| Merkez boş | 0,3123 | 0,0755 | 0,0867 | 0,0841 | 0,0362 | 0,0141 | 0,101493 | 0,286760 | 0,0147 |

Merkez boşken yapılan düzeltmede dört koşulun dördü de ikinci kareden altıncı kareye kadar Elm’in ortalamalarıyla birebir eşleşti. Yine de dört koşulun ikisinde altı kare ortalaması, üçünde zamansal hata V3’ten yüksek. En kötü altı kare farkı iki müdahalede de alt ağındaki 60 kare/s yürüyüşünde. V3’e göre fazlalık sırasıyla 0,189668 ve 0,103198 kod. Bu koşulda zamansal artışlar 0,512262 ve 0,170942.

## Hareket ve ışık karşılaştırması

| Yöntem | 12 yürüyüş | Koyu doku | Koyu doku zaman | Renkli düz yüzey | Koyu aydınlanma | 18 ışık | Işık kaybı / 18 |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,942310 | 0,820183 | 0,649262 | 0,200002 | 0,802439 | 0,714525 | 0 |
| Elm | 0,671148 | 0,615479 | 0,628533 | 0,152046 | 0,489134 | 0,400681 | 3 |
| Cedar | 0,688151 | 0,674761 | 0,904219 | 0,381191 | 0,463394 | 0,397821 | 3 |
| Geçmiş reddedildi | 0,671663 | 0,627896 | 0,704430 | 0,214533 | 0,429336 | 0,394037 | 3 |
| Merkez boş | 0,668901 | 0,618488 | 0,639600 | 0,174237 | 0,481885 | 0,399876 | 3 |

Koyu aydınlanmada ilk karede Elm’in 1,53584 kodluk hatası geçmiş reddedildiğinde 1,17705’e indi. İkinci kareden itibaren iki müdahalenin ortalama hataları Elm ile aynı. İki müdahalede en kötü ışık kaybı alt ağdaki koyu yüzeyin beşinci kare parlaması. Altı kare ortalaması V3’e göre 0,401999 arttı.

## Sonraki hipotez

Geçmiş geri geldiğinde düzeltmenin kesilmesi tek başına yetmiyor. Azalan hata eğrisi yerine aynı yüzeyi yeniden gözlediğimizde gereksiz müdahalenin hiç başlamamasını hedefle. İlk karede iki katkı arasındaki farkın, ortak parlaklık değişimiyle açıklanan ve açıklanamayan kısımlarını ayrı gözle. Yüzey adı, test kimliği, referans renk veya V3 kararı shader’a girmemeli.
