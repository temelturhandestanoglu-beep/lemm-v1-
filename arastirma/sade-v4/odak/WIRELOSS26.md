# Tel ve şerit çevresinde hareket hatası · 3,00

**Merkezin 9×9 çevresi tek renk olsa bile taşınan yanıt yüksek hareket hatası üretebiliyor.** Witness’ın Bridge’e göre eklediği 505.488 kod² zararın 504.949’u ilk açık kareden ikinciye geçişte. Yalnızca `slot=1` çıktılarındaki farkı tutmak toplam artışın neredeyse tamamını yeniden üretiyor.

[Phaseveil](PHASEVEIL25.md) artık geliştirme verisi. [Kod](wireloss26.py) iki vekil ağdaki mevcut RGB8 kayıtlarını tekrar okur. [Sonuç](evidence/wireloss26.json) 12 koşulu içerir. Aşağıdaki toplamlar aksi belirtilmedikçe iki ağın iki hareketinde `strand` zeminini, 26.044 merkez kaydını ve 130.220 geçişi kapsar. İki ağ aynı konumları görüyor. Yeni ağ, gölgelendirici veya bağımsız sınav çalıştırılmadı.

## Zararı hangi merkezler taşıyor?

Her yöntemin kendi örtülü ve olaysız eşleri arasındaki işaretli RGB farkı e olsun. Geçiş enerjisi ‖e(t+1)−e(t)‖². Karşılaştırmada tek geçiş enerjilerinin farkı d için zarar Σmax(d,0), fayda Σmax(−d,0). Net değer zarardan faydanın çıkarılmasıyla bulunur. Birimler kod², yüzdeler veya RMS farkları toplanmadı.

|Karşılaştırma|Kötü adım|İyi adım|Zarar|Fayda|Net|En kötü 5×5 farkı|
|---|---:|---:|---:|---:|---:|---:|
|Bridge − V3|9.682|51.289|65.562|191.225|−125.663|899|
|Relay − V3|11.225|50.767|639.735|190.422|449.313|11.563|
|Witness − V3|9.720|52.590|567.279|193.485|373.794|11.563|
|Relay − Bridge|2.709|1.990|577.144|2.168|574.976|11.563|
|Witness − Bridge|2.617|5.668|505.488|6.031|499.457|11.563|
|Witness − Relay|863|4.134|58.639|134.158|−75.519|3.685|

Witness’ın Bridge’e göre fayda sağladığı geçişler daha sık, ortalama kazançları yalnızca 1,06 kod². Zarar veren geçişlerin ortalaması 193,16 kod². Beş geçişi önce merkez bazında toplarsak 2.303 merkez kötüleşiyor, 3.772 iyileşiyor. İlk geçişte net +501.176, son dört geçişte −1.719. Mutlak RGB iz toplamı V3’e göre 292.636 kod azalırken Bridge’e göre 33.426 kod artıyor.

|Merkez sınıfı|V3|Bridge|Relay|Witness|Witness − Bridge zararı|Faydası|
|---|---:|---:|---:|---:|---:|---:|
|Tel ve şerit dışı zemin|193.381|64.830|631.202|555.854|496.904|5.880|
|Tel|143.092|160.745|160.745|160.745|0|0|
|Şerit|56.561|38.879|47.483|47.312|8.584|151|
|Kesişim|16.038|18.955|18.955|18.955|0|0|

Kayıp çoğunlukla telin yanındaki zemin renginde görülüyor. Tel ve kesişimde Bridge’in V3’e göre zaten taşıdığı kayıp sürüyor. Gözlem bir vericinin tam konumunu, güvenini veya saklı ağ durumunu göstermiyor.

## Açılış ile yuvanın etkisini ayırmak

Açılma karesi çift olan 14.126 merkezin beş geçişinde Witness − Bridge net −2.192, tek olan 11.918 merkezde +501.649. Bunlar merkez grupları. Yuvayı ayrıca incelemek için her yaşta kare numarasının ikili kalanını kullandık. Olaysız eşler Bridge, Relay ve Witness için birebir aynı. Olay çıktısını yalnız seçilen yuvadaki yaşlarda ilgili yöntemden, kalan yaşlarda Bridge’den alıp geçişleri yeniden hesapladık.

|Tutulan fark|Farklı merkez|Zarar|Fayda|Net|En kötü 5×5|
|---|---:|---:|---:|---:|---:|
|Relay, yuva 0|2.375|161.829|1.949|159.880|5.572|
|Witness, yuva 0|5.050|1.359|6.076|−4.717|25|
|Relay veya Witness, yuva 1|1.901|499.718|212|499.506|11.563|

Yuva 1’de Relay ve Witness çıktıları 12 koşulda da birebir aynı. [Witness](reach25.py) vericiye ek ilk yanıt denetimini yalnız yuva 0’da uygular. Yuva 1’de yanıt aktarımı aynı kalır. İki yuvanın etkileri toplanırken etkileşim eklenir. Aday ve Bridge farkı δ ise bu terim her geçişte −2⟨δ(t),δ(t+1)⟩. Relay için toplamı −84.410, Witness için +4.668. Kod özdeşliği her geçişte tam sayılarla doğrular. Bu işlem kaydedilmiş gösterim farkını açıklar, yeni bir ağ çalışmasının sonucu değildir.

## Çevreyi genişletmenin bedeli

Her yaşta olay karesinde merkezle tam aynı RGB8 kodunu taşıyan çevreleri seçtik. Uymayan yaşlarda Bridge’i kullandık. Her iki uç yeniden seçildiğinden kuralın açılıp kapanmasıyla oluşan adımlar da sayıldı. Açılış sütunu ilk açık yaşta koşula uyan merkez sayısı, farklı merkez sütunu altı yaşın en az birinde Witness ile Bridge farkının kaldığı merkez sayısıdır. Zarar ve fayda Bridge’e göre.

|Destek|Açılış|Farklı merkez|Zarar|Fayda|En kötü 5×5|
|---|---:|---:|---:|---:|---:|
|Dört eksen komşusu|18.666|6.448|505.488|6.031|11.563|
|3×3|16.292|5.716|465.372|5.491|11.563|
|Manhattan yarıçapı 2|14.530|5.065|409.694|4.792|11.346|
|5×5|11.586|3.967|343.420|3.868|10.337|
|7×7|6.888|2.480|203.099|2.452|10.281|
|9×9|3.624|1.414|111.895|1.439|7.933|
|11×11|1.514|578|32.543|655|3.955|
|13×13|504|162|8.957|208|3.092|
|15×15|132|18|0|30|0|
|17×17|12|1|0|2|0|
|19×19|0|0|0|0|0|
|Ortak 101 konum|0|0|0|0|0|

Tüm 16×16 grup içi konumlar için ortak erişim alanı 9×9 kare ile dört eksende 5–9 uzaklıkları kapsar. [Test](test_wireloss26.py) bunu yüklü 896 konumun öteleme kesişiminden hesaplar. Daha büyük tam kareler yalnız çevrimdışı tanı içindir. 9×9’da kanal başına bir kod tolerans aynı sonucu verir. Yalnız açılma anındaki 9×9 koşuluna uyan merkezlerin tüm yolunu değiştirmeden sayarsak 111.825 zarar ve 1.120 fayda bulunur. JSON’da bu ayrı ölçü `start_cohort` alanındadır.

15×15 desteğin Witness zararı bu kayıtta sıfırlansa da sadece 18 merkez değişiyor. Relay aynı destekte 42 kod² zarar veriyor. 101 konumun tam eşitliği tel ve çapraz zeminlerinde bütün farkları kaldırıyor. Basamakta ise Witness için 794 zarar ve 4.453 fayda kalıyor. Daha geniş eşitlik sınaması tek başına genel koruma sağlamıyor.

En kötü 5×5 yalnız aynı karede açılmış 25 merkezli tam yamalardan seçildi. İlk ağda zıt hareket sırasında (150,89), kare 6’da Witness hem V3’ten hem Bridge’den 11.563 kod² daha kötü. 9×9 eşitlik kuralı uygulandıktan sonraki en büyük Witness − Bridge kaybı ilk ağın frenlemesinde (211,188), kare 2’de 7.933 kod².

## Aynı görüntüye ters karar gereken örnekler

Her ağ ve olay için ilk iki açık karenin merkez çevresindeki bütün RGB8 kodlarını ve ilk karenin numarasını birlikte sınıflandırdık. Renklerin merkezle aynı olması şartı yok. Adayı veya Bridge’i **ilk geçişin tamamı için tek seferde** seçen ve yalnız bu gözlemi kullanan bir kural aynı sınıftaki iki örneği ayıramaz. Her sınıftaki zarar H ve fayda G ise her örnekte daha iyi olanı bilen seçiciye göre en az kayıp Σmin(H,G). Hiçbir örnekte zarar vermemek için H>0 olan bütün sınıfların faydasından vazgeçilir.

|Witness gözlemi|Sınıf|İki işaretli sınıf|En az kayıp|Sıfır zarar için kaçan fayda|
|---|---:|---:|---:|---:|
|Merkez ve dört komşu|1.152|23|1.676|3.642|
|5×5|6.086|146|1.170|2.675|
|9×9|16.968|95|378|655|
|Ortak 101 konum|22.602|50|68|108|

İlk ağın frenlemesinde kare 3 ile 4’te (115,57) ve (112,82) çevresindeki 9×9 yamalar aynı. Witness − Bridge geçiş farkları +882 ve −2 kod². İkinci ağın zıt hareketinde kare 5 ile 6’da (173,133) ve (136,68) için 101 konumun tamamı aynı, farklar +107 ve −1 kod². Bu sınır yalnız bu iki çıktıyı söz konusu gözlemden seçme problemine aittir. Güven, geçmiş, konum, verici çevresi veya ağ yanıtı gören bir yöntem için alt sınır vermez.

## Tekrar denetimi

[Esas puan kaydının](evidence/phaseveil25_score.json) SHA-256 özeti kodda sabit. İki ham iz, her koşul ve yöntem dilimi, olay maskeleri, merkez sırası, üç gölgelendiricinin kaynakları ve eski toplamlar ile en kötü yamalar denetlenir. `RUN` mevcut Phaseveil çalışma dizinidir. Python ve NumPy ile tek çekirdekte yeniden hesaplama aşağıdadır. İlk üretimde `--write` eklenir. Var olan kaydın üzerine yazılmaz.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 1 python3 -B wireloss26.py "$RUN"
taskset -c 1 python3 -B -m unittest test_wireloss26
```
