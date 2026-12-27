# Güncel gözlemden karşılık seçimi · 3,00

[Ön kayıt](LINK26-PLAN.md) · [Yöntem](link26.py) · [Üç grubun ayrıntılı sonuçları](evidence/rb26e_matrix.json)

Üç model de reddedildi. Önceki yüzeyin tahminini kontrol etmek bazı noktalarda yeni renk adımlarını azaltıyor. Fakat seçilmiş 11 tel örneğindeki başarının tamamı genellenmedi. Geçerli pikselin iki katkısını birden tahminle değiştiren Couple en ağır kaybı getirdi.

|Yöntem|İzde daha iyi|Dalgada daha iyi|Renk RMS daha iyi|En kötü dalga artışı|Yeni renk adımı|
|---|---|---|---|---:|---|
|Link|8, 12, 16|7, 10, 8|8, 12, 16|%27,97|989, 5772, 4588|
|Couple|8, 12, 12|6, 5, 0|8, 12, 16|%112,46|1870, 5854, 4684|
|Oath|8, 12, 16|7, 9, 0|8, 12, 16|%25,42|896, 6245, 3235|

Sıra eski sekiz, kamera on iki ve çift saçak on altı koşulu. Oath, eski sekiz koşulda Filament'in 1172 yeni renk adımını 896'ya indirirken taşma göstergesi 396'dan 888'e yükseldi. Her aday ayrı bir program olarak değerlendirildi. Bağımsız parlama ve gölge sınavı için dondurulmuş Filament seçimine bu üç yöntem katılmadı.
