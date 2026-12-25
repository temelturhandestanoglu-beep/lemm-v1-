# hayalet_veri.py, AD=list(B) öncesi. Tohum sözlüğüne 'y2':251220 eklenir.
# Yalnız kaynak resimler. https://www.supertuxkart.net/assets/gallery/ altındaki dosyalar.
if KUME == 'y2':
    from kaynak import src, img
    from hashlib import sha256
    for ad2, dosya2, ozet2 in [
        ('kule', 'STKEvolution_1.jpg', '3d6cae71454d5fb00eae677fa8f30c378d2bc667c8aa5e4129c9c3512c08015e'),
        ('viraj', 'STK1.3_3.jpg', '838720315ee0b83f455f41552f06b9a7f9397ccb477b5fd584debea03e66ad0b'),
        ('arena', 'SuperTuxKart_1.5_1.jpg', '4bcee0c28a08e55f962c57332b0f81d24599915b705fd6489fd67d81cc437415'),
        ('izgara', 'STKEvolution_3.jpg', 'cf012e19e416be4790d270f388d43ec0369ffd5357d4a82f4b35cec66fb0f572')]:
        p2 = img / dosya2
        if not p2.is_file():
            p2 = img.parents[1] / 'scenes-219' / 'img' / dosya2
        if sha256(p2.read_bytes()).hexdigest() != ozet2:
            raise ValueError(dosya2)
        src[ad2] = p2
    B = {
        'y2-kule': buyuk('kule', 4410),                 # Freytra Peak, karlı çatı ve elektrik hattı
        'y2-viraj': buyuk('viraj', 4650)[465:],        # Candela City, gece, taş yol ve bina
        'y2-arena': buyuk('arena', 3840)[435:],        # XR-4R3N4, kızıl saha, çizgiler ve tribün
        'y2-kil': duvar(127, (1.09,.97,.88), 3.3,.60,0.),
        'y2-grafit': duvar(77, (.96,1.,1.07), 4.2,.72,0.),
        'y2-pus': sis(179,114, (1.04,.99,.92), 25),
        'y2-keten': kumas(166, (1.06,1.,.87), 28),     # Pozitif kontrol, açık keten ve koyu kask
        'y2-izgara': buyuk('izgara', 3620)[510:]}      # New Fort Magma, ızgara ve aydınlık lav
    T = dict(zip(B, [('satranc',.54), ('kar',.76), ('kemer',.65), ('motor',.58),
                     ('araba2',.88), ('gemi',.57), ('helmet',.43), ('mermer',.66)]))
    X = [[0,3,6,8,10,6,1,-5,-9,-8,-4,1],
         [0,-3,-6,-8,-6,-2,4,9,10,6,2,-2],
         [0,0,2,4,6,4,0,-3,-6,-5,-1,2],
         [0,0,1,0,1,1,0,-1,0,-1,0,0],
         [0,1,2,3,1,0,-2,-3,-2,0,2,1],
         [0,-6,-13,-18,-20,-15,-7,4,15,20,14,6],
         [0,1,2,3,2,1,0,-2,-3,-2,0,1],
         [0,4,9,15,19,12,3,-8,-17,-18,-10,-3]]
    YOL = {a: [(q,0) for q in u] for a,u in zip(B,X)}
    FY = dict(zip(B, [
        [0,5,11,14,13,7,1,-9,-16,-15,-8,-1],
        [0,-8,-14,-17,-12,-5,5,13,18,16,7,-2],
        [0,9,15,18,12,2,-9,-15,-17,-10,-3,6],
        [0,-6,-12,-16,-14,-7,3,10,17,13,5,-4],
        [0,6,12,15,9,1,-8,-14,-13,-5,6,12],
        [0,4,8,10,7,2,-4,-9,-12,-8,-2,4],
        [0,7,14,19,21,13,2,-11,-19,-22,-15,-6],
        [0,-4,-9,-12,-9,-4,3,8,13,12,5,-3]]))
