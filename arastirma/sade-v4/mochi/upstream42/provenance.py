"""Read-only source checks for the pinned public GitLab blobs, Sade and Spar."""
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
from build42 import D,ROOT,PATH,SOURCE,SPAR,digest,require

FAST="windows/shaders/renodx-fast/"
CORE="windows/src/core/"
LOCAL=ROOT/"third_party/mochizuki"
OLD="v0.1.0-hotfix"
TIP="v0.1.2-alpha-hotfix"


def changes(a,b):
    seq=SequenceMatcher(None,a,b,autojunk=False)
    # One-based line and length, including empty source segments.
    return [[op,x+1,y-x,u+1,v-u] for op,x,y,u,v in seq.get_opcodes() if op!="equal"]


def validate(root=PATH):
    pins=json.loads((D/"pins.json").read_text())
    require(pins["project_id"]==88319462 and len(pins["tags"])==5,"unexpected project")
    by_tag={}
    for name,tag in pins["tags"].items():
        table=by_tag[name]={}
        for row in tag["files"]:
            path=row["path"]
            p=root/name/path
            require(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),"bad source path")
            data=p.read_bytes()
            require(len(data)==row["size"] and digest(p)==row["sha256"],"bad hash "+path)
            blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            require(blob==row["blob"],"wrong blob")
            table[path]=row["sha256"]
        require(len(table)==(7 if name==OLD else 8),"source coverage")
    modern=by_tag[TIP]
    for name,table in by_tag.items():
        if name==OLD:continue
        for path in modern:
            if name=="v0.1.1-alpha" and path==CORE+"nr_renodx.cpp":continue
            require(table[path]==modern[path],"unexpected release difference")
    local={p:digest(LOCAL/p) for p in modern if (LOCAL/p).is_file()}
    require(set(modern)-set(local)=={FAST+"il_carry.comp"},"carry inventory")
    for key in ("il_mv.comp","il_pp.comp"):
        path=FAST+key
        require(local[path]==modern[path]==by_tag[OLD][path],"changed reduction or motion")
    require(local[FAST+"il0.comp"]==by_tag[OLD][FAST+"il0.comp"],"plain shader changed")
    def read(tag,key):
        return (root/tag/key).read_text().splitlines()
    changed={}
    for key in ("il.comp","il0.comp"):
        path=FAST+key
        changed[key]=changes(read(OLD,path),read(TIP,path))
        require(len(changed[key])==6,"different fill edits")
    key=CORE+"nr_renodx.cpp"
    changed["host_alpha_to_fix"]=changes(read("v0.1.1-alpha",key),read("v0.1.1-alpha-hotfix",key))
    original=read(OLD,FAST+"il.comp")
    main=read(TIP,FAST+"il.comp")
    local_code=(LOCAL/FAST/"il.comp").read_text().splitlines()
    require(local_code[210:245]==original[169:204],"unshared Sade compatibility section changed")
    require(main[169:255]==read(TIP,FAST+"il0.comp")[169:255],"modern shaders differ")
    require(digest(SOURCE)==SPAR,"unexpected Spar")
    spar=SOURCE.read_text().splitlines()
    require(local_code[1292:1366]==spar[1523:1597],"Sade active pull differs in Spar")
    require(local_code[1656:1700]==spar[1887:1931],"Sade usage differs in Spar")
    same=[]
    for n in (651,652,662,663,667,668,669,670,671,672,673,674,675,680):
        s=main[n-1].strip()
        places=[i for i,row in enumerate(local_code,1) if i>=1800 and row.strip()==s]
        require(places,"missing Sade trust line "+str(n))
        same.append([n,places[0]])
    return dict(pins=digest(D/"pins.json"),local=local,spar=SPAR,
                verified_files=sum(len(t) for t in by_tag.values()),
                edits=changed,matching_trust_lines=same)


if __name__=="__main__":
    print(json.dumps(validate(),indent=1))
