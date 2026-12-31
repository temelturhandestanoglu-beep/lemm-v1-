# Açık oyun müdahaleleri

Önceden açılan geliştirme bölümleri kullanılacak. Easy, Fence ve Maze için iki koşul ve 18, 34, 52. kareler korunacak. Ardından Atrium ve Climb üzerinde normal iki ışıkla 26–31 arasındaki altı ardışık oyun karesi. Atrium'da mermer ve krom görünüyor. Climb farklı eğimli yükseklikler ve krom içeriyor. İlk ölçüm adaydan bağımsız olarak yerel malzeme adlarına dayalıdır. Bu iki bölüm önceki örnekleme geliştirme grubundan, öğrenme ve yeni sınav dışıdır.

Sabit kamera ve fizik anında modelden önce, aynı ışık ve aynı boyutta üç ek çizim. H ile top gölgesinin doku yolu kapatılır. M ile chrome ve brass önekli malzemelerin örgüleri çizilmez. S ile marble önekli malzemelerin örgüleri çizilmez. Bir RGB8 kanalı bile X'ten farklıysa o müdahalenin etki bölgesidir. Örtüşmeler mümkün. Bunlar malzeme görünürlük vekilleridir. Yansıma ve şeffaflıkta doğrudan yüzey kimliği garantisi yoktur. Sahnedeki her gölgeyi, metali veya taş yüzeyini kapsadıkları varsayılmaz. Ten malzemesi olmadığı için o hücre boş kalır. Bölge desteği 64 pikselden azsa olumlu karar verilemez.

Her müdahale sonunda E ve X yeniden doğrulanır. İki koşulda sırasıyla T ile aynı lamba Taa hedeflerine göre mutlak hata, doku ve renk korunumu, Y ile karar ortalamasına sabitlenmiş ağın farkı ölçülür. Birincil tam kare puanı değişmez. Ardışık tanı, hedefle farkın ekran koordinatında iki kare arasındaki değişimini de verir. Gerçek yüzey izi için bilinen geometri ve bağımsız ikizlerin olduğu field geliştirme dizisi kullanılır.

### Pilot kaybı ve düzeltme

P06 ilk Atrium oturumunda 26–31 aralığındaki kameralardan en az biri kararma denetimini geçemedi. O oturum geçersizdir. İkinci pilotta ve ana ölçümde yalnız iki ek rotada ileri itme kapalı tutulacak, D ile dönüş sürdürülecek. Böylece yavaş çizimde topun erken düşme ve kararma riski azalabilir. Altı oyun karesi ve tüm eşikler aynı kalır. Üç temel rotaya dokunulmaz. İleri itmenin ilk hatanın nedeni olduğu ayrıca kanıtlanmış değildir.

### İkinci pilot kaybı ve ön kontrol

P06 ikinci Atrium denemesinde 26 ile 27 arasında saat 7,924'ten 9,61'e ilerlerken fizik sayacı 79 kaldı. Sonraki sayaçlar 93, 107, 123, 140 idi. Bu dizi de reddedildi. Yalnız ek rotalarda 18. oyun karesinde H, M, S görünürlük tamponları ilk kez sınanacak. Bu üç ön kontrol resmi puanlanmaz ve oyun süresi olarak sunulmaz. 26–31 arasındaki kareler artan fizik sayacıyla birebir ve eksiksiz olmalıdır. Başarısız bir ek ölçüm temel ölçümü yok etmez, ancak tam dizi sonucu veremez.
