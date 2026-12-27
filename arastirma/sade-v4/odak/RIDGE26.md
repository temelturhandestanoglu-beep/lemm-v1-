# Açık yüzeyin merkezinden kestirim · güç 3,00

[Deney](RIDGE26-PLAN.md) · [Tek üretici](ridge26.py) · [Her gruptaki en kötü kare, piksel ve yama](evidence/rb26c_matrix.json). Her satır aynı iki derlenmiş dosyayla çalışan tek bir yöntemin sonucudur. Üç ayrı geliştirme grubu 8, 12 ve 16 koşuldur.

|Yöntem|İzde daha iyi|Dalgada daha iyi|Renk RMS daha iyi|En kötü dalga farkı|Yeni renk adımları|
|---|---|---|---|---:|---|
|Echo|8, 12, 16|8, 12, 4|8, 12, 9|+%62,89|1351, 5634, 2315|
|Keel|8, 12, 16|8, 12, 12|8, 12, 16|+%9,64|1159, 5414, 1748|
|Ridge|8, 12, 16|7, 12, 8|8, 12, 8|+%69,29|1641, 6562, 6902|
|Spoke|8, 12, 16|7, 12, 8|8, 12, 8|+%68,42|1622, 6447, 5501|

Keel, Tangent ve Origin'in sonuçlarını ayrı ayrı alıp birleştirmeden aynı hesapta iki farklı güven durumunu denedi. Saçak grubunda en yüksek adım karesi Keel için 1445 kod², V3 için 334. Dört öteleme koşulu kayıp. Diğer iki aday alt ağdaki dark/walk30 üzerinde de dalga kaybetti. Ridge'in ana ağdaki parlak çizgi iyileşmesi koyu aralıklara taşınmadı. Bu yüzden iki yeni yön, [renklerin eksenel sırası](CREST26-PLAN.md) ve [merkez uyumu](LINK26-PLAN.md), ayrı değerlendirilecek.

[Eski sekiz](evidence/ridge26_old.json) · [Kamera](evidence/ridge26_camera.json) · [İki saçak](evidence/rb26c_score.json) · [Statik sayım](evidence/ridge26cost.json) · [Tel tanısı](WIREPROBE26.md). Oyun veya aygıt kanıtı yok.
