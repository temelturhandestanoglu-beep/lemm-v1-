# Düz duvarda ilk açık kareler neden belirleyici?

**İkinci ağda düz 60 için henüz geçerli geçmiş yokken oluşan iz, V3'ün altı açık yaştaki toplamından %38,71 fazla.** Bu koşulda geçerli geçmişi bekleyen bir yöntem, etkilediği bütün hataları sıfırlasa bile 6.715 mutlak kanal hatasıyla kalır. V3 aynı 4.746 merkezde toplam 4.841 kod hata veriyor. Sonuç yalnız Plum'ın sabit kaldığı konumları ve bu deneme girişini ilgilendirir. Bütün V4 mimarileri için bir sınır değildir.

[Ön kayıt](WALLSPAN-PLAN.md) 2b01077 · [Kanıtı hesaplayan betik](wallspan.py) · [Tam sayım testleri](test_wallspan.py) · [Kayıt](evidence/wallspan.json) · [Dört duvar denemesi](WALLCONTRAST.md)

## Neyi serbest bıraktık?

Her adreste altı kez ölçülen hata, olaylı RGB8 eksi olaysız eş RGB8. Plum’ın duvar koşulu sağlanmadığında o değer değişemez. Koşul sağlandığında ise ilk hesapta istenen her tam sayıya izin verdik. İki sabit değer arasındaki tamsayı adımlarını olabildiğince eşit bölmek en düşük kareler toplamını verir. Serbest uçta en yakın sabit değeri tutmak ek hareket gerektirmez. İz için her serbest değerin sıfır olmasına izin verdik. Bu iki en iyi ihtimal aynı çıktıda gerçekleşmek zorunda değil.

İkinci hesapta her yaş ve konumda yalnız dört gerçek RGB üçlüsünden biri kullanılabilir. Olaylı ve olaysız eşin gelecekteki değerlerini de bilen dinamik program en iyi sırayı arar. Gölgelendirici bu bilgiye sahip değildir. V3 her iki hesap tamamlandıktan sonra karşılaştırmaya girer. V3 çıktısı hiçbir seçeneğe eklenmedi.

## Ölçüm

İz alt sınırı serbest konumlarda sıfır hata varsayımıyladır. Dalgalanma, beş ardışık adımda üç kanalın RMS değeridir. Son sütun, serbest tamsayı hesabında bile adresin beş adımda V3’ten daha yüksek kareler toplamı verdiği konum sayısıdır.

| Ağ ve sahne | V3 iz | İz alt sınırı | V3 dalga | Serbest dalga alt sınırı | Dört seçenek alt sınırı | Zorunlu yerel kayıp |
|---|---:|---:|---:|---:|---:|---:|
| İlk düz 30 | 0,12428 | 0,02069 | 0,19408 | 0,09015 | 0,13455 | 652 |
| İlk düz 60 | 0,15399 | 0,03813 | 0,13852 | 0,09355 | 0,15941 | 416 |
| İlk doku 30 | 0,89595 | 0,27551 | 0,60980 | 0,32851 | 0,52747 | 426 |
| İlk ışık | 0,91545 | 0,26263 | 1,33713 | 0,30504 | 0,79779 | 0 |
| İkinci düz 30 | 0,07636 | 0,04320 | 0,25309 | 0,15153 | 0,20371 | 804 |
| İkinci düz 60 | 0,05667 | 0,07860 | 0,20415 | 0,17068 | 0,24996 | 674 |
| İkinci doku 30 | 0,72260 | 0,23062 | 0,65703 | 0,33066 | 0,53984 | 271 |
| İkinci ışık | 0,68943 | 0,19175 | 1,08839 | 0,34264 | 0,65301 | 4.821 |

## İlk iki geçişteki hata

Düz 60’ta geleceği bilen dört seçenekli hesapla bile zamansal kareler toplamı ilk ağda 1.809, ikincide 4.448. V3'ün karşılıkları 1.366 ve 2.967. İki ağda da geçerli duvar koşulunun dışında kalan adımların tamamı ilk iki geçişte oluştu. İlk ağ 549 + 74, ikinci ağ 1.970 + 104 kod kare. Her iki ağda da ilk açık karede koşula giren merkez yok. Sonraki yaşlarda 348, 3.860, 4.746, 4.746 ve 4.746 merkez koşulu sağladı.

İkinci ağda (96, 49) adresinde açılış 5. karede. İlk üç hatası sırasıyla (0,0,1), (1,0,0), (1,0,0). V3 üçünde de sıfır. Burada yerel iki kod kare açık, son üç yaşa her türlü serbestlik tanındığında da korunuyor.

**Sonraki müdahale** [geçersiz geçmişte yenilenen ve eksik katkıyı ayırıyor](EARLYCONTRAST-PLAN.md). Zaman içindeki durumu, erken katkıları veya gösterim öncesi ağ hesabını değiştiren yöntemler yukarıdaki sabit değer varsayımının dışında kalır.
