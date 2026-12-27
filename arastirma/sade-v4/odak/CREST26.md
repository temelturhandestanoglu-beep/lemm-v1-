# Filament · 36 geliştirme koşulunda yürütülen seçim

[Üç model](CREST26-PLAN.md) · [Üretici](crest26.py) · [En kötü kare, adres ve 5×5 alan](evidence/rb26d_matrix.json) · [Önceden belirlenen seçim](SELECTION27.md) · [Yöntemler](evidence/lantern27_method.json) · [Karar](evidence/selection27.json)

**Tek bir Filament ikili çifti, 36 geliştirme koşulunun hepsinde ortalama iz, zamansal adım RMS ve renk RMS değerlerini V3'ün altına indirdi. Ancak 10500 yeni renk adımı var. Geçiş reddedildi.** Pike ve Crest de aynı üç ortalamada 36 kazanım verdi. Yeni renk adımı sayıları Pike için 10528 ve Crest için 10575. Önceden belirtilen sıralama ile Filament, sonraki bağımsız sınavın tek adayı oldu. Aynı veri üzerinde geliştirilen yöntemler için bu bir bağımsız sınav sonucu sayılmaz.

## V3 karşısında Filament

Aralıkların her biri koşul düzeyindeki yüzdelik azalışın en küçük ve en büyük değeridir. Her satır ayrı değerlendirilir. Son iki sütun V3'te yokken çıkan olayları sayar. Taşma bir risk işaretidir. Görsel incelemeyle doğrulanmış hale sayısı anlamına gelmez.

|Grup|Koşul|İz azalması|Dalga azalması|Renk RMS azalması|Renk adımı|Taşma|
|---|---:|---:|---:|---:|---:|---:|
|Eski hareketler|8|%63,97–96,59|%15,11–47,40|%23,00–78,46|1172|396|
|Fren ve ters hareket|12|%79,30–91,44|%21,85–52,68|%50,18–70,77|5481|265|
|Çift saçak|16|%61,17–66,03|%14,02–41,34|%29,87–38,09|3847|1450|

Filament parlak sırtlar için üç kanalda da eksenel komşulara eşit veya yüksek olma ve en az bir komşunun iki katını aşma koşulunu uyguluyor. Diğer yüzeylerde Keel hesabı korunuyor. Denetim, komşu rengiyle merkezi karıştırmadan merkez ölçümünden karşı ağ katkısını kestiriyor.

## Sorunlu anlar

- Base/inlay/counter sahnesinde 5. karede (156,98) noktasındaki adım hatası V3'te 0, Filament'te 722 kod². İkinci ağdaki aynı sahnede en kötü 5×5 yama (158,99) merkezinde 2065'ten 5605'e yükseldi.
- Alt/cool_near/offset içinde (200,117) 6. karede V3 için 30, Filament için 1445 kod². Alt/cool_near/jitter_offset sahnesinin ikinci karesinde ortak merkezlerin toplam adım hatası 13781'den 22951'e çıktı. Tüm sahnenin ortalaması düşerken tek kare ağırlaşabiliyor.
- İki saçak grubunda Echo toplam 2315 ve Filament 3847 yeni renk adımı üretti. Tek başına ortalama hataya göre seçim bu kaybı gözden kaçırır.

## Maliyet

[Statik SPIR-V sayımı](evidence/crest26cost.json) için V3'te 10754 ve Filament'te 11266 matematik komutu var. Görüntü okuma, yazma ve bariyer iki yöntemde de sırasıyla 674, 131 ve 15. Matematik sayısı %4,76 arttı. Bu oran FPS, giriş gecikmesi veya kare süresi değişimini göstermez. Deneyler yalnız 3,00. V3 sürüm olarak korunuyor.
