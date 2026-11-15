#!/usr/bin/env python3
"""Compile real guide conversion/lifetime code; only D3D allocation/compiler/dispatch boundary modeled."""
from pathlib import Path
import argparse, subprocess,json,re,hashlib
ROOT=Path(__file__).resolve().parents[1]
def method(text,marker):
 start=text.index(marker);end=text.index('{',start)+1;level=1
 while level:level+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 source=ROOT/'OptiScaler/dlssnr/backend/MochizukiGuides.h';text=source.read_text();body=method(text,'class MochizukiGuides')+';'
 build_stub='    void Build(){root = new ID3D12RootSignature; pipeline = new ID3D12PipelineState;'+('heap = new ID3D12DescriptorHeap;' if 'DescriptorHeap> heap;' in body else '')+'}'
 body=body.replace(method(body,'    void Build()'),build_stub)
 pre=(ROOT/'OptiScaler/dlssnr/amd/AmdPreSr.h').read_text()
 depth_read=method(pre,'inline DXGI_FORMAT DepthReadFormat(')
 read_format=method(pre,'inline DXGI_FORMAT ReadFormat(')
 runtime_copy=method((ROOT/'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text(),'void CopyToBuffer(')
 tokens=sorted({'D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL','DXGI_FORMAT_R24G8_TYPELESS','DXGI_FORMAT_R24_UNORM_X8_TYPELESS','DXGI_FORMAT_R16G16_FLOAT'} | set(re.findall(r'\b(?:D3D12_[A-Z0-9_]+|DXGI_FORMAT_[A-Z0-9_]+)\b',body+depth_read+read_format+runtime_copy))-{'D3D12_RESOURCE_DESC','D3D12_HEAP_PROPERTIES','D3D12_RESOURCE_BARRIER','D3D12_RESOURCE_STATES','D3D12_DESCRIPTOR_HEAP_DESC','D3D12_SHADER_RESOURCE_VIEW_DESC','D3D12_UNORDERED_ACCESS_VIEW_DESC','D3D12_BOX','D3D12_TEXTURE_COPY_LOCATION'})
 # Real bitflags used by Prepare must have independent bits; UNKNOWN is zero.
 constants='\n'.join(f'constexpr unsigned {t}={0 if t=="DXGI_FORMAT_UNKNOWN" else (1<<20 if t=="D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE" else (1<<21 if t=="D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS" else (1<<22 if t=="D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL" else i+1)))};' for i,t in enumerate(tokens))
 fixture=Path(__file__).with_name('mochizuki_guides_155_fixture.cpp.in').read_text().replace('// @@CONSTANTS@@',constants).replace('// @@CLASS@@',body).replace('// @@DEPTH_READ@@',depth_read).replace('// @@READ_FORMAT@@',read_format).replace('// @@RUNTIME_COPY@@',runtime_copy)
 if 'void Submitted(' in body:fixture='#define GUIDE_LEASES\n'+fixture
 unit=a.out/'guides.cpp';unit.write_text(fixture);binary=a.out/'guides';cmd=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(unit),'-o',str(binary)]
 build=subprocess.run(cmd,capture_output=True,text=True);(a.out/'compile.log').write_text(build.stdout+build.stderr);run=subprocess.run([str(binary)],capture_output=True,text=True) if not build.returncode else None
 output=run.stdout+run.stderr if run else build.stdout+build.stderr;print(output,end='');(a.out/'run.log').write_text(output);passed=not build.returncode and not run.returncode
 (a.out/'results.json').write_text(json.dumps({'passed':passed,'build_command':cmd,'build_exit_code':build.returncode,'run_exit_code':run.returncode if run else None,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'runtime_copy_sha256':hashlib.sha256(runtime_copy.encode()).hexdigest(),'scope':'Production guide conversion/lifetime, depth read formats and runtime CopyToBuffer; D3D compiler/allocation/dispatch/copy boundaries modeled','windows_executed':False,'gpu_executed':False},indent=2)+'\n');return int(not passed)
if __name__=='__main__':raise SystemExit(main())
