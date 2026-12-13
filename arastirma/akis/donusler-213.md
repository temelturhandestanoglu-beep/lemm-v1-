# Dönüşlere göre iz sayısı

[Genel rapora dön](SONUCLAR-213.md)

Sabit dört sahnenin geçişleri birlikte sayıldı. İlk iki adımda kamera −2,75° ve −4,75° döner, üçüncüde durur, dördüncüde +5,25° geri döner. Pano duruşta da hareket eder. Sayılar eşik üstü piksel örnekleridir. En sağ sütun ara karede fark gösteren piksel sayısını ölçmez. Kaynak hareket alanında değiştirilmiş vektörleri sayar. HUD kolu ayrıca vektör yazmadığı için orada çizgi vardır.

### 1440p · F5

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 947 | 130.009 | 82 | 41.069 | — |
| Derinlik | 3.006 | 132.190 | 80 | 42.207 | — |
| Önceki kamera | 954 | 129.887 | 82 | 39.631 | 126.590 |
| Nesne koruması | 942 | 129.991 | 82 | 40.598 | 85.661 |
| Ters doğrulama | 944 | 130.010 | 82 | 41.074 | 47.849 |
| İki koruma | 945 | 130.010 | 82 | 41.076 | 38.347 |
| HUD çevrimdışı | 947 | 130.009 | 82 | 41.069 | — |
| Birlikte + HUD çevrimdışı | 945 | 130.010 | 82 | 41.076 | — |
| XeFG HUD | 947 | 130.009 | 82 | 41.069 | — |
| Birlikte + XeFG HUD | 945 | 130.010 | 82 | 41.076 | — |

### 1440p · FidelityFX

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 4.077 | 146.849 | 484 | 279.450 | — |
| Derinlik | 5.076 | 166.322 | 484 | 279.063 | — |
| Önceki kamera | 4.077 | 146.849 | 484 | 279.450 | 8 |
| Genişletme | 4.113 | 146.905 | 485 | 279.036 | 1.663 |
| Nesne koruması | 4.077 | 146.849 | 484 | 279.450 | 0 |
| Ters doğrulama | 4.077 | 146.849 | 484 | 279.450 | 0 |
| İki koruma | 4.077 | 146.849 | 484 | 279.450 | 0 |
| Genişletme + iki koruma | 4.113 | 146.905 | 485 | 279.036 | 1.663 |
| HUD çevrimdışı | 4.077 | 146.849 | 484 | 279.450 | — |
| Birlikte + HUD çevrimdışı | 4.113 | 146.905 | 485 | 279.036 | — |
| XeFG HUD | 4.077 | 146.849 | 484 | 279.450 | — |
| Birlikte + XeFG HUD | 4.113 | 146.905 | 485 | 279.036 | — |

### 1440p · FFX64 kontrolü

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 4.460 | 73.740 | 49 | 26.833 | — |
| Derinlik | 4.645 | 80.502 | 51 | 27.422 | — |
| Önceki kamera | 4.461 | 74.290 | 49 | 26.445 | 144.917 |
| Genişletme | 4.355 | 74.381 | 49 | 26.937 | 98.299 |
| Nesne koruması | 4.462 | 74.041 | 49 | 26.425 | 70.048 |
| Ters doğrulama | 4.460 | 73.738 | 49 | 26.842 | 61.475 |
| İki koruma | 4.460 | 73.738 | 49 | 26.841 | 36.331 |
| Genişletme + iki koruma | 4.355 | 74.380 | 49 | 26.940 | 133.968 |
| HUD çevrimdışı | 4.460 | 73.740 | 49 | 26.833 | — |
| Birlikte + HUD çevrimdışı | 4.355 | 74.380 | 49 | 26.940 | — |

### 1440p · Geometrik hareket

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 5.635 | 27.560 | 1 | 14.672 | — |
| Derinlik | 0 | 24.334 | 1 | 14.668 | — |

### 4K · F5

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 16.422 | 286.419 | 4.858 | 255.096 | — |
| Derinlik | 28.816 | 300.819 | 6.194 | 228.517 | — |
| Önceki kamera | 16.469 | 286.750 | 4.858 | 254.730 | 579.164 |
| Nesne koruması | 16.440 | 286.733 | 4.858 | 254.578 | 300.149 |
| Ters doğrulama | 16.425 | 286.422 | 4.858 | 255.091 | 227.062 |
| İki koruma | 16.425 | 286.419 | 4.858 | 255.085 | 142.973 |
| HUD çevrimdışı | 16.422 | 286.419 | 4.858 | 255.096 | — |
| Birlikte + HUD çevrimdışı | 16.425 | 286.419 | 4.858 | 255.085 | — |
| XeFG HUD | 16.422 | 286.419 | 4.858 | 255.096 | — |
| Birlikte + XeFG HUD | 16.425 | 286.419 | 4.858 | 255.085 | — |

### 4K · FidelityFX

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 23.705 | 1.045.399 | 2.645 | 1.044.490 | — |
| Derinlik | 32.960 | 1.090.100 | 2.645 | 1.045.363 | — |
| Önceki kamera | 23.705 | 1.045.399 | 2.645 | 1.044.490 | 0 |
| Genişletme | 23.669 | 1.045.215 | 2.658 | 1.044.839 | 1.978 |
| Nesne koruması | 23.705 | 1.045.399 | 2.645 | 1.044.490 | 0 |
| Ters doğrulama | 23.705 | 1.045.399 | 2.645 | 1.044.490 | 0 |
| İki koruma | 23.705 | 1.045.399 | 2.645 | 1.044.490 | 0 |
| Genişletme + iki koruma | 23.669 | 1.045.215 | 2.658 | 1.044.839 | 1.978 |
| HUD çevrimdışı | 23.705 | 1.045.399 | 2.645 | 1.044.490 | — |
| Birlikte + HUD çevrimdışı | 23.669 | 1.045.215 | 2.658 | 1.044.839 | — |
| XeFG HUD | 23.705 | 1.045.399 | 2.645 | 1.044.490 | — |
| Birlikte + XeFG HUD | 23.669 | 1.045.215 | 2.658 | 1.044.839 | — |

### 4K · FFX64 kontrolü

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 8.091 | 239.708 | 160 | 111.573 | — |
| Derinlik | 23.863 | 249.954 | 168 | 111.333 | — |
| Önceki kamera | 8.156 | 239.814 | 160 | 111.699 | 334.924 |
| Genişletme | 7.684 | 239.271 | 142 | 111.435 | 224.760 |
| Nesne koruması | 8.148 | 239.754 | 160 | 111.801 | 131.192 |
| Ters doğrulama | 8.091 | 239.688 | 160 | 111.569 | 106.139 |
| İki koruma | 8.091 | 239.706 | 160 | 111.570 | 59.617 |
| Genişletme + iki koruma | 7.685 | 239.271 | 142 | 111.427 | 283.066 |
| HUD çevrimdışı | 8.091 | 239.708 | 160 | 111.573 | — |
| Birlikte + HUD çevrimdışı | 7.685 | 239.271 | 142 | 111.427 | — |

### 4K · Geometrik hareket

| Yöntem | İlk dönüş | Hızlı dönüş | Duruş | Ters dönüş | Değişen vektör örneği |
|---|---:|---:|---:|---:|---:|
| Ham | 19.917 | 121.242 | 1 | 24.839 | — |
| Derinlik | 235 | 92.643 | 1 | 24.825 | — |
