"""V3 ve Shuttle dizinlerini salt okunur denetle. Değişim yalnız geçici kopyadadır."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

D = Path(__file__).resolve().parent
OUT = D/"evidence/preflight29.json"
PAIR = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
LIC = "RenoDX-LICENSE.txt"
SRC = "v.comp"
PINS = {
    "evidence/harbor28_methods.json":"a5e9493ff2009176294da96f27f6474f111f194514d8aa95f32f746a8af55625",
    "evidence/shuttle28_record.json":"b7db94701f0842aa1cea610ccacb83f0614a4f64e70cef72be3c0584708e02d4",
    "evidence/shuttle28stats.json":"213c27b4438cb50bca10e6b02f74376c2a2453cf57f0268ec0ebbd3aeea00076",
    "evidence/surface_orchard.json":"3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c",
    "../v3.sha256":"216a48bdbcad78f89dcad4da1b2d7032efd2e791b229acbf45a3e1e48f3e4036",
    "../../../third_party/mochizuki/windows/shaders/renodx/LICENSE":
        "e9e2da3991a48d9c09b710c9ddbf5673275b6d569c976bcffab3111d0c509d51",
}


class Mismatch(ValueError):
    pass


class Pause(Exception):
    pass


def need(condition, msg):
    if not condition:
        raise Mismatch(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(doc):
    return (json.dumps(doc,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()


def checksums(data):
    return {k:digest(v) for k,v in sorted(data.items())}


def compare(a,b):
    same = sorted(k for k in a.keys()&b.keys() if a[k]==b[k])
    return dict(changed=sorted((a.keys()&b.keys())-set(same)),unchanged=same,
                removed=sorted(a.keys()-b.keys()),added=sorted(b.keys()-a.keys()))


def pinned():
    files = {k:(D/k).read_bytes() for k in PINS}
    need(checksums(files)==PINS,"ön kayıtlar")
    def read(key):
        return json.loads(files["evidence/"+key+".json"])
    rec = read("shuttle28_record")
    selected = read("harbor28_methods")
    models = (selected[0],selected[-1])
    need([r["name"] for r in models]==["V3","shuttle"] and rec["methods"][:2]==list(models),"yöntemler")
    def sub(path,mapping):
        return {k[len(path):]:v for k,v in mapping.items() if k.startswith(path)}
    a,b = [sub("methods/"+m["name"]+"/",rec["generated"]) for m in models]
    for row,tree in zip(models,(a,b),strict=True):
        need(row["spv_sha256"]=={k:tree[k] for k in PAIR} and tree[SRC]==row["source_sha256"],
             "kaynak veya Sade çifti")
    need(b==sub("shuttle/",read("shuttle28stats")["capture"]["generated"]),"Shuttle tam kümesi")
    v3 = files["../v3.sha256"].decode().splitlines()[0].split()
    need(v3[1]=="third_party/mochizuki/windows/shaders/renodx-fast/il.comp" and
         a.pop(SRC)==v3[0]==digest((D.parents[2]/v3[1]).read_bytes()),"V3 kaynak metni")
    need(a==read("surface_orchard")["capture"]["binaries"] and len(a)==42 and
         all(k.startswith("renodx_") and k.endswith(".spv") for k in a),"V3 tam kümesi")
    a[LIC] = PINS["../../../third_party/mochizuki/windows/shaders/renodx/LICENSE"]
    diff = compare(a,b)
    need(diff["removed"]==[LIC] and diff["added"]==[SRC] and tuple(diff["changed"])==PAIR and
         len(diff["unchanged"])==40,"dizin farkı")
    return a,b


def regular(path, directory=False):
    info = path.lstat()
    reparse = getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ok = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink==1
    need(ok and not reparse,"bağlantı veya beklenmeyen dosya türü "+path.name)


def snapshot(folder, expected):
    """Düz dizin. Bilinmeyen dosya ve alt dizinleri okumadan reddet."""
    folder = Path(folder)
    for root in (*folder.absolute().parents,folder):
        regular(root,True)
    names = {p.name for p in folder.iterdir()}
    need(names==set(expected),"dizin listesi "+str(sorted(names^set(expected))))
    result = {}
    for name in sorted(names):
        path = folder/name
        regular(path)
        data = path.read_bytes()
        need(digest(data)==expected[name],"içerik "+name)
        result[name] = data
    need({p.name for p in folder.iterdir()}==names,"okuma sırasında değişiklik")
    return result


def temporary_parent():
    # Dizin geçerliliği için kullanıcı girdisinde geçici dosya açılmasın.
    return Path(os.environ.get("TEMP",r"C:\Windows\Temp") if os.name=="nt" else "/tmp").resolve()


def rehearse(base, candidate):
    """Yalnız bellekteki baytlar kabul edilir. Yazma hedefi bağımsız geçici dizindir."""
    need(isinstance(base,dict) and isinstance(candidate,dict),"dizin hedefi kabul edilmez")
    need(all(k and k not in (".","..") and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-." for c in k)
             for k in (*base,*candidate)), "geçersiz girdi adı")
    a,b = checksums(base),checksums(candidate)
    diff = compare(a,b)
    need(tuple(diff["changed"])==PAIR and diff["removed"]==[LIC] and diff["added"]==[SRC],
         "izin verilen fark dışında girdi")
    changed = {**a,**{k:b[k] for k in PAIR}}
    backup_pins = {k:a[k] for k in PAIR}
    result = {}
    with TemporaryDirectory(prefix="sade29-",dir=temporary_parent()) as folder:
        root = Path(folder)
        for trial in ("complete","pause_apply","pause_revert","mixed_first","mixed_second",
                      "foreign_pair","foreign_support","bad_backup","damaged_stage"):
            lab = root/trial
            live,backup = lab/"copy",lab/"backup"
            live.mkdir(parents=True)
            backup.mkdir()
            for k,v in base.items():
                (live/k).write_bytes(v)
            snapshot(live,a)
            for k in PAIR:
                (backup/k).write_bytes((live/k).read_bytes())
            snapshot(backup,backup_pins)

            def update(before, after, interrupt=False):
                # Durum yalnız bu çağrının başarılı yeniden adlandırmalarıyla ilerler.
                expected = dict(before)
                snapshot(live,expected)
                old = snapshot(backup,backup_pins)
                for i,k in enumerate(PAIR):
                    if expected[k]==after[k]:
                        continue
                    source = old if after[k]==a[k] else candidate
                    temp = lab/"staged"
                    with temp.open("xb") as f:
                        f.write(source[k])
                    if trial=="damaged_stage":
                        temp.write_bytes(b"broken")
                    need(digest(temp.read_bytes())==after[k],"geçici kopya "+k)
                    snapshot(live,expected)
                    os.replace(temp,live/k)
                    expected[k] = after[k]
                    snapshot(live,expected)
                    if interrupt and i==0:
                        raise Pause()
                snapshot(live,after)

            def reject(before, after, reason):
                original = {p.name:p.read_bytes() for p in live.iterdir()}
                try:
                    update(before,after)
                except Mismatch as e:
                    need(str(e)==reason,"beklenmeyen ret "+str(e))
                else:
                    raise AssertionError("bozuk durum kabul edildi")
                snapshot(live,checksums(original))
                result[trial] = dict(rejected=reason,unchanged=True)

            if trial in ("mixed_first","mixed_second"):
                k = PAIR[1 if trial=="mixed_second" else 0]
                (live/k).write_bytes(candidate[k])
                reject(a,changed,"içerik "+k)
                continue
            if trial=="damaged_stage":
                reject(a,changed,"geçici kopya "+PAIR[0])
                continue
            if trial in ("foreign_pair","foreign_support","bad_backup"):
                update(a,changed)
                k = diff["unchanged"][0] if trial=="foreign_support" else PAIR[1]
                p = (backup if trial=="bad_backup" else live)/k
                p.write_bytes(p.read_bytes()+b"!")
                reject(changed,a,"içerik "+k)
                continue
            if trial=="complete":
                update(a,changed)
                update(changed,a)
            else:
                # Önceden var olan karışık çiftin aksine kesinti bizim provamızın içinde.
                undo = trial=="pause_revert"
                if undo:
                    update(a,changed)
                before,after = (changed,a) if undo else (a,changed)
                try:
                    update(before,after,interrupt=True)
                except Pause:
                    mixed = {**before,PAIR[0]:after[PAIR[0]]}
                    snapshot(live,mixed)
                    update(mixed,a)
                else:
                    raise AssertionError("kesinti oluşmadı")
            snapshot(live,a)
            result[trial] = dict(restored=True,manifest=digest(encode(a)))
    need(not root.exists(),"geçici kopya temizlenmedi")
    return result


def report(a,b,results):
    projected = {**a,**{k:b[k] for k in PAIR}}
    return dict(scope="yalnız geçici kopyada bayt bütünlüğü",sources={**PINS,**{
        k:digest((D/k).read_bytes()) for k in ("preflight29.py","test_preflight29.py")}},
        original=a,candidate=b,inputs=compare(a,b),temporary=compare(a,projected),
        before=digest(encode(a)),during=digest(encode(projected)),after=digest(encode(a)),
        candidate_source_staged=False,license_preserved=True,inputs_rechecked=True,trials=results)


def run(v3,shuttle):
    a,b = pinned()
    root = temporary_parent()
    for folder in (v3,shuttle):
        need(not root.is_relative_to(Path(folder).resolve()),"geçici dizin girdi altında")
    base = snapshot(v3,a)
    new = snapshot(shuttle,b)
    trials = rehearse(base,new)
    need(snapshot(v3,a)==base and snapshot(shuttle,b)==new and (a,b)==pinned(),"girdiler değişti")
    return report(a,b,trials)


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("v3",type=Path)
    cmd.add_argument("shuttle",type=Path)
    cmd.add_argument("--record",action="store_true",help="Yalnız boş kayıt konumunda yeni kanıt oluşturur")
    args = cmd.parse_args()
    data = encode(run(args.v3,args.shuttle))
    if args.record:
        with OUT.open("xb") as f:
            f.write(data)
    need(OUT.read_bytes()==data,"kayıt farklı")
    print("Geçici prova doğrulandı.",digest(data))


if __name__=="__main__":
    main()
