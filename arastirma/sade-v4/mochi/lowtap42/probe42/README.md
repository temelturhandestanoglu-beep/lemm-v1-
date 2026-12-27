# Lowtap için 32 şerit denetimi

[Eski ölçüm](../../evidence/wave40b.json) ters sırada shuffle yapan [32 çağrılı çekirdeğe](../../../real/wave32.comp) ait. `ffffffff` değerini işlemci, doğru dönen şeritlerden hesaplıyor. [Aralık kaydı](../../evidence/range40.txt) depolama ve paylaşımlı belleği doğruluyor. İki özgün kaydın iki kopyası da eşleşti. Bu kayıtlarda ballot ölçülmemişti.

[Yeni küçük çekirdek](mask.comp) Lowtap modüllerindeki gibi 64 çağrıyla iki adet 32 şeritli alt grup çalıştırdı. [Çalıştırıcı](mask.c) hesap aşamasında 32 şerit istedi, bildirilen `0x6ff` işlem maskesi gereken `0x19` bitlerinin hepsini içerdi. [İki ayrı işlem](result.json) birebir eşleşti. Koşu başına 260 grup, 520 alt grup, 16.640 şerit ve koşula giren 8.397 şerit doğrulandı. Tepe alt süreç belleği 110.684 KiB.

[Doğrulayıcı](probe.py) dörtlüdeki 16 katılım ve 16 oy durumunu tüm dörtlü konumlarında, ayrıca dört karma desen çiftini denetler. `known_nonempty` her özel, boş olmayan alt grup için tam katılımda ölçülen katılımcı ve oy maskelerini, ardından dal içindeki etkin şerit ve etkin oy maskelerini içerir. Dal içinde seçilen ilk kaynağı ve komşuyu [CPU kuralıyla](../lowtap.py) karşılaştırır. Devre dışı şeritlerin yazmadığı da doğrulanır. Bu deney özellik ve veri alışverişiyle sınırlı. Ağ, sahne ve görüntü kalitesi ölçülmedi.

Bu dizinde ilk komut arşiv kimliklerini aygıt açmadan denetler. İkinci komut tek özel CPU sürücüsü ve geçici önbellekle iki ölçümü tekrarlar. Büyük bellek deneyleri tekrarlanmaz.

```bash
source /workspace/scratch/env.sh
taskset -c 3 nice -n 13 python3 -B probe.py
taskset -c 3 nice -n 13 python3 -B probe.py --run
```
