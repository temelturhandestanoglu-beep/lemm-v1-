# Sade V4 · Yankı 26 · Geliştirme verisinin tekrarı

Güç 3,00. İki vekil ağda daha önce kullanılan sekiz duvar ve on iki kamera koşulu var. Tümü geliştirme verisi. Karşılaştırma yedi yöntemle sınırlı. Domain ve Accord ortak örnekleme alanının köşelerini aşan komşular okuduğu için çıkarıldı. Echo bu denetimi geçti. Bu paket bağımsız sınavı, gerçek oyun başarımını ve sürüm kararını kapsamıyor.

## Paketten tekrar

ZIP’i açıp dizininde Python 3.10 veya üzeri ve NumPy ile çalıştırın. Ekran kartı, ağ bağlantısı ve depo gerekmez. HTML dosyası tek başına tarayıcıda açılabilir.

~~~sh
python3 -B -m unittest -v test_replaydev26
python3 -B replaydev26.py
~~~

İkinci komut SHA256SUMS listesini denetler. 140 özgün RGB8 çifti, 5 merkez eşlemesi, işaretli farkların özeti, yaş toplamları, renk sıçramaları, yeni kenarlar, taşmalar ve 720 yerel tepe yeniden doğrulanır. HTML ve scores.csv içerikleri bellekte tekrar üretilir ve paketle bayt düzeyinde karşılaştırılır. Bu işlem kayıtlı görüntüleri ölçer. Shader ve ağı yeniden çalıştırmaz.

## Bulgular

286.400 merkezde her örneğe aynı ağırlık verildi. İz / dalgalanma / renk değerleri V3 için 0,76551 / 1,11006 / 1,76083 ve Echo için 0,16285 / 0,68210 / 0,76543. Üç ortalama da 20 koşulun her birinde Echo için daha düşük. İlk açık karede base/flat/walk30 koşulunda Echo’nun ortalama izi daha yüksek.

V3 renk farkının sabit olduğu 812.014 geçişte bir kodu aşan yeni olay sayısı Echo için 6.985, Witness için 7.768. Echo’da 17.100 yeni kenar ve 687 parlaklık taşması sayıldı. En büyük yeni renk adımı base/inlay/counter (157,102) konumunda 5. karede 17 kod. En büyük 5×5 iz artışı alt/dark/rise (373,199) merkezinde 6. karede 47’den 137’ye çıktı. En büyük 5×5 dalgalanma artışı base/inlay/counter (158,99) merkezinde 5. karede 402’den 4.250’ye çıktı. Bu yerel değerler normalleştirilmemiş toplamlardır.

## Adres ve ölçü

- Her .rgb dosyası C sıralı uint8 [olay ve eş, 6 yaş, N merkez, RGB]. Aynı hareket etiketini taşıyan .xyz, küçük uçlu int32 [N, 3] olarak x, y ve ilk kareyi verir. Piksel ve kare sıfır, yaş bir tabanlıdır.
- Önce int32’ye yükseltilir. e = olay − eş. İz, kanal başına altı yaşın mutlak ortalaması. Dalgalanma, beş ardışık Δe’nin kare ortalamasının karekökü. Renk, e içindeki R−G ve B−G’nin kare ortalamasının karekökü.
- scene_colour doğrudan olaylı karelerin renk adımını kullanır. V3’te iki renk adımı da sıfırken yöntemde en büyük mutlak adım >1 olmalıdır. Eş farkının adımı bu ölçüye karışmaz.
- Aynı ilk kareli yatay ve düşey komşularda olaysız eş sabitken olaylı görüntüde beliren yeni kenarlar sayılır. 3×3 eş parlaklık aralığının bir koddan fazla dışına çıkan merkezler ayrıca sayılır. Parlaklık, kaydedilmiş RGB kodlarının 2126, 7152 ve 722 katsayılarıyla ağırlıklı toplamının 10000’e bölümüdür. İki sayım da V3’te zaten bulunan ihlalleri dışlar.
- Konumsal kayıp aynı adreste yöntemin hatası eksi V3 hatasıdır. İzde mutlak RGB toplamı, hareket ve renkte kare toplamları kullanılır. 5×5 pencerede 25 merkez aynı başlangıç karesini taşır. Her ölçüde en yüksek artışın iki taraftaki toplamları, adresi, karesi ve yaşı eski kayda göre doğrulanır.

## Kaynaklardan yeniden paketleme

Depodaki odak dizininde önceki 16 ham dosyanın bulunduğu çalışma alanında, yeni bir geçici dizin adıyla çalıştırılır.

~~~sh
python3 -B replaydev26.py --build /workspace/scratch/yanki26-paket --scratch /workspace/scratch --out /workspace
~~~

Sadece paketlemede replay25 ve phaseveil adres üreticileri kullanılır. Ortak Plum ve V3 bloklarının özdeşliği doğrulanır. Asıl local26_old ve local26_camera kayıtlarının SHA-256 değerleri PINS içindedir. ZIP’teki aynı adlı JSON dosyaları yedi yöntemin gerekli alanlarına indirgenmiştir ve kendi özetleri EXTRACTED içindedir. Özgün kanıt kayıtları değişmez.
