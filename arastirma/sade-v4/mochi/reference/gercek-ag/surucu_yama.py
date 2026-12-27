"""Mesa lavapipe (LLVM 20.1) surucusunun OZEL KOPYASINI 32 seritli alt gruplara acar. Sistem surucusune dokunmaz.
Kullanim: python3 surucu_yama.py ASIL.so CIKTI.so
Neden: RDNA2 golgelendiricileri 32'lik alt grup ister; lavapipe 32 bildirir ama hesap govdesini 16 seritle kurar.
Yamalar: 16 serit siniri (hesap govdesi, goruntu ve ornekleme islevleri) + tek mip'li dokularda skaler seviye yolu."""
import sys,hashlib
ASIL="dee3b2f283b53a609bd52d0b198e9077ff27127d958511ecd7eb6b8407b1feed"; YAMALI="c61eafcd962b58bcd790ad9be71f8520aaaff420cb5018bf768e6f0b3875e445"
Y=[(0x250bda,"020000b810","040000b820"),
   (0x250e7d,"020000b810","040000b820"),
   (0x250fb7,"020000b810","040000b820"),
   (0x2762a1,"03","00"),
   (0x2762b0,"03","00"),
   (0x276593,"66410f6ecc660f70c1e0660fd68580f3ffff","e95d2e000090909090909090909090909090"),
   (0x2775bf,"66410f6ed4660f70c2e0660fd68580f3ffff","e9311e000090909090909090909090909090"),
   (0x2786a7,"0f84","90e9"),
   (0x3ff2b1,"10","20"),
   (0x3ff315,"02","04"),
   (0x40a402,"10","20"),
   (0x40a437,"02","04"),
   (0x4191e3,"020000b810","040000b820"),
   (0x41980f,"020000b810","040000b820"),
   (0x419fc3,"020000b810","040000b820")]
b=bytearray(open(sys.argv[1],'rb').read())
assert hashlib.sha256(b).hexdigest()==ASIL,'bu surucu surumu icin yazilmadi'
for o,e,n in Y:
    e,n=bytes.fromhex(e),bytes.fromhex(n); assert b[o:o+len(e)]==e,hex(o); b[o:o+len(e)]=n
assert hashlib.sha256(b).hexdigest()==YAMALI; open(sys.argv[2],'wb').write(b); print('tamam',len(Y),'yama')
