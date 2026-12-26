"""Compile il.comp with libshaderc. Compare SPIR-V statically, without a GPU.
The main file can be supplied independently. Includes always come from --repo.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

FAST = Path('third_party/mochizuki/windows/shaders/renodx-fast')
V3 = '1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053'
BASE = {'image_reads': 173, 'image_writes': 47, 'barriers': 18, 'math': 1535}
PIN = {'pair_boost.glsl': '05b8f7776b77489f50fffd9c33ed27c3350a2e440dd63d8a8a3c3585924ef7f6'}
def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return path.read_bytes().replace(b'\r\n', b'\n')

def expand(text,fast,files,folder=None):
    # This tree uses only quoted, relative includes. Do not use neighbouring
    # files from a candidate's directory, a product edit might be hidden there.
    def include(m):
        p=((folder or fast)/m[1]).resolve()
        rel=p.relative_to(fast.parent).as_posix()
        content=read(p)
        files[rel]=sha(content)
        if p.name in PIN and files[rel]!=PIN[p.name]: raise ValueError('V3 include changed '+str(p))
        return expand(content.decode('utf8'),fast,files,p.parent)
    return re.sub(r'(?m)^\s*#\s*include\s*"([^"]+)"[^\n]*$',include,text)

class Compiler:
    def __init__(self,library):
        self.lib=l=C.CDLL(library)
        ptr,s,z,i,u=C.c_void_p,C.c_char_p,C.c_size_t,C.c_int,C.c_uint
        def fn(name,ret,*args):
            f=getattr(l,'shaderc_'+name)
            f.argtypes=args; f.restype=ret
            setattr(self,name,f)
        fn('compiler_initialize',ptr)
        fn('compiler_release',None,ptr)
        fn('compile_options_initialize',ptr)
        fn('compile_options_release',None,ptr)
        fn('compile_options_add_macro_definition',None,ptr,s,z,s,z)
        fn('compile_options_set_target_env',None,ptr,i,u)
        fn('compile_options_set_target_spirv',None,ptr,i)
        fn('compile_options_set_optimization_level',None,ptr,i)
        for kind in ('spv','spv_assembly'):
            fn('compile_into_'+kind,ptr,ptr,s,z,i,s,s,ptr)
        fn('result_get_compilation_status',i,ptr)
        fn('result_get_num_warnings',z,ptr)
        fn('result_get_error_message',s,ptr)
        fn('result_get_bytes',ptr,ptr)
        fn('result_get_length',z,ptr)
        fn('result_release',None,ptr)
        for name,ret,args in [
            ('spvParseTargetEnv',C.c_bool,[s,C.POINTER(i)]),
            ('spvContextCreate',ptr,[i]),('spvContextDestroy',None,[ptr]),
            ('spvValidateBinary',i,[ptr,ptr,z,C.POINTER(ptr)]),
            ('spvDiagnosticPrint',i,[ptr]),('spvDiagnosticDestroy',None,[ptr])]:
            f=getattr(l,name)
            f.restype=ret
            f.argtypes=args
    def validate(self,binary):
        env=C.c_int()
        if not self.lib.spvParseTargetEnv(b'vulkan1.3',C.byref(env)):raise ValueError('unsupported target')
        ctx=self.lib.spvContextCreate(env)
        if not ctx:raise MemoryError('SPIR-V Tools context')
        err=C.c_void_p()
        try:
            mod=(C.c_uint32*(len(binary)//4)).from_buffer_copy(binary)
            status=self.lib.spvValidateBinary(ctx,mod,len(mod),C.byref(err))
            if status:
                if err.value:self.lib.spvDiagnosticPrint(err)
                raise ValueError('SPIR-V validation failed ('+str(status)+')')
        finally:
            if err.value:self.lib.spvDiagnosticDestroy(err)
            self.lib.spvContextDestroy(ctx)
    def compile(self,src,defines):
        compiler=self.compiler_initialize()
        opts=self.compile_options_initialize()
        if not opts or not compiler: raise MemoryError('initializing shaderc')
        try:
            self.compile_options_set_target_env(opts,0,(1<<22)|(3<<12)) # Vulkan 1.3
            self.compile_options_set_target_spirv(opts,0x10600)        # SPIR-V 1.6
            self.compile_options_set_optimization_level(opts,0)
            for d in defines:
                b=d.encode()
                self.compile_options_add_macro_definition(opts,b,len(b),b'1',1)
            output=[]
            for fun in [self.compile_into_spv,self.compile_into_spv_assembly]:
                result=fun(compiler,src,len(src),2,b'il.comp',b'main',opts) # GLSL compute
                if not result: raise RuntimeError('no compilation result')
                try:
                    if self.result_get_compilation_status(result) or self.result_get_num_warnings(result):
                        raise ValueError(self.result_get_error_message(result).decode('utf8','replace'))
                    output.append(C.string_at(self.result_get_bytes(result),self.result_get_length(result)))
                finally:
                    self.result_release(result)
            return output
        finally:
            self.compile_options_release(opts)
            self.compiler_release(compiler)

def counts(ops):
    return dict(image_reads=sum(v for k,v in ops.items() if k.startswith(('OpImageRead','OpImageFetch','OpImageSample'))),
        image_writes=ops['OpImageWrite'],barriers=ops['OpControlBarrier']+ops['OpMemoryBarrier'],
        math=sum(ops['Op'+x] for x in 'FAdd FMul FSub Dot FDiv VectorTimesScalar ExtInst'.split()),
        branches=ops['OpBranchConditional'],loads=ops['OpLoad'],stores=ops['OpStore'],
        function_calls=ops['OpFunctionCall'],total=sum(ops.values()))

def inspect(binary,assembly):
    words=struct.unpack('<%dI'%(len(binary)//4),binary)
    if words[0]!=0x07230203 or words[1]!=0x10600:raise ValueError('SPIR-V header')
    pc=5; total=0
    while pc <len(words):
        n=words[pc]>>16
        if n<1 or pc+n>len(words):raise ValueError('SPIR-V truncated')
        total+=1;pc+=n
    text=assembly.decode()
    opcode=re.compile(r'^\s*(?:%\S+\s*=\s*)?(Op\w+)')
    ops=Counter();names={};functions={};here=None;decorations=[]
    for line in text.splitlines():
        m=opcode.match(line)
        if not m:continue
        op=m[1];ops[op]+=1;tokens=line.split()
        if op=='OpName': names[tokens[1]]=line.split('"')[1].split('(')[0]
        if op=='OpFunction':
            here=names.get(tokens[0],tokens[0])
            functions.setdefault(here,Counter())
        if here: functions[here][op]+=1
        if op=='OpFunctionEnd':here=None
        if op=='OpDecorate' and tokens[2] in ['Binding','DescriptorSet','SpecId']:
            decorations.append([tokens[2],names.get(tokens[1],tokens[1]),int(tokens[3])])
        if op=='OpMemberDecorate' and tokens[3]=='Offset' and names.get(tokens[1])=='Push':
            decorations.append(['Push',tokens[2],int(tokens[4])])
    if sum(ops.values())!=total:raise ValueError(('assembly/binary count mismatch',total,sum(ops.values())))
    return dict(sha256=sha(binary),size=len(binary),generator=hex(words[2]),counts=counts(ops),
                interface=sorted(decorations),opcodes=dict(sorted(ops.items())),
                per_function={k:counts(v) for k,v in sorted(functions.items())})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--candidate',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--library',default='libshaderc.so.1')
    p.add_argument('--keep',action='store_true',help='Save SPIR-V and SPIR-V assembly in output folder')
    p.add_argument('--define',action='append',default=[],help='Candidate-only macro, without value')
    a=p.parse_args();fast=(a.repo/FAST).resolve()
    if not all(re.fullmatch('[a-zA-Z_]\\w*',k) for k in a.define):raise ValueError('invalid macro')
    sources={'v3':read(fast/'il.comp')}
    if sha(sources['v3'])!=V3:raise ValueError('unexpected V3 version')
    if a.candidate:sources['candidate']=read(a.candidate)
    a.out.mkdir(exist_ok=True,parents=True)
    compiler=Compiler(a.library)
    report=dict(target='Vulkan 1.3, SPIR-V 1.6, shaderc opt=0, GLSL compute',
                static_only=True,includes={},sources={},comparisons={})
    failures=[]
    for label,raw in sources.items():
        src=expand(raw.decode(),fast,report['includes']).encode()
        tests={}
        report['sources'][label]=dict(input_sha=sha(raw),expanded_sha=sha(src),variants=tests)
        for sade in [True,False]:
            for ga in [False,True]:
                key=('sade' if sade else 'fallback')+('_ga' if ga else '')
                defines=(['LEMMY_SADE'] if sade else [])+(['NR_STYLE_GRADE_CLOSED'] if ga else [])
                if label=='candidate':defines+=a.define
                spv,asm=compiler.compile(src,defines)
                compiler.validate(spv)
                if a.keep:
                    (a.out/(label+'_'+key+'.spv')).write_bytes(spv)
                    (a.out/(label+'_'+key+'.spvasm')).write_bytes(asm)
                curr=tests[key]=inspect(spv,asm)
                curr['defines']=defines
                curr['validation']='spvValidateBinary Vulkan 1.3 passed'
                print(label,key,curr['counts'],flush=True)
                if label=='v3':
                    if key=='sade' and any(curr['counts'][k]!=v for k,v in BASE.items()):
                        failures.append('V3 static counts differ from saved baseline')
                    continue
                before=report['sources']['v3']['variants'][key]
                delta={k:v-before['counts'][k] for k,v in curr['counts'].items()}
                same=curr['sha256']==before['sha256']
                interface=curr['interface']==before['interface']
                report['comparisons'][key]=dict(binary_equal=same,interface_equal=interface,delta=delta)
                if not sade and not same: failures.append(key+' non-Sade binary changed')
                if not interface: failures.append(key+' bindings or specialization changed')
                if any(delta[k] for k in ['image_reads','image_writes','barriers']):
                    failures.append(key+' static image/barrier counts changed')
    report['failures']=failures
    (a.out/'shadercheck.json').write_text(json.dumps(report,indent=2)+'\n')
    if failures:print(failures,file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
