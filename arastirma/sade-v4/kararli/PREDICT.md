# İlk iki temiz karenin CPU kestirimi

```bash
python3 -B predict.py --controls ../denge/evidence --out estimate.json
```

`F`, tests/fast217.comp içindeki iki vekil renk işleminden biridir. Ağın çıkış görüntüsü F(X), birinci katkı A = F(X) − X, ikinci katkı B = F(F(X)) − F(X). Dört komşu da aynı işlemle değerlendirilir. Giriş, işlem çıktıları ve görüntülenecek ara RGB için sıfıra doğru FP16 yuvarlama kullanılır. Bu seçim önceki yazılımsal Vulkan kayıtlarına göre yapıldı. Başka bir sürücüde aynı yuvarlama garanti edilmez.

1. Sabit kontrolde iki katkı da yerleşmiştir. Ekran hesabına (A, B) girer.
2. Geniş ışık değişimi, geçmiş desteğini sıfıra çok yaklaştırabilir. Ürün shader’ında diğer katkının kestirimi `joined` içinde bu sınırda yaklaşık 0,6 × taze katkıdır. 6. indekste ilk katkı güncellenir. İlk temiz karenin çifti (A, 0,6A) olur. Sonraki karede ikinci katkı da güncel girdiden gelir.
3. 5. indekste ikinci katkı güncellenir. Önceki ilk katkı kullanılamıyorsa ikinci işlem de X ile başlar. İlk temiz karenin çifti (0,6A, A) olur. Sonraki kare ilk işlemi yeniler, fakat önceki ikinci katkı X ile hesaplandığı için gösterilen çift yaklaşık (A, A) olur. Ancak üçüncü karede iki işlem de yerleşir. Bu olay sırasını modellemek için birinci ve ikinci katkıların piksel bazında eşitliği aranmaz.

Eşlenmiş 77.044 piksellik alan için V3 ve Balance’ın altı ağ-yüzey çiftinde kararma sonrası ilk ve beşinci indekste biten parlama sonrası ilk iki hata karşılaştırılır. Toplam 36 sayıda önceki kayıtla en büyük mutlak fark 0,000065 RGB kodundan küçüktür. Bunlar modelin kurulmasında kullanılan denetimlerdir. Yeni yöntemleri doğrulamak için ayrı Vulkan çıktıları gerekir.

Dosyanın konsol çıktısı her durumda V3’e göre farkı, JSON çıktısı yöntem başına mutlak ölçümü verir. `flash5_away` ve `flash5_temporal`, ikinci kareden sonraki dört hatanın sıfır olduğunu varsayar. Koyu yüzey aniden aydınlanırken kısmi geçmiş kalabildiğinden bu model o olaya uygulanmaz. Hareket ve duvar onarımı modellenmez. CPU yaklaşımı donanım performansı veya NVIDIA model doğruluğu ölçmez.
