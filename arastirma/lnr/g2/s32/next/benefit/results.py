"""Compact development regression table for console use."""
from pathlib import Path
import gzip,json,sys

def report(file):
 d=json.loads(gzip.decompress(file.read_bytes()))
 print(file.name,d["model"],d["alignment"]["alpha"])
 for mode in ("fp32","srgb8"):
  print(mode,d["alignment"][mode]["gains"])
  print("halos",[(k,round(v["bright"],6),round(v["dark"],6)) for k,v in d["halo"][mode]["models"].items() if k in ("matched","S32","G32","Y")])
 for name,v in d["sets"].items():
  p=v["paired"]["Y"]
  metrics=v["summary"]["Y"]["values"]
  s=v["summary"]["Y"]["direction"]
  print(name,"equal",v["same_power"],"K",p["all"]["K"],"loss",p["all"]["loss"]["mean"],
      "90",p["all"]["margin90"]["mean"],"worst",p["all"]["worst"],p["all"]["loss"]["maximum"])
  groups="all static moving slow fast shadow black contrast mat1 mat2 mat3 mat4 mat5 mat6 age1 age2 age3_6 age7p".split()
  f=lambda val:round(val,6) if val is not None else None
  print("worst-groups",sorted([(k,f(p[k]["loss"]["mean"]),f(p[k]["K"]),p[k]["worst"],f(p[k]["loss"]["maximum"])) for k in groups if p[k]["loss"]["mean"] is not None],key=lambda z:z[1])[-4:])
  print("worst-vs-X",sorted([(k,f(v["contrast"]["X"][k]["mean"])) for k in groups if v["contrast"]["X"][k]["mean"] is not None],key=lambda z:z[1])[-4:])
  print("mae ages",*[f(metrics[k]["mean"]) for k in ("all","ghost1","reverse1","ghost2","reverse2","surface_jump23")])
  print("direction",*[f(s["all"][k]["mean"]) for k in ("gain","energy","cosine","orthogonal")])
  if name=="ray2_fp32":
   print("K",[(k,f(p[k]["K"])) for k in groups])
   print("relative",sorted([(k,f(p[k]["loss"]["mean"]),f(p[k]["K"])) for k in groups if p[k]["reliable"]],key=lambda z:z[1])[-4:])
if __name__=="__main__":
 for arg in sys.argv[1:]:report(Path(arg))
