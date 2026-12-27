# İlk açılma karesi izi belirliyor

Spar 3,00 ile **iki ağda da şeridin bıraktığı yedi bölgenin yedisinde ilk görünür karede yönlü iz arttı**. İlk kareden ikinciye geçişte kalıntının dalgalanması her iki ağda da gözlenebilen altı bölgenin beşinde daha fazla. Bu ölçüm yedi ayrı oyun veya birbirinden bağımsız yedi deney anlamına gelmiyor. Tek şerit aynı duvarın üzerinden geçiyor.

| Ağ | İlk görünür karede V3 → Spar | İkinci açık karede V3 → Spar | İlk kare dışında kalan toplam iz farkı |
|---|---:|---:|---:|
| Small | 0,7746 → 1,4749 | 0,4690 → 0,5786 | +1.447,12 |
| Silver | 4,5839 → 5,8433 | 3,0559 → 3,0286 | −5.995,79 |

İlk iki sütun piksel başına izdüşüm, son sütun toplam. Small'da ilk karede toplam +10.549,36 kod, sonraki ölçümlerle birlikte +11.996,48. Artışın %87,94'ü ilk açılmada. Silver'da ilk açılmada +18.971,25 kod, sonraki azalmadan sonra dahi +12.975,45 kalıyor. Bu yüzden yalnızca kararlı hale gelmiş duvarın iyileşmesini ölçmek yanıltır.

## Örnek sayısı ve sınırlar

[Betik](cohorts.py), [Small](small-cohorts.json) ve [Silver](silver-cohorts.json) sonuçlarında bir bölge sekiz sütun × 269 satırdır. Aynı bölgenin ilk açılmasından beş kare sonrasına kadar kayıt varsa her yaşta ayrı satır vardır. 27 bölge ve yaş birleşimi, 58.104 piksel-kare ve 43.040 ardışık adım yeniden sayıldı. Veriler [tanımdaki](../STRIPE.md) ham görüntüler, iki tekrarın kimliği, yönlü toplamlar ve hareket enerjisi ile denetlendi.

Yaş arttıkça örnek sayısı yediden ikiye düşüyor. Bu yüzden tüm yaşlarda izlenebilen aynı iki bölge de ayrıca karşılaştırıldı. İlk açılmada bu sabit kümede de fark Small +0,3203 ve Silver +0,8459 kod. Daha sonraki yaşlarda işaret sabit kalmıyor. Bu ayırma açılma zamanını, dokuyu ve ağın yuva sırasını nedensel olarak ayırmaya yetmiyor. Aynı alanın farklı başlangıç anıyla tekrarı gerekiyor.

İlk hipotez, örtülü geçmişten getirilen katkı ile bugünkü ölçümün ayrıştığı anı, doku bilgisini zayıflatmadan ele almak. Sadece üçüncü katkı eğrisini değiştiren Pergel ve Simetri ile ortak önceki aşamanın etkisi ayrı araştırılacak. Test 320 × 320 sentetik şerit ve kendi şeritsiz karşılığı ile sınırlı. FPS, insan algısı ve NVIDIA hedefi ölçülmedi.

```bash
cd arastirma/sade-v4/mochi/three
python3 -B -m unittest test_cohorts
python3 -B cohorts.py
```
