#!/usr/bin/env python3
import argparse, ctypes as ct, re, sys
from pathlib import Path
cli=argparse.ArgumentParser()
cli.add_argument('-o',type=Path,default=Path('a.spv'))
cli.add_argument('-I',action='append',type=Path,default=[])
cli.add_argument('-D',action='append',default=[])
cli.add_argument('--target-env',default='vulkan1.2')
cli.add_argument('-O',action='store_true')
cli.add_argument('-fshader-stage',default='compute',choices=['compute','comp'])
cli.add_argument('file',type=Path)
args=cli.parse_args()
def read(p,lev=0):
 if lev>40:raise RuntimeError('include cycle')
 def include(m):
  path=m.group(1)
  for folder in [p.parent,*args.I]:
   if (folder/path).is_file():return read(folder/path,lev+1)+'\n'
  raise RuntimeError('no '+path)
 return re.sub(r'^\s*#\s*include\s*["<]([^">]+)[">][ \t]*',include,p.read_text(),flags=re.M)
shader=read(args.file).encode()
L=ct.CDLL('libshaderc.so.1')
V,I,U,P,B=ct.c_void_p,ct.c_int,ct.c_size_t,ct.c_char_p,ct.c_uint32
def fn(name,restype,*argtypes):
 f=getattr(L,'shaderc_'+name)
 f.restype=restype
 f.argtypes=argtypes
 return f
compiler=fn("compiler_initialize",V)()
options=fn("compile_options_initialize",V)()
fn("compile_options_set_target_env",None,V,I,B)(options,0,(1<<22)+(int(args.target_env.split('.')[-1])<<12))
if args.O:fn("compile_options_set_optimization_level",None,V,I)(options,2)
for define in args.D:
 k,sep,v=define.encode().partition(b'=')
 if not sep:v=b'1'
 fn("compile_options_add_macro_definition",None,V,P,U,P,U)(options,k,len(k),v,len(v))
result=fn("compile_into_spv",V,V,P,U,I,P,P,V)(compiler,shader,len(shader),2,str(args.file).encode(),b"main",options)
status=fn("result_get_compilation_status",I,V)(result)
error=fn("result_get_error_message",P,V)(result)
if error:sys.stderr.write(error.decode())
if status==0:
 size=fn("result_get_length",U,V)(result)
 data=fn("result_get_bytes",V,V)(result)
 args.o.write_bytes(ct.string_at(data,size))
fn('result_release',None,V)(result)
fn('compile_options_release',None,V)(options)
fn('compiler_release',None,V)(compiler)
sys.exit(status)
