# R17 kare ölçerinin örtücü rengine duyarlılığı

Geliştirme tanısı. Ağırlık güncellemesi yok. Her ailede aynı hareketli nesneye parlaklığı tam koruyan yedi renk verildi. Birincisi nötr, kalan altısı RGB birim vektörlerinin parlaklık bileşenini çıkardıktan sonra iki işarette yasal renklere ulaşılabilen mesafenin %98'idir. Maske yalnız örtücüde ve HUD dışındadır. Geometri ve arka plan aynı kalır. Native R17 geçidi 32×32 kare örneklerinin her birini önce özelliklere dönüştürür. Son katman doğrusal olduğundan her noktaya bir skaler oy atanabilir. Oyların ortalaması ile özgün son katman farkı 0,00002'den küçük olmalıdır.

`swing` bir karede yedi renkteki en büyük ve en küçük karışım katsayısı farkıdır. `flip` bu renkler arasında 0,5 sınırını geçen kare oranı. Yalnız örnek kafesinde nesnesi bulunan kareler sayılır. `twin` gerçek nesneli ve nesnesiz girişlerin katsayı farkıdır. `error` ray2 için 1 ve diğer iki grupta 0 olan veri kaynağı etiketinden mutlak sapmadır. Bu son iki ölçü tüm karelerde hesaplanır. Dizi ortalamaları eşit ağırlıktadır. ray2'de yalnız iki ayrı aile vardır. Bu tanı genelleme veya görsel kalite kararı sağlamaz.

|Alan|Özgün açılım|Oy ±8|Özgün ikiz farkı|Oy ±8 ikiz farkı|
|---|---:|---:|---:|---:|
|ray2|0,54959|0,41888|0,00024|0,00583|
|Light32|0,53111|0,23722|0,03493|0,03477|
|field|0,17162|0,04955|0,01774|0,01774|

Aşırı oyları sınırlamak renk duyarlılığını azaltırken eski ray2 ikiz farkını yükseltti. Satır ve sütun boyunca dörder bölgeye ayırıp ortancayı almak field alanında açılımı 0,01268'e düşürdü, ray2'de 0,54058 kaldı. Eleme, kırpma ve bölge ortancası denemelerinin tamamı [sayısal kayıtta](r17-meter.json.gz). Tek başına çıkarımda bu işlemleri uygulamak riskli. Eğitimde gerçek ikizleri ve aynı nesnenin farklı eşparlaklık renklerini birlikte kullanarak geçidin nesne renginden kaynaklanan değişimini azaltmak ayrı bir hipotezdir.

G2 dizininde `PYTHONPATH=s32/next:s32:. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -m benefit.diagnostic.meter s32/next/models/r17.lnr .work/r17-meter.json.gz`.
