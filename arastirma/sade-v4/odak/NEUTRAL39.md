# Koyu frende rengin değişmediği parlaklık adımı

[Heddle ve Tiller](RUDDER34.md) aynı iki geçişi kullanır. Geçerli hareketli geçmişte Tiller son düz duvar kestirimini kullanmıyor. Bu yüzden aralarındaki fark o kestirimin etkisini incelemeye yarıyor. Burada yalnız arşivlenmiş iki yöntemin tepkileri CPU üzerinde karşılaştırıldı. Sonuç derlenmiş tek program değildir. [Okuyucu](neutral39.py) · [Veri](evidence/neutral39.json)

Her RGB8 koduna aynı k tam sayısını eklemek R−G ve B−G farkını aynen bırakır. Düzeltmeyi üç kanal için ortak izin verilen kutuya kırp. Heddle ve Tiller kodları arasındaki değişim d ise kendi görüntüsünde en küçük kareler çözümü en yakın tam sayıya yuvarlanmış (dR+dG+dB)/3'tür. Diğer üç kural kanal ortancası, en büyük ve en küçük isteğin orta noktası, yalnız aynı işaretli üç isteğin ortak kısmıdır. Bunlar yalnız eşli çıktı tanısı. Aday veya çalışma anında iki ayrı programı birleştirme yöntemi olarak kullanılamaz.

## 46.752 koyu ve aynı girdi renkli fren adımı

| Hesap | Enerji (kod²) | V3 sabitken sıçrama | Heddle'dan daha kötü / iyi |
|---|---:|---:|---:|
| V3 | 219.380 | 0 | 15.289 / 20.229 |
| Heddle | 228.419 | 1.837 | 0 / 0 |
| Tiller | 158.461 | 3.785 | 1.254 / 10.914 |
| En küçük kareler | 221.181 | 1.837 | 1.211 / 3.164 |
| Ortanca | 225.149 | 1.837 | 422 / 1.174 |
| Uçların ortası | 230.393 | 1.837 | 1.661 / 1.877 |
| Ortak kısım | 227.918 | 1.837 | 9 / 136 |

Koyu yüzeyde en küçük kareler hesabı Heddle'a karşı 7.238 kod² kazanıyor ama V3'ün 1.801 kod² üzerinde. Bütün 75.416 fren adımında 391.257 → 384.019. Sıçrama sayısı dört satırda da matematik gereği değişemez. Bu özelliği korumak yalnız yeni renk hatası getirmez, eskisini temizleyemez.

## Erişilemeyen alt sınırı ayır

Olay ile temiz eşin ardışık artık değişimi u olsun. Renk sabitken her adımı tek başına en iyi duruma getiren k, −toplam(u)/3 değerine en yakın tam sayıdır. RGB kutusu, önceki ve sonraki kare ile ortak uçlar, geleceğin ve temiz eşin bilinmemesi bu alt sınırda ihmal edildi. Böylece koyu enerjide 144.495 bulunuyor. Bu sayıya ulaşılacağı söylenemez. V3'ün altına inmenin cebirsel olarak dışlanmadığını gösterir. Öncelik aynı programdaki doğrudan merkez ve yüzey gözlemlerinde parlaklık yönünün daha güvenilir tahminidir.

```sh
source /workspace/scratch/env.sh
python3 -B -m unittest test_neutral39
python3 -B neutral39.py
```
