# Devam

İlk çalışır zincir 20261231T095524Z-pilot-318fc18c, temiz kopya 20261231T095552Z-clean-b0918ea1. Tekrar için LNR dizininde `python lnr.py pilot`. Ana A1 modeli model/A1.lnm, eğitim 20261231T095318Z-A1full-6b8f322f. Sonraki ayrım, açılan bölgede düz geçmiş karışımı ile geometrik ret arasındaki fark.

Geliştirme 20261231T095727Z-dev-d9846bcf, seçim A1. Geçmişte iz baskın. `python lnr.py pilot` çalışır. Sonraki kontrol, CPU ve Vulkan aynı ağırlıkla 120 kare sayısal karşılaştırma ve boyut ölçeklemesi.

Vulkan aşaması, 20261231T095746Z-parityA1-419d7681, 20261231T095752Z-parityA2-9ba0731d ve 20261231T095755Z-parityA4-38fa5c92. Yazılım FP32/FP16 sınır içinde. Sonraki adım kilit ve kör değerlendirme. RX 9070 XT ve R yok.

Kilitleme. 20261231T100354Z-evaluate-1dd94c58, önceki 18 kolun tüm sahne değerleri değişmedi. 20 yolun ham dökümü evidence/dev-final içinde. Seçim A1, model ve kod özeti evidence/exam-lock.json. Sınav açılışı için `python lnr.py evaluate --split exam`.
