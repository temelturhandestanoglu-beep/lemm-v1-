# Çapraz çizgi ile iki komşunun eşzamanlı etkisi

```bash
python3 -B oblique.py --candidate axis.py --out evidence/oblique.json
```

Betik eksen klasörünün dışında çalıştırılıyorsa `--root` ile arastirma/sade-v4 dizinini belirt. Aday verilmezse yalnız V3 çalışır. NumPy yeterli.

Koyu dokunun yanında iki piksellik çapraz çizgi ilerliyor. Çizgi ölçülen altı noktanın üzerinden hiç geçmiyor. Her noktada önce bir komşu, sonra birbirine dik iki komşu, sonra yine tek komşu doluyor. Diğer on karede doğrudan temas yok. Her karede temas sayısı ve ölçülen noktaların değişmediği denetleniyor.

RGB (132, 13, 17) ile (19, 37, 112) renklerinin 0,2126 R + 0,7152 G + 0,0722 B hesabında ortak parlaklığı 38,5882 kod. İki vekil model, iki başlangıç fazı, iki çapraz eğim, iki hareket yönü, iç bölge ve kenar, normal ve yalıtılmış akışlar toplam 64 durum oluşturuyor. `--smoke` ilk modelin ilk başlangıç fazındaki 16 durumu çalıştırıyor.

Normal akışta ara işlemler ve geçmiş çizgiye doğal olarak tepki veriyor. Yalıtılmış akışta çizginin yolu dışında kalan bütün ara değerler ve geçmiş boş duvardaki değerlerle aynı tutuluyor. İki renkli koşu arasındaki R−G ve B−G farklarının kareler arasındaki değişimi ölçülüyor. `fp16_rgb8 → hue → step`, durum başına RMS adımlarının ortalaması. `new_over1`, V3’te iki renk ekseni de sabitken adayın en az bir eksende bir kodu aştığı geçiş sayısı. Tam testte her grup için 16 durum × 6 nokta × 12 adım = 1.152 geçiş var. Bu CPU deneyi gerçek oyundaki görünür titremeyi veya performansı ölçmüyor.
