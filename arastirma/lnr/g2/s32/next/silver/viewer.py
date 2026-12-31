"""Inspect local development sequences in one synchronized viewport. No exports."""
import argparse
from pathlib import Path
import json

import numpy as np
if __package__:
    from .paired import look,r,identity
else:
    from paired import look,r,identity
import viewer32 as v
from game import proof


def gameplay(folder,model,pins,y,original):
    result=r.read(r.private(folder/"result.json"))
    home=r.private(folder/"run")
    run=result["run"]
    sha=pins["model"]
    log=r.private(home/"run.log").read_text()
    r.need(run["model"]==result["evaluated"]==sha and run["capture"] is True
           and "LNR loaded "+sha+" "+model.stem+" " in log and "LNR evaluated "+sha+" " in log,
           "game model identity")
    r.need(result["trace_sha"]==r.sha(r.private(home/"frames.csv"))
           and not result["errors"] and not result["counts"]["missed"],"game trace")
    rows=[row for row in proof.rows(home) if (home/(str(int(row["frame"]))+"X.rgba")).exists()]
    r.need(len(rows)==result["captures"] and rows and
           len(rows)*run["width"]*run["height"]<=16_000_000,"use a smaller complete capture")
    samples={item["frame"]:item for item in result["samples"]}
    stacks={k:[] for k in "XYZP"}
    notes=[]
    for row in rows:
        i=int(row["frame"])
        r.need((row["w"],row["h"])==(run["width"],run["height"]),"geometry")
        for key in stacks:
            f=r.private(home/(str(i)+key+".rgba"))
            r.need(f.stat().st_size==run["width"]*run["height"]*4,"short frame")
            value=proof.load(home,row,key)
            if i in samples:
                r.need(proof.sha(value.tobytes())==samples[i]["rgb_sha256"][key],"witness")
            stacks[key].append(value)
        notes.append(f"Kare {i}   {('Açık' if row['applied'] else 'Kapalı')}")
    x,a,z,p=[np.stack(vals) for vals in stacks.values()]
    active=np.asarray([bool(row["applied"]) for row in rows])
    clip=v.make_clip("Neverball","game",proof.floats(x),y,original,notes=notes)
    r.need(active.any() and np.array_equal(z,p) and np.array_equal(a[~active],x[~active])
           and abs(a[active].astype("i2")-clip.frames["Aday"][active]).max()<=1,
           "game display or selected model mismatch")
    clip.frames.update({"Oyundaki Y":a,"HUD Z":z,"Sunum P":p})
    return clip


def data(model,inputs):
    pins=identity(model)
    runners=look.inference(model)
    clips=[]
    g=[]
    def candidate(x):
        g.append(v.rgb(runners["G32"](x)))
        return runners["Y"](x)
    original=runners["S32"]
    for path in inputs:
        folder=v.private(path)
        if folder.name=="dev":
            clips.extend(v.development(folder,candidate,original))
        elif folder.name=="result.json":
            clips.append(gameplay(folder.parent,model,pins,candidate,original))
        else:
            meta,_=r.validate(folder,"dev")
            pair=meta["pair"]
            r.need(pair["width"]*pair["height"]*pair["frames"]<=16_000_000,"short clip required")
            def arr(key):
                return np.load(folder/(key+".npy"),mmap_mode="r",allow_pickle=False)
            steady=np.asarray([row["phase"]=="steady" for row in meta["timeline"]])[:,None,None]
            mask=steady&(arr("valid")==1)&(arr("hud")==0)
            clip=v.make_clip("Silver","R",arr("x"),candidate,original,arr("r"),mask,"R")
            clip.frames["R2"]=v.rgb(arr("repeat"))
            clips.append(clip)
    clips.extend(v.probes(candidate,original))
    for clip,other in zip(clips,g,strict=True):
        clip.frames["G32"]=other
    r.need(r.sha(model)==pins["model"],"changed model")
    return clips,dict(name=model.stem,sha256=pins["model"])


def picks(clips):
    indices=[i for i,c in enumerate(clips) if c.kind=="dev"]
    if not indices:
        indices=[i for i,c in enumerate(clips) if c.kind!="probe"] or list(range(len(clips)))
    motion=[]
    problem=[]
    for i in indices:
        seq=clips[i]
        x=seq.frames["X"]
        delta=np.diff(x.astype("i2"),axis=0)
        if len(delta):
            for j,value in enumerate(abs(delta).mean((1,2,3))):
                motion.append((float(value),i,j+1))
        ref=seq.frames.get(seq.ref,x)
        loss=abs(seq.frames["Aday"].astype("i2")-ref).max(axis=(1,2,3))
        for j,vv in enumerate(loss):
            problem.append((int(vv),i,j))
    return max(motion,default=(0,indices[0],0))[1:],max(problem)[1:]


def profile(a,b):
    return np.max(np.abs(a.astype("i2")-b),axis=-1)


class View(v.View):
    def __init__(self,root,clips,record):
        import tkinter as tk
        self.gallery=False
        super().__init__(root,clips,record)
        self.trace=tk.Canvas(root,height=85,bg="#131e29",highlightthickness=0)
        self.trace.pack(fill="x",padx=15,pady=4,before=self.canvas,side="bottom")
        bar=tk.Frame(root,bg="#10151d")
        bar.pack(fill="x",padx=15,pady=2,before=self.canvas)
        a,b=picks(clips)
        for label,fn in (("G   Yan yana",self.switch),("Hareketli",lambda:self.select(a)),
                         ("Sorunlu",lambda:self.select(b))):
            tk.Button(bar,text=label,bg="#1b2330",fg="#f0f4fc",relief="flat",
                      padx=10,command=fn).pack(side="left",padx=(0,5))
        tk.Label(bar,bg="#10151d",fg="#acbed1",
                 text="Aday = Y    |    Profil   A ve B arası en yüksek kanal farkı").pack(side="left")
        root.bind("<g>",lambda e:self.switch())
        root.update_idletasks()
        self.switch()

    def select(self,pair):
        self.pick(pair[0])
        self.seek(pair[1])

    def fit(self):
        if self.active and self.gallery:
            self.center=tuple(z//2 for z in self.size)
            self.set_zoom(min(self.canvas.winfo_width()//(5*self.size[0]),
                              (self.canvas.winfo_height()-22)//self.size[1]))
        else:
            super().fit()

    def switch(self):
        self.gallery=not self.gallery
        self.fit()

    def set_mode(self,mode):
        self.gallery=False
        super().set_mode(mode)

    def split(self,event):
        if not self.gallery:
            super().split(event)

    def pointer(self,event):
        if self.gallery:
            return
        super().pointer(event)

    def draw(self):
        super().draw()
        if self.active is None or not hasattr(self,"trace"):
            return
        if self.gallery:
            from PIL import Image,ImageTk
            w,h=self.canvas.winfo_width()//5,self.canvas.winfo_height()
            self.box=v.zoom_box(self.size,(w,h-25),self.factor,self.center)
            left,top,right,bottom=self.box
            self.canvas.delete("all")
            self.panels=[]
            for i,key in enumerate(("X","S32","G32","Aday","R")):
                x=i*w+w//2
                label="Y" if key=="Aday" else key
                if key not in self.active.frames:
                    label+=" · ÖLÇÜLMEDİ"
                else:
                    block=self.active.frames[key][self.frame,top:bottom,left:right]
                    size=(block.shape[1]*self.factor,block.shape[0]*self.factor)
                    photo=ImageTk.PhotoImage(Image.fromarray(block).resize(size,Image.Resampling.NEAREST))
                    self.panels.append(photo)
                    self.canvas.create_image(x,12+h//2,image=photo)
                self.canvas.create_text(x,11,text=label,fill="#70dec1")
            self.status.set("Yan yana   ·   "+self.status.get().split("  ·  ",2)[-1])
        left,top,right,bottom=self.box
        row=(top+bottom)//2
        def get(key):
            return self.active.frames[key][self.frame,row,left:right]
        error=profile(get(self.left.get()),get(self.right.get()))
        canvas=self.trace
        canvas.delete("all")
        w=max(canvas.winfo_width()-62,1)
        for val in (0,128,255):
            y=61-val*51/255
            canvas.create_text(25,y,text=str(val),fill="#a7bdcb")
            canvas.create_line(48,y,w+48,y,fill="#2c4358")
        xs=np.linspace(48,w+48,len(error))
        points=list(zip(xs,61-error.astype(float)*51/255))
        canvas.create_line(points+[points[-1]],fill="#70dec1",width=2)
        canvas.create_text(48,75,text=f"y {row}   ·   x {left} … {right-1}   ·   Tepe {int(max(error))} / 255",
                           fill="#f0f4fc",anchor="w")


def review(model,inputs=(),check=False):
    clips,record=data(Path(model),inputs)
    if not check:
        import tkinter as tk
        root=tk.Tk()
        app=View(root,clips,record)
        root.mainloop()
    return dict(model=record["sha256"],clips=len(clips),frames=sum(len(c.frames["X"]) for c in clips),
                real_R=sum("R" in c.frames for c in clips),order=v.ranking(clips),motion_problem=picks(clips),
                window=not check)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--input",type=Path,action="append",default=[])
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    print(json.dumps(review(args.model,args.input,args.check),ensure_ascii=False))
