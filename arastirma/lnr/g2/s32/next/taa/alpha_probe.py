"""R17 diagnostic A/B in a separate executable, not an installed model."""
from pathlib import Path
import os,shutil,subprocess as sp,sys
import client,native,game_deps as g,trials
from identity import sha
if __package__:
    from . import capture as cap
else:
    import capture as cap

ROOT=cap.HOME/"alpha"
SDK=client.SDK


def sources():
    files=native.sources(cap.MODEL,"r17")
    tag="g2::capture_reference(frame,width,height,sceneTime,1,'D');"
    files["game/bridge.cpp"]=native.unique(files["game/bridge.cpp"],tag,tag.replace("'D'","'V'")+"\n        "+tag)
    key="int w=width*scale,h=height*scale;"
    h=native.unique(files["game/target.h"],key,key+"""
    GLint alphaBits=0;
    glGetIntegerv(GL_ALPHA_BITS,&alphaBits);""")
    key="glRenderbufferStorage(GL_RENDERBUFFER,GL_RGBA8,w,h);"
    files["game/target.h"]=native.unique(h,key,"""glRenderbufferStorage(GL_RENDERBUFFER,(tag=='D' && alphaBits==0)?GL_RGB8:GL_RGBA8,w,h);
        GLint stored=0;
        glGetRenderbufferParameteriv(GL_RENDERBUFFER,GL_RENDERBUFFER_ALPHA_SIZE,&stored);
        fprintf(stderr,"alpha bits %d %c %d %d\\n",frame,tag,alphaBits,stored);""")
    return files


def build():
    dest=g.private(ROOT)
    dest.mkdir(exist_ok=False)
    p=dest/"client"
    shutil.copytree(SDK/"upstream",p,ignore=shutil.ignore_patterns("data"))
    client.wire(p)
    for k,v in sources().items():
        (dest/k).parent.mkdir(exist_ok=True)
        (dest/k).write_text(v)
    e=g.env(SDK,dest/"compiler")
    sp.run(["g++","-O3","-std=c++17","-pthread","-c",dest/"game/bridge.cpp","-o",p/"lnr.o"],env=e,check=True)
    sp.run(["g++","-O3","-std=c++17","-pthread","-ffp-contract=off",dest/"runtime/cpu.cpp","-o",dest/"cpu"],env=e,check=True)
    # Reuse the read-only SDK toolchain. Keep all builder caches in this tree.
    original=g.env
    try:
        g.env=lambda root,home:e
        g.build(dest,p,"lnr.o -pthread -lstdc++ -l:libX11.so.6")
    finally:
        g.env=original


def acquire(level):
    if level not in cap.LEVELS or sha(cap.MODEL)!=cap.PIN:
        raise ValueError("identity")
    p=ROOT/level
    if p.is_symlink() or (p.exists() and any(p.iterdir())):
        raise ValueError("new or empty private directory required")
    p.mkdir(exist_ok=True)
    with cap.lock(600):
        with g.display(g.env(SDK,p/"server"),p/"xvfb",800,600) as display:
            return trials.run(ROOT/"client/neverball",cap.MODEL,p/"run",6,(320,180),1,165,
                "map-easy/"+level,sdk=SDK,private_display=display)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:]==["build"]:
        build()
    else:
        for key in sys.argv[1:]:
            acquire(key)
