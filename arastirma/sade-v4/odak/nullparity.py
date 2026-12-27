"""Use all five original precision banks unchanged for the four restricted models."""
from pathlib import Path
from hashlib import sha256
_base=Path(__file__).resolve().parent
src=(_base/'bandparity.py').read_bytes()
assert sha256(src).hexdigest()=='a4f54ab3d67e7227f6da499f6de83151cbb7e92a143d1df539520378c546b14f'
code=src.decode()
start=code.index('def inputs():')
end=code.index('def subtotals(')
code=code[:start]+'''def inputs():
    import bandparity as band
    hashes=band.inputs()
    for k,key in [('test','bandparity'),('candidate','bandmodel'),('shader','bandshader')]:
        hashes[key]=hashes.pop(k)
    for k,path in [('test','nullparity.py'),('candidate','nullmodel.py'),('shader','nullshader.py'),
                   ('nullplan','nullplan.py'),('projection','evidence/sensitivity.json'),
                   ('band_record','evidence/parity_band.json')]:
        hashes[k]=sha(HERE/path)
    return hashes


'''+code[end:]
for a,b in [('import bandmodel as model','import nullmodel as model'),
            ('("sector","canal","ellipse","quartz")','("basalt","lumen","helium","horizon")'),
            ('HERE/"bandshader.py",tmp','HERE/"nullshader.py",tmp'),
            ('evidence/parity_band.json").write_text','evidence/parity_nullspace.json").write_text')]:
    assert code.count(a)==1
    code=code.replace(a,b)
exec(compile(code,__file__,'exec'))
