"""Build-time source changes for a private compute-only Mesa 25.2.8 lavapipe tree."""
from pathlib import Path
import sys
import hashlib
import json

TAR='097842f3e49d996868b38688db87b006f7d4541e93ce86d2f341d8b3e7be7c93'
G='src/gallium/auxiliary/gallivm/'
L='src/gallium/drivers/llvmpipe/'
SRC={
 G+'lp_bld_jit_types.c':('879f25968c7f8679f4617dd9598ba422f179b8b7f295570dc24b05e46a195d43',3),
 G+'lp_bld_sample_soa.c':('7c9b80b15872652aa58f73fd1a7122e54fb694150172965fedb5f6e94ab2b83d',0),
 G+'lp_bld_type.h':('3e1b105e93ad51a89c26b797bb42dd2233b0b0d20bb5f0605b5ee76b2b3db8c6',0),
 L+'lp_state_cs.c':('6675c1ece36b60c45727bfaa77802439c457339fcb43a35e81786815ce372339',1),
 L+'lp_texture_handle.c':('7d90880ae3e351cf1e5e731807b11f1124637224fb292848bd43d86ab2a19d5c',6),
}
def ensure(cond,msg):
    if not cond:raise ValueError(msg)

def replace(code,old,new,count=1):
    ensure(code.count(old)==count,old)
    return code.replace(old,new)

def modify(name,code):
    count=SRC[name][1]
    if count:
        return replace(code,'MIN2(lp_native_vector_width / 32, 16)','MIN2(lp_native_vector_width / 32, 32)',count)
    if name.endswith('.h'):
        return replace(code,'#define LP_MAX_VECTOR_WIDTH 512','#define LP_MAX_VECTOR_WIDTH 1024')
    fetch='if (explicit_lod && bld->static_texture_state->target != PIPE_BUFFER) {'
    # A level-zero view has a single legal LOD. Keep the per-lane bounds mask
    # even though we no longer need per-lane vectors of w,h,d,padding.
    code=replace(code,fetch,'''if (explicit_lod && bld->static_texture_state->target != PIPE_BUFFER &&
       bld->static_texture_state->level_zero_only && bld->num_mips == 1) {
      ilevel = first_level;
      if (out_of_bound_ret_zero)
         out_of_bounds = lp_build_cmp(int_coord_bld, PIPE_FUNC_NOTEQUAL, explicit_lod,
                                      int_coord_bld->zero);
   } else '''+fetch)
    mark='   bld.fetch_ms = fetch_ms;'
    return replace(code,mark,'''   if (type.length == 32 && op_type == LP_SAMPLER_OP_FETCH &&
       target != PIPE_BUFFER && static_texture_state->level_zero_only)
      bld.num_mips = bld.num_lods = 1;
'''+mark)

def sha(x):return hashlib.sha256(x).hexdigest()

def run(root):
    root=root.resolve(strict=True)
    ensure(root.name=='mesa-25.2.8' and not root.is_relative_to('/usr') and not root.is_relative_to('/lib'),'private source root')
    ensure(sha(root.with_name(root.name+'.tar.xz').read_bytes())==TAR,'Mesa release')
    pending={}
    for name,(pin,count) in SRC.items():
        f=root/name
        ensure(f.resolve()==f and sha(f.read_bytes())==pin,name)
        pending[f]=modify(name,f.read_text())
    for f,s in pending.items():f.write_text(s)
    return {str(f.relative_to(root)):sha(f.read_bytes()) for f in pending}

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=2))
