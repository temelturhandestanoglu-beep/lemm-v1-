# Q32 geliştirme denemesi

Tek değişken G32'nin doğrusal RGB eğitiminde X ve tahminin sRGB8 kodlaması üzerinden geçirilmesi. Yuvarlama türevi bir, doygunluk dışı türev sıfır. Kırpma kaybı doğrusal kırpılmamış tahminde. T değişmez. 391 tohumu, 400 adım, 4×24², Adam 0,001, aynı örnek sırası ve G32 izdüşümü. Yalnız Light32 eğitim ve geliştirme. sRGB8 MAE iyileşmesi sekiz ailenin 2027 ile 4.000 eşli örneğinde %95 alt sınırda 0,0001 ve tekrar farkını aşmalı. Aile ve alt grup koruma kaybı en çok 0,001. FP32 ayrı, P1 ve gri koruması ayrıca aranır. Başarısızsa deneme tekrarlanmaz.
