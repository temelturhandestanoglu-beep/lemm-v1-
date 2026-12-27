# Sade 3,00 · düz ve ters kestirim

**Önceki alan ihlali giderildi. Renk adımı sayısı üç yöntemde de Shuttle'ın üzerinde kaldı.** [Plan](WEFT30-PLAN.md) · [44 geliştirme koşulu](evidence/weft30_review.json) · [Özgün alan denetimi](evidence/weft30stats.json) · [Derleme maliyeti](evidence/weft30cost.json).

İlk sekiz durumda üç yöntem de özgün iki destek koşulunu ve örtücüsüz kontrolü korudu. [Önceki toplu ret](REJECT29.md) değişmedi. Dört gruptaki toplam 487.668 açılma merkezi, altı açık yaş ve iki akışta Weft'in değişiklikleri Warp ve Purl'un ayrık değişimleriyle bayt bayt eşleşti. Bu eşitlik ölçülen Weft çıktısından doğrulandı.

| Yöntem | İz azalması | Dalga azalması | Renk RMS azalması | Kayıp koşul | Yeni renk adımı | Taşma |
|---|---:|---:|---:|---:|---:|---:|
| Shuttle | %74,04 | %34,43 | %46,48 | 0 | 11.303 | 2.993 |
| Weft | %73,39 | %28,46 | %40,32 | 9 | 12.139 | 3.029 |
| Warp | %73,80 | %31,27 | %44,06 | 0 | 12.177 | 3.011 |
| Purl | %73,64 | %33,12 | %42,58 | 1 | 11.783 | 3.011 |

Her oran V3'e göre. Merkez ağırlıklı iz MAE, zamansal RMS ve karşıt renk RMS. Kayıp koşul bu üç hatadan herhangi birinin V3'ten yüksek olması. Renk adımı olaylı V3'te sabit renge karşı bir kodu aşan değişim.

| Grup | Warp değişimi | Purl değişimi | Shuttle → Weft adım sayısı |
|---|---:|---:|---:|
| Duvar ve doku | 3.811 | 526 | 1.172 → 1.498 |
| İki levha | 5.634 | 3.505 | 5.391 → 5.194 |
| Çift saçak | 24.770 | 15.394 | 2.796 → 3.095 |
| Işık | 3.053 | 2.105 | 1.944 → 2.352 |

Değişim birimi Shuttle'a göre en az bir RGB kanalı değişen merkez ve yaş çifti. Örtücüsüz eşte değişen örnek yok. İki yuvanın değişiklikleri aynı anda çakışmasa da aynı zaman aralığının iki ucunu etkileyebiliyor. Çift saçakta tek yönlerin hiçbirinde V3'e karşı ortalama kayıp yokken birlikte ikinci ağın sekiz koşulunda dalga büyüdü. Aynı merkez ve yaşlarda Shuttle'a göre Weft 676 adımı giderip 1.512 ekledi. Warp için 273 ve 1.147, Purl için 369 ve 849.

Gölge 30 Hz ikinci ağda Purl ve Weft ile dalga ve renk RMS artıyor. Üç yöntemde de (229,146) noktasının 8. karesinde 1.522 kod², V3'te 33. En kötü 5×5 bölgede Weft için 7.549, aynı merkezde V3 için 4.999. En yüksek ortalama adım hatalı Weft karesi soğuk saçakta konum kayması ve titreşimle birlikte, 2. karede 1.388 merkezin toplamı 36.601, V3 için 13.781. Bunlar yerel hataların büyüklükleri.

4.736 yeni yazılımsal Vulkan karesi. [Duvar](evidence/weft30_old.json), [iki levha](evidence/weft30_camera.json), [çift saçak](evidence/rb30a_score.json), [ışık](evidence/fener30a_score.json). İlk grupta eski V3 tam kaydı, diğer üç grupta tekrarlanan V3. Aynı üç kaynağın iki derlemesi dört grupta eşleştirildi. Her puan dosyası ham izlerden doğrulandı. İlk değerlendirme komutunun kabuğu dosyayı tamamladıktan sonra 1 kodu döndürdü. Aynı betiğin doğrudan tekrarı 0 ile bitti. Dosya ve günlükler birebir aynı.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_weft30 test_review29
python3 -B review29.py /workspace/scratch weft30
```

Shuttle karşısında yeni bir tercih çıkmadı. Düz yüzeyde aynı kalan gölge hatası ile kenarlardaki yetersiz gözlem ayrı sorunlar. Gerçek NVIDIA kıyası veya fiziksel GPU performansı bu hesapta ölçülmedi.
