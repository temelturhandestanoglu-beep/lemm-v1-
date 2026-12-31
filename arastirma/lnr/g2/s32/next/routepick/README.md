# Taa üzerinde iki uzmanın ayrı etkisi

Açık iki oturum grubunda Easy ve Fence için üçer gözlem var. Altı eski G32 ile altı yeni R17 karesinin X özetleri farklı. Her satır aynı grup içinde aynı X, aynı HUD öncesi hedef ve aynı RGB değerlendirmesini kullanır. İlk üç sütun eski gruba, son üç sütun yeni gruba aittir. Normal kapı 72 kararın hepsinde tam 1 olduğu için direct sütunu normal modelin de hatasıdır.

| Model | direct | film | Azalma | direct | film | Azalma |
|---|---:|---:|---:|---:|---:|---:|
| R17 | 0,030680 | 0,007315 | %95,45 | 0,032808 | 0,008050 | %95,08 |
| R25 | 0,022725 | 0,006884 | %95,86 | 0,025170 | 0,007624 | %95,35 |
| R27 | 0,030680 | 0,007315 | %95,45 | 0,032808 | 0,008050 | %95,08 |
| R28 | 0,030680 | 0,007318 | %95,43 | 0,032808 | 0,008004 | %95,26 |
| R29 | 0,030680 | 0,009053 | %88,34 | 0,032808 | 0,009884 | %88,04 |
| R30 | 0,030680 | 0,009316 | %87,27 | 0,032808 | 0,010088 | %87,25 |

| Kontrol | Eski MAE | Yeni MAE |
|---|---:|---:|
| X | 0,006200 | 0,006768 |
| F | 0,005937 | 0,006551 |
| G32 | 0,008281 | 0,008859 |
| S32 | 0,031490 | 0,032234 |

Azalma, (normal MAE − film MAE) / (normal MAE − X MAE). Payda pozitifken raporlanır. Modeli veya X'i değiştirmeden kapıyı 0'a sabitlemenin farkını ölçer. Payda normal hatanın yalnızca X'i geçen kısmıdır. İki bölüm eşit ağırlıktadır. Film yolunda bile R25 her gözlemde X'in gerisindedir. X'e göre fazlalık 0,000558 ile 0,001377 arasında. R17, R27–30 doğrudan uzmanın ağırlıklarını paylaşır. Bu karelerde R25'in doğal çıkışındaki farkı ölçerden çok doğrudan uzmanın değişmesi açıklıyor. R25 film yolunu canlıda sabitlemek uygulama tanısına yarayabilir. Sonuçlar yeni bir canlı sürüm veya kabul önerisi içermez.

320×180 X, 640×360 T ve kodlanmış çıktı sRGB8'den doğrusal RGB'ye çevrilir. T doğrusal alanda 2×2 ortalamayla küçültülür. Taa kenar örneklemesinin vekil hedefidir. Fiziksel ışık doğruluğunu belirleyemez. Yalnız iki bölüm var, genelleme aralığı çıkarılmadı. Tüm RGB tekrarları ile ham dosya ve iz özetleri denetlenir. Alfa farkları için Taa kaydının sınırlamaları geçerlidir. Kayıt ham oyun dosyası içermez.

G2 kökünden özel yakalamalarla yeniden ölçüm ve mevcut kayıt testi

```sh
export PYTHONPATH=s32/next:s32:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m routepick.routes .work/routes-new.json.gz
python3 -m unittest routepick.test_routes
```
