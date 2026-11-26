# Daniel NR kayıt hatasını okuma

1.02'de hata iletisi giriş sırasını, kaynak neslini, listeyi, kuyruğu, renk kaynağını ve kayıt aşamasını taşır. Renk dokusu için boyut, biçim, bayrak, örnek sayısı ve bildirilen giriş durumu ayrıca gösterilir. Render alanı fiziksel doku boyutundan küçük olabilir.

| Günlük alanı | Anlamı |
| --- | --- |
| dispatch=çağrılmadı | Hata dispatch öncesinde oluştu. Sayısal dispatch sonucu yoktur. |
| dispatch=girildi | Taşıyıcı çağrısına girildi ve normal dönüş gözlenmedi. |
| dispatch=döndü | API sonucu çağrıdan dönen değerdir. Bind, gözlem veya D3D12 işlemlerinin kendi kodları ayrı belirtilir. |
| listeAtılmalı=true | Yarım kalmış sahipli komut listesi gönderilmez. Güncel kaynak görüntüsü korunur. |

Kabul edilmiş bir public kopya, modelin fiziksel GPU'da kaç geçiş çalıştırdığını veya monitörde hangi görüntünün gösterildiğini ölçmez.
