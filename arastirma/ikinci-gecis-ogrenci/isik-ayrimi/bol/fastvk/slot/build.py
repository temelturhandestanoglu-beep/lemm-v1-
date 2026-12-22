"""Pre-specialize the exact fixed push constants used in the small Vulkan replay."""
import os,subprocess,sys,re,pathlib
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
tool=Path(os.environ.get('TOOL','/tmp/vktools'))
glslc=os.environ.get('GLSLC',str(tool/'glslc'))
def compile_shader(src,name):
    Path(name+'.comp').write_text(src)
    subprocess.run([glslc,'-I../../orig','-I'+os.environ.get('STYLE_INCLUDE','/tmp/mochi'),'-O','--target-env=vulkan1.2',name+'.comp','-o',name+'.spv'],check=True)
    print(name,Path(name+'.spv').stat().st_size,flush=True)
def build(arm):
    s=Path('../../'+arm+'.comp').read_text().replace('../rdna4/include/','')
    base=1|8|64|128|524288|1048576|33554432
    for id in [0,1,2,3,4,6]:
        if id==6 and arm!='ortak':continue
        step=id-2 if id in (2,3) else id
        flags={0:base|2|536870912,1:64|65536|(16 if arm=='ortak' else 0),2:0,3:0,4:base,6:64}[id]|268435456
        fstr=f'{flags}u' if id!=6 else f'({flags}u|(pc.flags&16u))'
        constants={'n':'2u','size':'uvec2(256u,256u)','mbase':'uvec2(0u)','mgrid':'uvec2(256u,256u)','mscale':'vec2(1.0)','strength_delta':'0.0','k0':'0.02','k1':'0.06','flags':fstr}
        src=s.replace('layout(constant_id = 0) const uint kStep = 0xFFFFu;',f'const uint kStep = {step}u;')
        src=re.sub(r'\bpc\.(\w+)',lambda m:constants.get(m[1],m[0]),src)
        src=src.replace('#version 460','#version 460\n#extension GL_EXT_control_flow_attributes : require')
        src=src.replace('for (uint i = 0u; i < 2u; ++i)','[[unroll]] for (uint i = 0u; i < 2u; ++i)').replace('for (uint i = 0u; i < tiles; ++i)','[[unroll]] for (uint i = 0u; i < tiles; ++i)')
        for slot in range(2):
            compile_shader(src.replace('pc.slot',str(slot)+'u'),f'{arm}.{id+7*slot}')
for arm in sys.argv[1:] or ['ortak','sade','bolgesel']:build(arm)
s=Path(os.environ.get('IL_PP','/tmp/ilsource/il_pp.comp')).read_text()
compile_shader(s.replace('pc.mode','1u').replace('pc.flags','0u'),'pp')
subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-fPIC','-shared','-O2','-I'+os.environ.get('VULKAN_INCLUDE',str(tool/'include')),'driver.cpp','-o','tmp.so','-l:libvulkan.so.1'],check=True)
Path('tmp.so').replace('libinterleaved.so')
