"""Compare the binary cap predicate to the actual Config and Apply Limit branches with runtime inputs."""
import argparse
import math
from pathlib import Path
import subprocess
import tempfile

from fg_three223 import cut,digest,dump,revisions,text
from fg_interval223 import FILES,source


def code(root):
    ui=text(root/'OptiScaler/menu/menu_common.cpp')
    apply=cut(ui,'        if (ImGui::Button("Apply Limit")','        ImGui::SameLine')
    program=source(root).split('int main(')[0]
    program=program.replace('    } FramerateLimit;',r"""
        void operator=(float f){loaded=f;}
    } FramerateLimit;""")
    return program+r"""
#include <cstring>
namespace ImGui {
    bool Button(const char*){return true;}
}
static float _limitFps;
__attribute__((noinline)) bool direct(float value){return PassStrengthIni::ValidCap(value);}
__attribute__((noinline)) bool apply(){
    auto config=Config::Instance();
    config->FramerateLimit.loaded.reset();
"""+apply+r"""
    return config->FramerateLimit.loaded.has_value();
}
int main(int argc,char** argv){
    auto cfg=Config::Instance();
    for(int i=1;i<argc;++i){
        cfg->token=argv[i];
        float value;
        auto first=cfg->token.data(),last=first+cfg->token.size();
        auto rc=std::from_chars(first,last,value);
        assert(rc.ec==std::errc{} && rc.ptr==last);
        auto parsed=PassStrengthIni::Parse(cfg->token,true);
        cfg->load();
        auto selected=cfg->FramerateLimit.loaded;
        auto target=FrameLimit::targetFps();
        _limitFps=value;
        bool menu=apply();
        auto after=FrameLimit::targetFps();
        printf("%s %08x %d %d %d %08x %d %08x\n",argv[i],std::bit_cast<uint32_t>(value),direct(value),
               int(bool(parsed)),int(bool(selected)),std::bit_cast<uint32_t>(target),menu,std::bit_cast<uint32_t>(after));
    }
}
"""


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('output',type=Path)
    parser.add_argument('--cxx',choices=('clang++','g++'),default='clang++')
    args=parser.parse_args()
    rev=revisions(args.revision)[-1]
    inputs=['0','-0','1e-45','-1e-45','1e-40','1.1754942e-38','1.1754944e-38','0.0001','0.009999999',
            '0.01','0.010000001','60','144','59.94','NaN','inf','-inf']
    result={'revision':rev,'script_sha256':digest(Path(__file__)),
            'compiler':subprocess.check_output([args.cxx,'--version'],text=True).splitlines()[0],'trials':[]}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for file in (*FILES,'menu/menu_common.cpp'):
            path=root/'OptiScaler'/file
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(subprocess.check_output(['git','show',rev+':OptiScaler/'+file]))
        program=root/'routes.cpp'
        program.write_text(code(root))
        result['source_sha256']=digest(program)
        result['parser_sha256']=digest(root/'OptiScaler/PassStrengthIni.h')
        for opts in ([],['-ffast-math']):
            flags=[args.cxx,'-std=c++20','-O2',*opts]
            subprocess.run([*flags,'routes.cpp','-o','routes'],cwd=root,check=True)
            output=subprocess.check_output(['./routes',*inputs],cwd=root,text=True)
            rows=[]
            for token,line in zip(inputs,output.splitlines(),strict=True):
                key,bits,direct,parsed,loaded,target,menu,after=line.split()
                assert token==key
                valid=math.isfinite(float(token)) and (float(token)==0 or float(token)>=.01)
                rows.append({'token':token,'bits':bits,'expected':int(valid),'direct':int(direct),
                             'parsed':int(parsed),'loaded':int(loaded),'target':target,'menu':int(menu),'after':after})
            errors={k:sum(row[k]!=row['expected'] for row in rows) for k in ('direct','parsed','loaded','menu')}
            print(flags,errors,flush=True)
            result['trials'].append({'flags':flags,'exe_sha256':digest(root/'routes'),'rows':rows,'errors':errors})
    dump(args.output,result)
    return int(any(any(row['errors'].values()) for row in result['trials']))


if __name__=='__main__':
    raise SystemExit(main())
