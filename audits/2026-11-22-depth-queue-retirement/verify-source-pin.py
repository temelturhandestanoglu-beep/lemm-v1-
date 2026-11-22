#!/usr/bin/env python3
"""Zero-dependency byte checks before running the controlled negative fixture."""
import hashlib, json, pathlib, sys

def digest(blob):return hashlib.sha256(blob).hexdigest()

def method(blob):
    start=blob.index(b'    void Retire(ID3D12CommandQueue* q, std::vector<IUnknown*>& objects)')
    brace=blob.index(b'{',start)
    n=0
    for i in range(brace,len(blob)):
        if blob[i]==123:n+=1
        elif blob[i]==125:
            n-=1
            if n==0:return blob[start:i+1]
    raise ValueError('Unterminated method')

def main():
    if len(sys.argv)!=2:
        sys.stderr.write('Usage: python3 verify-source-pin.py /source/OptiScaler/dlssnr/amd/Dx12SceneDepth.h\n');return 2
    source=pathlib.Path(sys.argv[1]).read_bytes()
    fixture=pathlib.Path(__file__).with_name('queue-switch-retirement-repro.cpp').read_bytes()
    extracted=method(source)
    values={
        'source_sha256':digest(source),
        'method_sha256':digest(extracted),
        'fixture_sha256':digest(fixture),
        'method_is_exact_substring':extracted in fixture,
    }
    expected={
        'source_sha256':'85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d',
        'method_sha256':'3e2b3dad35159d339865ab969657dc32f180d3759a39db07faea3bd1f8a34275',
        'fixture_sha256':'836799fd85aecd570cda4ce1a9909a06c39b81b946da511edb079faa1c1b2b04',
        'method_is_exact_substring':True,
    }
    ok=values==expected
    print(json.dumps({'pin_valid':ok,**values},sort_keys=True))
    return 0 if ok else 17

if __name__=='__main__':sys.exit(main())
