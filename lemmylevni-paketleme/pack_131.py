#!/usr/bin/env python3
"""Lemmylevni-1.3.1 from Test4: OptiScaler.dll built from 1.1 source (1bdf5656) + kaynak-yamalari/lemmylevni-1.3.1-kaynak.patch."""
import hashlib, json, subprocess, sys, shutil
from pathlib import Path
PK = Path("/home/claude/kaynak11/pk"); SRC = PK/"Lemmylevni-1.2-YeniAg-Test4"; DST = PK/"Lemmylevni-1.3.1"
S = Path("/tmp/claude-0/-home-claude/42861130-ea4f-5890-9f5a-15201ee58d82/scratchpad")
DLL = S/"gh13/OptiScaler.dll"; PATCH = S/"lemmylevni-1.3.1-kaynak.patch"
RUN = sys.argv[1]; REV = sys.argv[2]
OLD = "226b9551bc169d8a180cf42d2ffa19686b3b8b2c59937dde4f43e639de7afc6f"
sys.path.insert(0, str(S/"u8port")); from exph import exports_sha256
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(rel, data):
    p = DST/rel
    if p.exists(): p.unlink()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
def pj(rel, o): put(rel, json.dumps(o, indent=2, ensure_ascii=False)+"\n")
if DST.exists(): shutil.rmtree(DST)
subprocess.run(["cp","-al",str(SRC),str(DST)], check=True)
assert exports_sha256(DLL) == exports_sha256(SRC/"opennr/OptiScaler.dll")
new, nb = sha(DLL), DLL.stat().st_size
put("opennr/OptiScaler.dll", DLL.read_bytes())
# source patches: one OptiScaler/x86 patch from pristine 1.1 replaces the 1.2 and 1.3 patches
for old in ("kaynak-yamalari/lemmylevni-1.2-kaynak.patch", "kaynak-yamalari/lemmylevni-1.3-derinlik-kaynak.patch"):
    (DST/old).unlink()
put("kaynak-yamalari/lemmylevni-1.3.1-kaynak.patch", PATCH.read_bytes())
hits = 0
def walk(o):
    global hits
    if isinstance(o, dict):
        if o.get("sha256") == OLD: o["sha256"], o["bytes"] = new, nb; hits += 1
        if o.get("host_sha256") == OLD: o["host_sha256"] = new; hits += 1
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
comp = json.loads((SRC/"installer/components.json").read_text(encoding="utf-8")); walk(comp); assert hits == 1, hits
pj("installer/components.json", comp)
x86map = {}
hits = 0
info = json.loads((SRC/"BUILD-INFO.json").read_text(encoding="utf-8")); walk(info); assert hits == 1, hits
info["source_patches"] = [p for p in info["source_patches"]
                          if p["path"] not in ("kaynak-yamalari/lemmylevni-1.2-kaynak.patch",
                                               "kaynak-yamalari/lemmylevni-1.3-derinlik-kaynak.patch")]
info["source_patches"].insert(0, {"path": "kaynak-yamalari/lemmylevni-1.3.1-kaynak.patch", "sha256": sha(PATCH)})
# Lemmylevni 1.3.1: the 32-bit transport rebuilt from this source (tools/dx9-x86/build-dxgi-depth-mingw.sh): the D3D9
# proxy with its scene depth, the DXGI proxy (bridge.h) and the host (packed depth).
X86 = S/"x86out"
for name in ("d3d9.dll", "dxgi.dll", "OptiScalerDx9Host.exe"):
    old_sha, new_sha = sha(SRC/"opennr/x86"/name), sha(X86/name)
    nbytes = (X86/name).stat().st_size
    assert exports_sha256(X86/name) == exports_sha256(SRC/"opennr/x86"/name), name
    put("opennr/x86/"+name, (X86/name).read_bytes())
    x86map[old_sha] = (new_sha, nbytes)
def walk86(o):
    if isinstance(o, dict):
        if o.get("sha256") in x86map:
            o["sha256"], o["bytes"] = x86map[o["sha256"]]
            if "inherited_pinned_binary" in o:
                o["inherited_pinned_binary"] = False
                o["source_revision"] = "1bdf5656d5c6dd0ce84dbc6f40d20b312a74d358"
        for v in o.values(): walk86(v)
    elif isinstance(o, list):
        for v in o: walk86(v)
walk86(comp); pj("installer/components.json", comp)
walk86(info)
lay = (SRC/"installer/h024/layout.ps1").read_bytes().decode("utf-8")
for old_sha, (new_sha, _) in x86map.items():
    if old_sha in lay:
        assert lay.count(old_sha) == 1
        lay = lay.replace(old_sha, new_sha)
put("installer/h024/layout.ps1", lay.encode("utf-8"))
info["scene_depth_bridge"]["proxy"] = ["opennr/x86/dxgi.dll", "opennr/x86/d3d9.dll"]
info["optiscaler_build"] = {
    "version": "1.0-lemmylevni (%s)" % REV[:12],
    "base_source": "Lemmylevni-1.1-Tam-Kaynak, source_revision 1bdf5656d5c6dd0ce84dbc6f40d20b312a74d358",
    "patch": "kaynak-yamalari/lemmylevni-1.3.1-kaynak.patch (1.2 davranışı, 1.3 derinlik, köprü onarımları, 1.3.1 64 bit D3D11, D3D12 ve D3D9 sahne derinliği)",
    "x86_toolchain": "xpack mingw-w64 gcc 13.2.0, tools/dx9-x86/build-dxgi-depth-mingw.sh (d3d9.dll, dxgi.dll, OptiScalerDx9Host.exe)",
    "toolchain": "clang 20.1.2 + xwin 0.10.0 (VS 17.14.44 manifesti), packaging/h025/rebuild/build-optiscaler-cross.py",
    "ci_run": RUN, "exports_sha256_unchanged": True}
# 1.3 was tried on Windows (Black Ops II); 1.3.1's scene depth paths are not yet.
info["scene_depth_bridge"]["windows_gpu_verified"] = False
info["windows_gpu_verified"] = False
info["test_stage"] = "1.3.1: 64 bit D3D11, yerel D3D12 ve D3D9 sahne derinliği Windows'ta denenecek"
pj("BUILD-INFO.json", info); pj("installer/h024/payload.json", info)
tr = (SRC/"installer/tr-TR.json").read_text(encoding="utf-8"); assert tr.count("Lemmylevni 1.2") == 6
put("installer/tr-TR.json", tr.replace("Lemmylevni 1.2", "Lemmylevni 1.3.1"))
ku = (SRC/"KULLANIM.md").read_text(encoding="utf-8"); assert ku.startswith("# Lemmylevni 1.2 kullanım kılavuzu")
put("KULLANIM.md", ku.replace("# Lemmylevni 1.2 kullanım kılavuzu", "# Lemmylevni 1.3.1 kullanım kılavuzu", 1))
# Lemmylevni 1.3 defaults: [Network] Optimized = 1 in the template, and once in an existing dlssnr-amd.ini (installer)
ini = (SRC/"opennr/dlssnr-amd.ini").read_text(encoding="utf-8")
old_ini = ("; 1: eski model (CC_SILVER_AARDWOLD) mochi 0.0.8.3'ün hızlandırılmış hâliyle çalışır\n"
           "; (CC_SILVER_AARDWOLD_OPTIMIZED). int4 mixed'e dokunmaz. Oyunda Ctrl+F11 da açar.\nOptimized = 0\n")
assert ini.endswith(old_ini) and ini.count(old_ini) == 1
put("opennr/dlssnr-amd.ini", ini.replace(old_ini,
    "; 1 (varsayılan): eski model (CC_SILVER_AARDWOLD) mochi 0.0.8.3'ün hızlandırılmış hâliyle çalışır\n"
    "; (CC_SILVER_AARDWOLD_OPTIMIZED). 0: düz CC_SILVER_AARDWOLD. int4 mixed'e dokunmaz. Ctrl+F11 de değiştirir.\n"
    "; Optimized varsayilani: 1 (Lemmylevni 1.3)\nOptimized = 1\n"))
tx = (SRC/"installer/h024/transaction.ps1").read_bytes().decode("utf-8")
assert tx.startswith("\ufeff") and "\r" not in tx
fa = "function H024-LegacyRoots($Game,$ExeName){\n"
ca = ("    foreach($name in @('OptiScaler.ini','dlssnr-amd.ini')){if(-not(Test-Path -LiteralPath (Join-Path $runtime $name)))"
      "{Modern-Copy (Join-Path $Package ('opennr/'+$name)) (Join-Path $runtime $name)}}\n")
assert tx.count(fa) == 1 and tx.count(ca) == 1
tx = tx.replace(fa, (S/"optdef/func.ps1").read_text(encoding="utf-8") + fa)
tx = tx.replace(ca, ca + "    H024-OptimizedDefault $runtime\n")
put("installer/h024/transaction.ps1", tx.encode("utf-8"))
oku = (SRC/"OKU-BENI.md").read_text(encoding="utf-8")
note = (
"# Lemmylevni 1.3.1\n\n"
"**Gerçek sahne derinliği: 64 bit D3D11, yerel D3D12 ve D3D9 oyunlar**\n"
"- XeMFG \"son görüntü\" yolunda (oyunun upscaler'ı yok, Opti girişi) şimdiye kadar sentetik derinlik alıyordu.\n"
"  Artık oyunun kendi derinliğini alıyor: XeFG karakter kenarında önü ve arkayı ayırabiliyor, F5 hareket tahmini\n"
"  derinliğe bakarak önde duran nesnenin hareketini arkasındaki zemine sürüklemiyor. Hedef: karakter etrafındaki\n"
"  ghosting ve bozulmalar (özellikle 3X ve üstü).\n"
"- 64 bit D3D11 (ör. Call of Duty 3 Recomp): BO2'deki seçim. Ekran boyutunda en çok çizim alan derinlik tamponu\n"
"  izlenir, Present'te ve silah/HUD için yeniden temizlenmeden önce kopyalanır. Ters Z temizleme değerinden sezilir.\n"
"- Yerel D3D12 (ör. Space Marine Master Crafted Edition): oyunun komut listelerinden. Ekran boyutunda bir derinlik\n"
"  dokusu çizimlerden sonra DEPTH_WRITE'tan çıktığı anda, durumunun kesin bilindiği yerde kopyalanır. Ters Z,\n"
"  derinliklerin yarıdan büyük/küçük oranından sezilir (ilk ~1 saniye derinlik verilmez).\n"
"- D3D9 (32 bit oyunlar köprüyle, 64 bit oyunlar OptiScaler içinde): ekran boyutlu, MSAA'sız derinlik tamponu\n"
"  okunabilen INTZ dokusuna çevrilir (otomatik olan ve oyunun yarattıkları); en çok çizim alan izlenir, Present'te ve\n"
"  yeniden temizlenmeden önce okunur, paylaşılan bir dokuyla köprüye/D3D12'ye geçer. Kapatma: 32 bit\n"
"  `OptiScaler64\\OptiScaler.ini` `[Dx9X86] Depth=false`, 64 bit `[DlssNr] SceneDepth=false`. INTZ desteklemeyen\n"
"  ekran kartında, MSAA açıkken ya da paylaşılan doku yaratılamazsa D3D9 derinliği yok (log'da yazar).\n"
"- Derinliğini bu yollarla vermeyen oyunda (enhanced barriers, hep yazılabilir derinlik, ertelenmiş D3D11\n"
"  bağlamları) eskisi gibi sentetik derinlik kullanılır. Kapatma: `OptiScaler.ini` `[DlssNr] SceneDepth=false`.\n"
"- OptiScaler.log'da: `Scene depth` satırları; çalışınca \"frames carry the game's depth\" ve \"F5 motion, real\n"
"  depth\". 32 bit D3D9'da `dx9-x86.log` / `dx9-host.log`: \"depth (D3D9)\" ve \"scene depth ... (packed)\".\n\n"
"**D3D9 oyunlarda da 1.3'ün bütün değişiklikleri**\n"
"- XeMFG'nin güvenilirliği düşük karelerde kopmaması (32 bit D3D9 köprüsü D3D11 yolundan, 64 bit D3D9 köprüsü kendi\n"
"  yolundan), Optimized varsayılanı, FPS overlay'de \"Oyun FPS\" (64 bit D3D9 köprüsüne de eklendi).\n"
"- XeMFG otomatik çarpanı D3D9'da da 2X (1.3'te 64 bit D3D9 köprüsünde 3X kalmıştı: XeFG orada eskiden tek ara karede\n"
"  kareleri kötü diziyordu; testte bakılacak). Menüden 3X/4X seçilebilir.\n\n"
"# Lemmylevni 1.3\n\n"
"1.2'nin üstüne gelenler (Yeni Ağ test 1-8'in sonucu). Black Ops II'de (32 bit DX11, RX 9070 XT) denendi.\n\n"
"**1. OptiScaler.dll artık kaynaktan derleniyor**\n"
"- 1.2'deki OptiScaler.dll, kaynağı olmayan bir derlemeye (9ddeaaef) yapılmış ikili yamaydı. 1.3'teki, Lemmylevni 1.1\n"
"  tam kaynağından (1bdf5656) `kaynak-yamalari/lemmylevni-1.3-kaynak.patch` uygulanarak derlendi\n"
"  (clang 20 + MSVC CRT/SDK, 1.1'in kendi sabit derleme tarifi). Dışa aktarım tablosu 1.2 ile aynı.\n"
"- 1.1 kaynağının köprü host'undaki hataları düzeltildi:\n"
"  - Menü katmanı her karede kare üretimi rehberlerini sıfırlatıyordu: F5 hareket akışı her karede yeniden\n"
"    kuruluyor, oyun ~15 fps'e düşüyor, XeMFG hiç açılmıyordu.\n"
"  - Güvenlik kontrolünden geçmeyen her karede (sahne kesmesi, düşük güven) XeMFG kapatılıp açılıyordu\n"
"    (saniyede 3-4 kez). 1.2'deki gibi artık açık kalıyor ve son geçerli rehberlerle, geçmişi sıfırlamadan\n"
"    devam ediyor. Bu düzeltme bütün \"son görüntü\" yollarında: D3D11 (32 bit köprü, 64 bit), yerel D3D12\n"
"    (ör. Space Marine Master Crafted Edition'daki kopma), D3D9 köprüsü, Vulkan ve OpenGL.\n"
"  - FPS overlay, D3D11 oyunlarda (32 bit köprü ve 64 bit D3D11) oyunun kare hızını gösteriyor: \"Oyun FPS\",\n"
"    XeMFG açıkken \"Çıkış FPS\".\n\n"
"**2. 32 bit DX11 oyunlarda gerçek derinlik**\n"
"- `opennr\\x86\\dxgi.dll` oyunun sahne derinliğini (MSAA'lı olanı da) host'a taşıyor; OptiScaler onu XeFG'nin\n"
"  rehberlerine ve F5 hareket tahminine veriyor (OptiScaler.log: \"real depth\"). Önceki sürümlerde XeFG'ye\n"
"  her yerde aynı (0,5) derinlik gidiyordu.\n"
"- Menü ve yüklemelerde derinlik kaybolunca son gerçek derinlik tutuluyor (\"held depth\"); XeMFG kesilmiyor.\n"
"- Oyunun koduna dokunulmaz; BO2'de çizim çağrıları görünmediği için ekran boyutunda en çok bağlanan derinlik\n"
"  tamponu seçilir. Ters Z sezilemiyor, standart Z varsayılıyor. Kapatma: `OptiScaler64\\OptiScaler.ini`\n"
"  `[DxgiX86] Depth=false`.\n\n"
"**3. mochi tarafı (Yeni Ağ test 1-3'ten)**\n"
"- CC_SILVER_AARDWOLD_OPTIMIZED (mochi 0.0.8.3, Quality): `dlssnr-amd.ini` `[Network] Optimized = 1` ya da\n"
"  Ctrl+F11'in dördüncü adımı. INT4 Mixed ayrı seçenek olarak duruyor.\n"
"- Türkçe (ASCII dışı) harfli oyun klasörlerinde ACO artık kapanmıyor.\n"
"- Kurucunun INT4 adımı başarısız olursa kurulum durmuyor (`int4-hazirlama.log`).\n\n"
"**4. Varsayılanlar**\n"
"- XeMFG otomatik çarpanı 2X (önceden 3X). Menüden (Insert) 3X/4X seçilebilir. D3D9 oyunlarda otomatik 3X\n"
"  kalıyor: XeFG orada tek ara karede kareleri kötü diziyor (1080p'de kare başına ~50 ms, iki ara karede 18 ms).\n"
"- `dlssnr-amd.ini` `[Network] Optimized = 1`: eski model seçilince hızlandırılmış hâli\n"
"  (CC_SILVER_AARDWOLD_OPTIMIZED) çalışır. Kurulum, önceki paketten kalan `dlssnr-amd.ini`'de bunu bir kez 1 yapar;\n"
"  sonradan 0 yapılırsa yeniden kurulumda dokunmaz. Ctrl+F11 küçük modellere geçerken 0 yazar.\n\n"
"**Bilinen durum**\n"
"- XeMFG + büyük model (CC_SILVER_AARDWOLD) ağır oyunlarda GPU'ya sığmayabilir. V-Sync/senkron açıkken base fps o zaman\n"
"  basamaklı düşer (ör. Call of Duty 3 Recomp'ta 2x ile base 60 yerine 40). Küçük model ya da Optimized ile, ya da\n"
"  FreeSync açık + V-Sync kapalı denenebilir.\n\n"
"Kaynak yamaları `kaynak-yamalari/` altında: `lemmylevni-1.3.1-kaynak.patch` (OptiScaler + 32 bit köprü, 1.1\n"
"tam kaynağına doğrudan uygulanır), `lemmylevni-mochi-0083.patch` (Mochizuki runtime).\n\n"
"Aşağıdakiler 1.3'e giden test notlarıdır.\n\n---\n\n")
od = "- Düz CC_SILVER_AARDWOLD için `Optimized = 0` (varsayılan), ya da Ctrl+F11'de bir önceki adım."
assert oku.count(od) == 1
oku = oku.replace(od, "- Düz CC_SILVER_AARDWOLD için `Optimized = 0`, ya da Ctrl+F11'de bir önceki adım.")
put("OKU-BENI.md", note + oku)
rows = []
for p in sorted(DST.rglob("*")):
    if p.is_file():
        rel = p.relative_to(DST).as_posix()
        if rel != "installer/critical-files.txt": rows.append((rel, sha(p)))
rows.sort(key=lambda r: r[0].encode("utf-8"))
put("installer/critical-files.txt", "".join(f"{h}\t{r}\n" for r, h in rows))
print("ok", new, len(rows))
