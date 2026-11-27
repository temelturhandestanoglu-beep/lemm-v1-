#!/usr/bin/env python3
"""Exercise actual FlowIo ownership transfers with real allocation failures.

Production make/retire and surface cleanup loops are extracted verbatim. The
actual nr::gpu::Uses header supplies Ticket-vector copy/move behavior. Graphics
allocation is a counted boundary; no Windows, GPU, driver or completion runs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE = 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiComposition110.hpp'
GPU = 'third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp'


def method(text, marker, semicolon=False):
    start = text.index(marker)
    end, depth = text.index('{', start) + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    if semicolon:
        if text[end] != ';':
            raise ValueError('Expected declaration terminator')
        end += 1
    return text[start:end]

PREFIX = r'''
#include <array>
#include <cstdlib>
#include <cstdio>
#include <cstdint>
#include <memory>
#include <new>
#include <string>
#include <vector>
#include <type_traits>
#define NR_EMBEDDED_OWNER 1
#include "third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp"
static int fail_after=0,allocations=0;
void* operator new(std::size_t size){
 if(fail_after && ++allocations==fail_after)throw std::bad_alloc();
 if(auto p=std::malloc(size))return p;throw std::bad_alloc();
}
void operator delete(void* p)noexcept{std::free(p);}
void operator delete(void* p,std::size_t)noexcept{std::free(p);}
using VkFormat=int;using VkCommandBuffer=int;
constexpr int VK_FORMAT_R16G16B16A16_SFLOAT=1,VK_FORMAT_R32G32B32A32_SFLOAT=2,
 VK_FORMAT_R32_SFLOAT=3,VK_FORMAT_R32G32_SFLOAT=4,VK_FORMAT_R16G16_SFLOAT=5,VK_FORMAT_R16_SFLOAT=6;
constexpr int VK_IMAGE_LAYOUT_UNDEFINED=0,VK_IMAGE_LAYOUT_GENERAL=1,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT=1,
 VK_PIPELINE_STAGE_ALL_COMMANDS_BIT=2,VK_ACCESS_MEMORY_READ_BIT=1,VK_ACCESS_MEMORY_WRITE_BIT=2;
std::array<bool,32> live{};unsigned next_image=1;
unsigned live_count(){unsigned n=0;for(bool b:live)n+=b;return n;}
namespace nr{
struct ColourFrame{unsigned image=0;};
namespace wilsjo2{
enum class Fmt{kFrame,kHalf,kF32,kR32F,kRG32F,kRG16F,kOther};
struct Surf{void*h=nullptr;explicit operator bool()const{return h;}};
struct FlowIo{virtual Surf make(Fmt,uint32_t,uint32_t,bool)=0;virtual void retire(Surf&)=0;virtual~FlowIo()=default;};
}}
namespace nrvk{struct Context{
 struct Image{unsigned handle=0;int layout=0;};
 Image image(uint32_t,uint32_t,VkFormat,bool){unsigned id=next_image++;live[id]=true;return {id,0};}
 void destroy(Image& im){if(im.handle)live[im.handle]=false;im={};}
};}
namespace mochi110{nr::ColourFrame frame(const nrvk::Context::Image& i){return {i.handle};}}
template<class...T>void ImageBarrier(T...){}
struct ProductRuntime{
 struct{int colour_format=1;}networkConfig;
 nrvk::Context composition;nr::gpu::Uses compositionUses;
@SURFACE@
@RETIRED@
 std::vector<Retired>retired;std::vector<std::unique_ptr<Surface>>surfaces;
 void CleanupSurfaces(){
@CLEANUP@
 }
};
static_assert(std::is_nothrow_move_constructible_v<std::unique_ptr<ProductRuntime::Surface>>);
static_assert(std::is_nothrow_move_constructible_v<nr::gpu::Uses>);
static_assert(std::is_nothrow_move_constructible_v<ProductRuntime::Retired>);
struct FlowIo:nr::wilsjo2::FlowIo{
 using Surface=ProductRuntime::Surface;
 ProductRuntime&r_;int cmd_=1;FlowIo(ProductRuntime&r):r_(r){}
'''

MAIN = r'''
};
int main(int argc,char**argv){
 if(argc!=3)return 2;const std::string op=argv[1];const int fail=std::atoi(argv[2]);
 ProductRuntime p;FlowIo io(p);nr::wilsjo2::Surf s;bool caught=false;
 if(op=="retire"){
  s=io.make(nr::wilsjo2::Fmt::kFrame,32,32,true);
  // Real Uses copy allocates its real Ticket vector. No completion function is
  // called; the null Ticket is only payload for testing allocation ownership.
  p.compositionUses.tickets.emplace_back();
 }
 allocations=0;fail_after=fail;
 try{if(op=="make")s=io.make(nr::wilsjo2::Fmt::kFrame,32,32,true);else io.retire(s);}
 catch(const std::bad_alloc&){caught=true;}
 fail_after=0;
 unsigned active=0,nulls=0,retired=0;
 for(const auto&v:p.surfaces){if(v)++active;else++nulls;}
 for(const auto&v:p.retired)if(v.surface)++retired;
 const unsigned orphaned=live_count()-active-retired;
 bool good=!nulls&&!orphaned;
 if(fail)good&=caught;
 if(op=="retire"&&caught)good&=s.h&&active==1&&retired==0;
 if(op=="make"&&caught)good&=active==0&&retired==0;
 bool retried=!caught,cleaned=false;
 if(good){
  // Retry on the same owner after memory pressure ends; never erase a leaked
  // handle to manufacture recovery on the original failing implementation.
  try{
   if(caught){
    if(op=="make")s=io.make(nr::wilsjo2::Fmt::kFrame,32,32,true);
    else io.retire(s);
    retried=true;
   }
   if(op=="make")io.retire(s);
   good&=!s&&p.surfaces.empty()&&p.retired.size()==1&&p.retired[0].surface;
   if(op=="retire")good&=p.retired[0].uses.tickets.size()==1;
   p.CleanupSurfaces();
   cleaned=live_count()==0&&p.surfaces.empty()&&p.retired.empty();good&=retried&&cleaned;
  }catch(...){good=false;}
 }
 std::printf("op=%s fail_alloc=%d caught=%u first_active=%u first_null_slots=%u first_retired=%u orphaned_images=%u retried=%u cleaned=%u passed=%u windows=false gpu=false real_Uses=true\n",
  op.c_str(),fail,unsigned(caught),active,nulls,retired,orphaned,unsigned(retried),unsigned(cleaned),unsigned(good));
 return good?0:1;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    if out == root or out.is_relative_to(root):
        parser.error('--out must be outside the source tree')
    out.mkdir(parents=True, exist_ok=True)
    source = (root / SOURCE).read_text()
    make = method(source, '        nr::wilsjo2::Surf make(')
    retire = method(source, '        void retire(')
    surface = method(source, '    struct Surface {', True)
    retired = method(source, '    struct Retired {', True)
    release = method(source, '    void ReleaseComposition()')
    cleanup = release[release.index('        for (auto& s : surfaces)'):release.index('        composition.destroy(networkInput)')]
    body = (PREFIX.replace('@SURFACE@', surface).replace('@RETIRED@', retired)
            .replace('@CLEANUP@', cleanup) + make + retire + MAIN)
    cpp, binary = out / 'composition-ownership.cpp', out / 'composition-ownership'
    cpp.write_text(body)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-pie', '-no-pie', '-pthread', '-I' + str(root), str(cpp), '-o', str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    records = []
    if compiled.returncode:
        print(compiled.stdout + compiled.stderr)
    else:
        for operation in ('make', 'retire'):
            for failure in (0, 1, 2):
                result = subprocess.run([str(binary), operation, str(failure)], capture_output=True,
                                        text=True, timeout=10,
                                        env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
                log = result.stdout + result.stderr
                (out / f'{operation}-{failure}.log').write_text(log)
                records.append({'operation': operation, 'fail_allocation': failure,
                                'exit_code': result.returncode, 'output': log})
                print(operation, failure, result.returncode, log.rstrip())
    passed = not compiled.returncode and len(records) == 6 and all(not r['exit_code'] for r in records)
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True)
    report = {'passed': passed, 'source_commit': head.stdout.strip() if not head.returncode else None,
              'source_sha256': {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in (SOURCE, GPU)},
              'extracted_sha256': {name: hashlib.sha256(value.encode()).hexdigest() for name, value in
                                  [('make', make), ('retire', retire), ('Surface', surface), ('Retired', retired), ('cleanup', cleanup)]},
              'fixture_sha256': hashlib.sha256(body.encode()).hexdigest(), 'compile_command': command,
              'compile_exit': compiled.returncode, 'cases': records,
              'windows_executed': False, 'gpu_executed': False, 'leak_sanitizer_executed': False,
              'boundaries': 'Actual make/retire, Surface/Retired and surface cleanup loops; real Uses and std::vector/std::unique_ptr; counted graphics allocation; no completion functions called'}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not passed)


if __name__ == '__main__':
    raise SystemExit(main())
