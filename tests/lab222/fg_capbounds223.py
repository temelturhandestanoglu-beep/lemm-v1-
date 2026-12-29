"""Check FPS acceptance against a separate Python binary32 oracle and exercise the accepted values."""
import argparse
import hashlib
import math
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from fg_interval223 import FILES, source
from fg_three223 import digest, dump, revisions


def stream():
    # Keep subnormals and signed zero in Python, independent of C++ fast-math flags.
    def value(bits):
        return struct.unpack('<f',struct.pack('<I',bits))[0]
    boundary=struct.unpack('<f',struct.pack('<f',.01))[0]
    rng=random.Random(223032)
    edges=[0,1,0x007fffff,0x00800000,0x7f7fffff,0x7f800000,0x7f800001,0x7fc00000,0x7fffffff]
    pivot=struct.unpack('<I',struct.pack('<f',.01))[0]
    edges.extend(range(pivot-32,pivot+33))
    edges.extend(struct.unpack('<I',struct.pack('<f',x))[0] for x in (0.001,0.0001,1,30,59.94,60,144,240,360,480))
    data=bytearray()
    def emit(bits):
        x=value(bits)
        data.extend(struct.pack('<IB',bits,math.isfinite(x) and (x==0 or x>=boundary)))
    for b in edges:
        emit(b)
        emit(b|0x80000000)
    for _ in range(1000000):
        emit(rng.getrandbits(32))
    return data


BODY=r"""
int main(){
    static_assert(std::endian::native==std::endian::little && sizeof(float)==4);
    auto& s=State::Instance();
    FG fg{false,0};
    s.current=&fg;s.activeFgOutput=FGOutput::Other;
    activeOutput=LowLatencyMode::FpsLimiter;
    uint32_t bits;
    uint8_t expected;
    unsigned count=0,accepted=0,checks=0;
    while(fread(&bits,4,1,stdin)==1){
        assert(fread(&expected,1,1,stdin)==1);
        const float fps=std::bit_cast<float>(bits);
        ++count;
        if(PassStrengthIni::ValidCap(fps)!=bool(expected)){
            fprintf(stderr,"cap acceptance mismatch %08x\n",bits);return 1;
        }
        if(!expected)continue;
        ++accepted;
        auto base=native(fps);
        setFPSLimit(fps);
        assert(base==_minimumIntervalUs && base<=100000000u);
        checks+=2;
        for(unsigned n=0;n<8;n++){
            fg.n=n;
            auto actual=target(true,fps);
            uint64_t goal=uint64_t(base)*(n+1);
            if(goal!=actual){
                fprintf(stderr,"interval mismatch %08x %u %lu %u\n",bits,n+1,goal,actual);return 2;
            }
            ++checks;
        }
    }
    printf("%u %u %u\n",count,accepted,checks);
}
"""


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision',help='full candidate SHA')
    parser.add_argument('output',type=Path)
    parser.add_argument('--cxx',choices=('g++','clang++'),default='g++')
    args=parser.parse_args()
    rev=revisions(args.revision)[-1]
    data=stream()
    info={'revision':rev,'script':digest(Path(__file__)),'seed':223032,
          'compiler':subprocess.check_output([args.cxx,'--version'],text=True).splitlines()[0],
          'inputs_sha256':hashlib.sha256(data).hexdigest(),'trials':[]}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for file in FILES:
            path=root/'OptiScaler'/file
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(subprocess.check_output(['git','show',rev+':OptiScaler/'+file]))
        program=root/'bounds.cpp'
        program.write_text(source(root).split('int main(')[0]+BODY)
        info['source_sha256']=digest(program)
        info['parser_sha256']=digest(root/'OptiScaler/PassStrengthIni.h')
        for opts in (['-O1'],['-O2','-ffast-math']):
            flags=[args.cxx,'-std=c++20',*opts,'-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all']
            subprocess.run([*flags,'bounds.cpp','-o','bounds'],cwd=root,check=True)
            observed=subprocess.check_output(['./bounds'],cwd=root,input=data).decode().split()
            count,valid,checks=map(int,observed)
            assert count*5==len(data) and valid==sum(data[4::5]) and checks==valid*10
            info['trials'].append({'flags':flags,'exe_sha256':digest(root/'bounds'),
                                   'total':count,'accepted':valid,'interval_checks':checks})
            print(rev,*opts,count,valid,checks)
    dump(args.output,info)


if __name__=='__main__':
    main()
