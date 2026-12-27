# Tek adayla parlama ve gölge sınavı · güç 3,00

[İki ağdaki girdiler](LANTERN27.md) incelendi. Henüz bu sahnede hiçbir yöntem çalıştırılmadı. İlk 36 geliştirme koşulunda iz, dalga ve renk RMS ortalamalarında aynı anda iyileşme arıyoruz. Adayları tek tek değerlendiriyoruz. Görüntü gücü ve zamanlama değişmemeli.

Yeni sınava alınacak tek yöntemi ilk üç gruptaki on iki yöntemden seç. Üç ortalamadan herhangi biri V3'ü aşan koşul sayısının en düşük olduğu adaylara öncelik ver. Eşitlikte, üç grupta V3 sabitken bir kodu aşan yeni renk adımlarının toplamı, sonra taşma işaretlerinin toplamı ve sonra en yüksek yerel hareket karesi küçük olanı seç. Kayıt sırası kalan tam eşitlikleri bozar. Her sayıyı tek bir kaynak ve iki aynı SPIR-V özeti üzerinden doğrula. V3 ve Echo kontroller. Link, Couple ve Oath, duvar modelinin ayrı tanı araştırmasıdır ve bu seçimde yer almaz.

Bu kural, yeni bir teste hangi adayı sokacağımızı belirler. Geçiş koşulları aynıdır. Tek bir renk sıçraması bile başarısızlık. V3, Aspen, Plum, Variance, Bridge, Witness ve Echo aynı testte kontrol olarak çalıştırılır. Seçimden sonra adayın adı, kod ve SPIR-V özetleri, bütün kontrol özetleri ve girdi damgasını Git dalına kaydet. Dört koşulun hiçbir puanını o aşamadan önce üretme.
