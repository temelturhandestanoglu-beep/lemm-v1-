"""One byte-checked candidate specification shared by standalone and game paths."""
from pathlib import Path
import hashlib,json,math,re,struct,os,tempfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
EV=HERE/'evidence'
WORK=ROOT/'.work/s32'
BASE='f22f7fc394428e389619bf3a7afce9844f100c01'
ORIGINAL='e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b'
def digest(b):
    return hashlib.sha256(b).hexdigest()
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):
    return json.loads(Path(path).read_bytes())
def encode(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def atomic(path,v):
    path=Path(path)
    if path.is_symlink():raise ValueError('symlink')
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(json.dumps(v,ensure_ascii=False,allow_nan=False,indent=2).encode()+b'\n')
        f.flush()
        os.fsync(f.fileno())
    Path(f.name).replace(path)
def parse(data):
    if len(data)<20:raise ValueError('short')
    magic,v,w,n,expected=struct.unpack('<4s4I',data[:20])
    if magic!=b'LNG2' or v!=2 or w not in (8,16,32) or n!=9*w*w+32*w+3 or len(data)!=20+n*4:
        raise ValueError('invalid spatial architecture')
    check=2166136261
    for byte in data[20:]:check=((check^byte)*16777619)&0xffffffff
    if check!=expected or any(not math.isfinite(t) or abs(t)>8 for t in struct.unpack('<%df'%n,data[20:])):
        raise ValueError('corrupt weights')
    return dict(sha256=digest(data),format='LNG2-2',width=w,params=n,layout='OIHW f32le',
        layers=[[w,3,3,3],[w,w,3,3],[3,w,1,1]],color='linear Rec.709 [0,1]',history=False,
        input='RGB sRGB8, before HUD',precision='FP32',activation='ReLU, ReLU, residual, clamp')
def pin_header(model_path,label):
    if not re.fullmatch(r'[a-zA-Z0-9_.-]{1,40}',label):raise ValueError('label')
    data=Path(model_path).read_bytes()
    record=parse(data)
    values=',\n'.join(','.join(str(v) for v in data[j:j+32]) for j in range(0,len(data),32))
    return '''#pragma once
#include <fstream>
#include <cstring>
#include <stdexcept>
#include <vector>
inline constexpr const char* lnr_label="%s";
inline constexpr const char* lnr_sha="%s";
inline constexpr unsigned char lnr_expected[]={
%s};
inline void require_model(const char* file) {
    std::ifstream in(file,std::ios::binary);
    if (!in) throw std::runtime_error("missing model");
    std::vector<unsigned char> data(sizeof(lnr_expected));
    if (!in.read((char*)data.data(),data.size()) || in.peek()!=EOF)
        throw std::runtime_error("model length");
    if (std::memcmp(data.data(),lnr_expected,data.size()))
        throw std::runtime_error("wrong model bytes");
}
'''%(label,record['sha256'],values)
def candidate(name):
    catalog=read(HERE/'models/catalog.json')
    if name not in catalog:raise ValueError('unregistered candidate '+name)
    record=catalog[name]
    path=ROOT/record['file']
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT):raise ValueError('candidate path')
    actual=parse(path.read_bytes())
    if any(record.get(k)!=v for k,v in actual.items()) or record['name']!=name:raise ValueError('wrong candidate')
    if name=='s32' and actual['sha256']!=ORIGINAL:raise ValueError('expected original')
    return record,path
def record(name,path,parent,commit):
    return dict(parse(path.read_bytes()),name=name,file=path.relative_to(ROOT).as_posix(),parent=parent,
                source_commit=commit,fg=False,profile='Original',toggle='F3',default_on=False)
