"""Local-only viewer. No network service, exported frames, remote fonts or temporary images."""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import time

if __name__=="__main__":
    for var in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[var] = "1"

import numpy as np
from PIL import Image

from game import proof
from identity import ROOT, WORK, ORIGINAL, candidate, read, digest, sha


@dataclass
class Clip:
    name: str
    kind: str
    frames: dict
    score: float | None = None
    ref: str | None = None
    notes: list | None = None
    preview: tuple | None = None


def ranking(clips):
    # A preservation probe does not compete against a lighting reference.
    ids = [i for i,c in enumerate(clips) if c.kind=="dev" and c.score is not None]
    if not ids:
        ids = [i for i,c in enumerate(clips) if c.kind=="probe"]
    ids.sort(key=lambda i:(clips[i].score,i))
    return [ids[0],ids[len(ids)//2],ids[-1]] if ids else []


def private(path):
    p = Path(path)
    if not p.is_absolute():
        p = ROOT/p
    root = ROOT/".work"
    if not p.is_relative_to(root) or ".." in p.parts or root.is_symlink():
        raise ValueError("Only local .work inputs")
    q = root
    for k in p.relative_to(root).parts:
        q = q/k
        if q.is_symlink() or k.lower().startswith(("blind","exam","holdout")):
            raise ValueError("No links or held-out inputs")
    if not p.exists() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("Missing or external input")
    return p


def rgb(x):
    if x.ndim!=4 or x.shape[-1]!=3 or x.dtype!=np.float32 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:
        raise ValueError("Expected finite linear RGB32")
    return proof.codes(x)


def models(name):
    import torch
    import spatial
    torch.set_num_threads(1)

    def decode(key):
        rec,path = candidate(key)
        data = path.read_bytes()
        if digest(data)!=rec["sha256"]:
            raise ValueError("Model changed during selection")
        net = spatial.decode(data)

        def forward(x):
            # Keep intermediate activations bounded. The model is stateless.
            size = max(1,240000//(x.shape[1]*x.shape[2]))
            return np.concatenate([spatial.predict(net,x[k:k+size].copy()) for k in range(0,len(x),size)])
        return rec,forward

    rec,model = decode(name)
    old = model if name=="s32" else decode("s32")[1]
    return rec,model,old


def make_clip(label,kind,x,predictor,original,target=None,valid=None,ref=None,notes=None):
    source = rgb(x)
    y = predictor(x)
    values = {"X":source,"S32":rgb(y if predictor is original else original(x)),"Aday":rgb(y)}
    score = None
    if target is not None:
        if target.shape!=x.shape:
            raise ValueError("Mismatched input and reference")
        values[ref] = rgb(target)
        if valid is None:
            valid = np.ones(x.shape[:-1],bool)
        if valid.shape!=x.shape[:-1] or not valid.any():
            raise ValueError("Empty or mismatched scoring mask")
        score = float(np.mean(np.abs(y[valid]-target[valid]),dtype=float))
    return Clip(label,kind,values,score,ref,notes)


def probes(model,old):
    import profile2
    items = []
    for label,key in (("İnce tel","hair_rim"),("Ten benzeri","skin_lip"),("Karanlık","stone_shadow")):
        x = profile2.images(profile2.CASES[key])[:-2]
        clip = make_clip(label,"probe",x,model,old,x,ref="T koruma")
        clip.preview = (24,10)
        items.append(clip)
    # First frame exactly matches the fixed 48 × 48 neutral control.
    q = (np.arange(48)[None,None,:]-24+1.-np.arange(17)[:,None,None]/8.).clip(0,1)
    x = np.broadcast_to(.1+.7*q[...,None],(17,48,48,3)).astype("f")
    items.append(make_clip("Gri basamak","probe",x,model,old,x,ref="T koruma"))
    items[-1].preview = (24,24)
    return items


def development(folder,model,old):
    import light32
    if folder.name!="dev" or not private(folder/"manifest.json").is_file():
        raise ValueError("Only a Light32 development manifest")
    output = []
    for p in light32.verify("dev",folder):
        with np.load(private(p),allow_pickle=False) as source:
            data = dict(source)
        light32.registration(data)
        output.append(make_clip(p.stem,"dev",data["x"],model,old,data["t"],~data["hud"],"T ışık"))
    return output


def gameplay(folder,record,model,old):
    import package32
    if folder.name=="proof.json":
        folder = folder.parent
    if folder.name=="play":
        folder = folder.parent
    if folder.parent!=WORK or not folder.name.startswith("play-"):
        raise ValueError("Expected a private S32 play-* capture")
    home = private(folder/"play")
    log = read(private(folder/"proof.json"))
    status = read(private(home/"stats.json"))
    private(home/"run.log")
    receipt = package32.audit(record["name"],current=False)
    witness = package32.check_run(home,status,receipt)
    if (witness!=log["identity"] or witness["evaluated"]!=record["sha256"]
            or log["run"]!=status["run"] or sha(private(home/"frames.csv"))!=log["trace_sha"]):
        raise ValueError("Game capture identity mismatch")
    package32.check_presentation(log,record["sha256"])
    rows = [r for r in proof.rows(home) if (home/(str(int(r['frame']))+"X.rgba")).exists()]
    if len(rows)!=log["captures"] or not rows:
        raise ValueError("Incomplete capture sequence")
    w,h = map(int,log["resolution"])
    if min(w,h)<1 or w*h*len(rows)>16_000_000:
        raise ValueError("Review a smaller fixed viewport sequence")
    arrays = {k:[] for k in "XYZP"}
    samples = {s["frame"]:s for s in log["samples"]}
    notes = []
    for r in rows:
        i = int(r["frame"])
        if (int(r["w"]),int(r["h"]))!=(w,h):
            raise ValueError("Viewport changed")
        for k in arrays:
            if private(home/(str(i)+k+".rgba")).stat().st_size!=w*h*4:
                raise ValueError("Incomplete RGBA8")
            img = proof.load(home,r,k)
            if i in samples and samples[i]["rgb_sha256"][k]!=digest(img.tobytes()):
                raise ValueError("Witness frame changed")
            arrays[k].append(img)
        state = "açık" if r["applied"] else "kapalı"
        notes.append(f'Kayıt {i}  ·  Adım {int(r["tick"])}  ·  {state}')
    x,y,z,p = [np.stack(arrays[k]) for k in "XYZP"]
    mask = np.array([bool(r["applied"]) for r in rows])
    if not np.array_equal(z,p) or not np.array_equal(x[~mask],y[~mask]):
        raise ValueError("Invalid presented or bypassed frame")
    clip = make_clip("Neverball · "+log["run"]["level"],"game",proof.floats(x),model,old,notes=notes)
    if not mask.any() or np.abs(clip.frames["Aday"][mask].astype("i2")-y[mask]).max()>1:
        raise ValueError("Recorded active Y differs from the selected model")
    clip.frames.update({"Oyundaki Y":y,"HUD Z":z,"Sunum P":p})
    return clip


def reference(folder,record,model,old):
    import silver32
    for k in silver32.FILES:
        private(folder/k)
    meta = read(folder/"capture.json")
    if meta.get("split")!="dev" or meta.get("synthetic") is not False:
        raise ValueError("Requires a real development reference")
    pair = meta["pair"]
    if pair["width"]*pair["height"]*pair["frames"]>16_000_000:
        raise ValueError("Use a shorter verified reference")
    check = silver32.batch([folder],candidate(record["name"])[1],split="dev")
    if len(check["accepted"])!=1 or check["model"]!=record["sha256"]:
        raise ValueError("Unverified Silver pair")
    def array(key):
        p = folder/(key+".npy")
        if sha(p)!=meta["sha256"][p.name]:
            raise ValueError("Changed stream")
        return np.load(p,allow_pickle=False,mmap_mode="r")
    phases = [r["phase"] for r in read(folder/"r.json")["rows"]]
    active = (np.asarray(phases)=="steady")[:,None,None]
    valid = active&(array("valid")==1)&(array("hud")==0)
    clip = make_clip("Silver · geliştirme","R",array("x"),model,old,array("r"),valid,"R",phases)
    clip.frames["R2"] = rgb(array("repeat"))
    return clip


def prepare(name,inputs):
    record,model,old = models(name)
    clips = []
    for path in inputs:
        folder = private(path)
        if folder.name=="dev":
            clips.extend(development(folder,model,old))
        elif (folder/"capture.json").is_file():
            clips.append(reference(folder,record,model,old))
        else:
            clips.append(gameplay(folder,record,model,old))
    clips.extend(probes(model,old))
    return clips,record


def compose(a,b,mode,fraction):
    if a.ndim!=3 or a.shape[-1]!=3 or a.shape!=b.shape or a.dtype!=np.uint8 or b.dtype!=np.uint8:
        raise ValueError("Expected matching RGB8")
    if mode=="A":
        return a
    if mode=="B":
        return b
    if mode=="A / B":
        i = max(0,min(a.shape[1],round(fraction*a.shape[1])))
        return np.concatenate((a[:,:i],b[:,i:]),axis=1)
    if mode=="Fark":
        return np.minimum(255,8*abs(a.astype("i2")-b)).astype("u1")
    raise ValueError("Unknown display mode")


def zoom_box(size,view,zoom,center):
    w,h = size
    dw,dh = min(w,max(1,view[0]//zoom)),min(h,max(1,view[1]//zoom))
    left = int(np.clip(round(center[0])-dw//2,0,w-dw))
    top = int(np.clip(round(center[1])-dh//2,0,h-dh))
    return left,top,left+dw,top+dh


def open_view(name,inputs=(),check=False):
    clips,record = prepare(name,inputs)
    order = ranking(clips)
    result = dict(model=record["sha256"],name=name,clips=len(clips),frames=sum(
        len(c.frames["X"]) for c in clips),ranked=len(order),kinds=[c.kind for c in clips],
        selections=order,ranking_scope=clips[order[0]].kind,scope="local review only",window=False)
    if not check:
        import tkinter as tk
        root = tk.Tk()
        app = View(root,clips,record)
        root.mainloop()
        result["window"] = True
    return result


class View:
    """Render only the visible crop. Cursor coordinates always refer to the source image."""
    def __init__(self,root,clips,record):
        import tkinter as tk
        from tkinter import ttk
        self.root,self.clips,self.record = root,clips,record
        self.timer = None
        self.fraction = .5
        self.photo = None
        self.factor = 1
        self.index = self.frame = 0
        self.drag = None
        self.mode = "A / B"
        self.active = None
        background,bar,muted,ink,accent = "#10151d","#1b2330","#acbed1","#f0f4fc","#70dec1"
        root.title("LNR  ·  Yerel görüntü inceleme  ·  "+record["name"])
        root.configure(bg=background)
        root.geometry("1050x720")
        root.minsize(780,520)
        root.protocol("WM_DELETE_WINDOW",self.close)
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TCombobox",fieldbackground=bar,background=bar,arrowcolor=ink,
                        borderwidth=0,padding=4,foreground=ink)
        style.map("TCombobox",fieldbackground=[("readonly",bar)],foreground=[("readonly",ink)],
                  selectbackground=[("readonly",bar)],selectforeground=[("readonly",ink)])
        root.option_add("*TCombobox*Listbox.background",bar)
        root.option_add("*TCombobox*Listbox.foreground",ink)
        self.note,self.inspect,self.status = tk.StringVar(),tk.StringVar(),tk.StringVar()

        def strip(side="top"):
            row = tk.Frame(root,bg=background)
            row.pack(fill="x",side=side,padx=15,pady=4)
            return row

        def label(holder,text="",var=None,color=ink,bold=False):
            text = tk.Label(holder,text=text,textvariable=var,fg=color,bg=background,anchor="w",
                            font=("DejaVu Sans",10,"bold" if bold else "normal"))
            text.pack(side="left",padx=(0,8))
            return text

        def button(holder,name,cmd,hot=False):
            b = tk.Button(holder,text=name,command=cmd,bg=accent if hot else bar,
                          fg=background if hot else ink,relief="flat",bd=0,
                          activebackground="#36485d",activeforeground=ink,
                          padx=9,pady=4,font=("DejaVu Sans",9),cursor="hand2")
            b.pack(side="left",padx=(0,4))
            return b

        def field(holder,width,effect):
            widget = ttk.Combobox(holder,width=width,state="readonly")
            widget.pack(side="left",padx=(0,7))
            widget.bind("<<ComboboxSelected>>",lambda event:effect())
            return widget

        title = strip()
        label(title,"LNR    /    GÖRÜNTÜ",color=accent,bold=True)
        label(title,record["name"]+"    "+record["sha256"][:16],color=muted)
        label(title,var=self.status)
        row = strip()
        self.scene = field(row,29,lambda:self.pick(self.scene.current()))
        self.scene["values"] = [f"{i+1:02d}   {c.name}" for i,c in enumerate(clips)]
        for caption,num in zip(("En iyi","Ortanca","En kötü"),ranking(clips)):
            button(row,caption,lambda i=num:self.pick(i))
        label(row,"   Kırpma",color=muted)
        for i,title in enumerate(("Tel","Ten","Koyu","Gri")):
            button(row,title,lambda k=i:self.pick(len(clips)-4+k,crop=True))
        row = strip()
        label(row,"A",color=accent,bold=True)
        self.left = field(row,11,self.draw)
        label(row,"B",color=accent,bold=True)
        self.right = field(row,11,self.draw)
        for k in ("A","B","A / B","Fark"):
            button(row,k,lambda m=k:self.set_mode(m))
        label(row,"   ")
        button(row,"−",lambda:self.zoom(-1))
        button(row,"+",lambda:self.zoom(1))
        button(row,"1×",lambda:self.set_zoom(1))
        button(row,"Sığdır",self.fit)
        label(row,"   Fark ×8",color=muted)
        helpbar = strip("bottom")
        label(helpbar,"← → kare     Boşluk oynat     F3 A/B     Sol sürükle ayır     Sağ sürükle taşı     Esc çık",color=muted)
        details = strip("bottom")
        label(details,var=self.inspect,color=accent)
        nav = strip("bottom")
        self.play = button(nav,"Oynat",self.toggle,True)
        button(nav,"‹",lambda:self.step(-1))
        button(nav,"›",lambda:self.step(1))
        self.rate = field(nav,3,self.speed)
        self.rate["values"] = (1,2,5,12,24,30)
        self.rate.set(5)
        label(nav,"kare/sn",color=muted)
        self.timeline = tk.Scale(nav,from_=0,to=1,orient="horizontal",showvalue=False,
            command=self.scrub,sliderlength=14,width=12,bd=0,highlightthickness=0,
            bg=accent,troughcolor=bar,activebackground=ink,relief="flat")
        self.timeline.pack(side="left",fill="x",expand=True,padx=5)
        label(nav,var=self.note)
        self.canvas = tk.Canvas(root,bg="#080c12",highlightthickness=0,cursor="crosshair")
        self.canvas.pack(fill="both",expand=True,padx=15,pady=4)
        self.canvas.bind("<Configure>",lambda e:self.draw())
        self.canvas.bind("<Motion>",self.pointer)
        self.canvas.bind("<Button-1>",self.split)
        self.canvas.bind("<B1-Motion>",self.split)
        self.canvas.bind("<Button-3>",self.pan_start)
        self.canvas.bind("<B3-Motion>",self.pan_move)
        self.canvas.bind("<Button-4>",lambda e:self.zoom(1))
        self.canvas.bind("<Button-5>",lambda e:self.zoom(-1))
        self.canvas.bind("<MouseWheel>",lambda e:self.zoom(1 if e.delta>0 else -1))
        for key,fn in (("Left",lambda:self.step(-1)),("Right",lambda:self.step(1)),
                       ("space",self.toggle),("Escape",self.close),("Home",lambda:self.seek(0)),
                       ("End",lambda:self.seek(self.length-1)),("F3",self.flip),
                       ("a",lambda:self.set_mode("A")),("b",lambda:self.set_mode("B")),
                       ("d",lambda:self.set_mode("Fark")),("w",lambda:self.set_mode("A / B"))):
            root.bind("<"+key+">",lambda event,func=fn:func())
        root.update_idletasks()
        self.pick(0)

    def pick(self,index,crop=False):
        self.pause()
        self.index,self.frame = int(index),0
        self.active = clip = self.clips[self.index]
        self.length,h,w,_ = clip.frames["X"].shape
        self.size = w,h
        self.center = (w//2,h//2)
        self.scene.current(self.index)
        self.timeline.configure(to=self.length-1)
        self.timeline.set(0)
        for field,default in ((self.left,"X"),(self.right,"Aday")):
            field["values"] = list(clip.frames)
            field.set(default)
        self.mode = "A / B"
        self.fraction = .5
        self.fit()
        if crop:
            self.center = clip.preview
            self.set_zoom(max(24,self.factor*2))

    def set_mode(self,mode):
        self.mode = mode
        self.draw()

    def flip(self):
        self.set_mode("A" if self.mode=="B" else "B")

    def fit(self):
        if self.active:
            w,h = self.size
            self.center = (w//2,h//2)
            self.set_zoom(min(self.canvas.winfo_width()//w,self.canvas.winfo_height()//h))

    def set_zoom(self,value):
        self.factor = max(1,min(64,int(value)))
        self.draw()

    def zoom(self,direction):
        self.set_zoom(self.factor*2 if direction>0 else self.factor//2)

    def pan_start(self,event):
        self.drag = (event.x,event.y,self.center)

    def pan_move(self,event):
        if self.drag:
            x,y,c = self.drag
            self.center = tuple(float(np.clip(a+b/self.factor,0,maxval)) for a,b,maxval in
                                zip(c,(x-event.x,y-event.y),self.size))
            self.draw()

    def split(self,event):
        left = self.offset[0]
        self.fraction = float(np.clip((event.x-left)/self.photo.width(),0,1))
        self.set_mode("A / B")

    def pointer(self,event):
        if not self.photo:
            return
        x,y = [int(b+(v-a)//self.factor) for a,b,v in
               zip(self.offset,self.box[:2],(event.x,event.y))]
        if not(self.box[0]<=x<self.box[2] and self.box[1]<=y<self.box[3]):
            self.inspect.set("")
            return
        def value(label):
            return str(tuple(map(int,self.active.frames[label][self.frame,y,x])))
        a,b = self.left.get(),self.right.get()
        self.inspect.set(f"x {x}   y {y}     {a} {value(a)}     {b} {value(b)}    sRGB8")

    def draw(self):
        if self.active is None:
            return
        from PIL import ImageTk
        w,h = self.canvas.winfo_width(),self.canvas.winfo_height()
        self.box = x,y,u,v = zoom_box(self.size,(w,h),self.factor,self.center)
        clip = self.active
        a,b = self.left.get(),self.right.get()
        def get(k):
            return clip.frames[k][self.frame,y:v,x:u]
        picture = Image.fromarray(compose(get(a),get(b),self.mode,self.fraction))
        ww,hh = (u-x)*self.factor,(v-y)*self.factor
        if self.factor>1:
            picture = picture.resize((ww,hh),Image.Resampling.NEAREST)
        self.photo = ImageTk.PhotoImage(picture)
        self.offset = ox,oy = (w-ww)//2,(h-hh)//2
        self.canvas.delete("all")
        self.canvas.create_image(ox,oy,image=self.photo,anchor="nw")
        if self.mode=="A / B":
            sx = ox+round((u-x)*self.fraction)*self.factor
            self.canvas.create_line(sx,oy,sx,oy+hh,fill="#70dec1",width=1)
        note = "" if clip.notes is None else "   "+clip.notes[self.frame]
        self.note.set(f"{self.frame+1} / {self.length}"+note)
        kind = {"dev":"Işık","game":"Oyun","probe":"Kontrol","R":"Silver"}[clip.kind]
        info = "" if clip.score is None else f"  ·  {clip.ref} MAE {clip.score:.6f}"
        self.status.set(f"{kind}  ·  {self.mode}  ·  {self.factor}×  ·  {self.size[0]}×{self.size[1]}"+info)
        self.inspect.set(f"{a}   /   {b}     ·     İmleç altındaki kaynak pikselleri inceleyin")

    def step(self,delta):
        self.pause()
        self.seek((self.frame+delta)%self.length)

    def scrub(self,value):
        self.seek(int(float(value)))

    def seek(self,index):
        index = min(self.length-1,max(0,index))
        if self.frame!=index:
            self.frame = index
            self.timeline.set(index)
            self.draw()

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = None
        self.play.configure(text="Oynat")

    def tick(self):
        self.seek((self.frame+1)%self.length)
        self.schedule()

    def schedule(self):
        self.next_time += 1/int(self.rate.get())
        delay = (self.next_time-time.monotonic())*1000
        if delay<0:
            self.next_time = time.monotonic()
        self.timer = self.root.after(max(1,round(delay)),self.tick)

    def speed(self):
        if self.timer is not None:
            self.pause()
            self.toggle()

    def toggle(self):
        if self.timer is not None:
            self.pause()
            return
        self.play.configure(text="Durdur")
        self.next_time = time.monotonic()
        self.schedule()

    def close(self):
        self.pause()
        self.root.destroy()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",default="s32")
    parser.add_argument("--input",type=Path,action="append",default=[])
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    print(json.dumps(open_view(args.model,args.input,args.check),ensure_ascii=False))
