# Üçüncü tur

İlk iki grupta genel N3 kazancını band ve leanfix korudu. İkisi de en az Standard stilinin koyu piksellerinde hibritin üstüne çıktı. Düz koyu duvar üzerinde küçük bir renk farkının komşuluktan büyümesini önlemek için üçüncü turda parlaklık ve kanal aralığını yalnız güncel merkezden al. Gölgeyi kapatırken son katkının tümünü kapat. Ek görüntü okuması, geçmiş saklama ve yeni ağ çağrısı ekleme.

- calm için düşük doygunlukta düzeltmeyi kapat. Açık bölgede daha önceki lean katsayılarını kullan. Koyuda Weave ayrıntısını koru.
- bound için calm hesaplamasından önce dört komşunun B katkı farkını ±2 kodla sınırla.
- balance için koyu yüzeyde RGB ortalamasına ve ondan ayrılan renk bileşenine ayrı ağırlık ver.

Katsayılar ve eşikler daha önce görülen tek karenin 32 bölgesiyle araştırıldı. Bu bir bağımsız doğrulama sayılmaz. Durağan ve hareketli karanlık, renk salınımı, yanlış B, ani ışık ve kesirli harekette ayrı sayım yapılacak. Asıl ölçütler PLAN.md ile aynı.
