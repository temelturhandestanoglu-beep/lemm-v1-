"""Repeat five original precision banks without changing inputs or tolerance."""
from pathlib import Path
from hashlib import sha256
_base=Path(__file__).resolve().parent
src=(_base/'bandparity.py').read_bytes()
assert sha256(src).hexdigest()=='a4f54ab3d67e7227f6da499f6de83151cbb7e92a143d1df539520378c546b14f'
code=src.decode()
start=code.index('def inputs():')
end=code.index('def subtotals(')
code=code[:start]+'''def inputs():
    import nullparity as parent
    hashes=parent.inputs()
    for k,key in [('test','nullparity'),('candidate','nullmodel'),('shader','nullshader')]:
        hashes[key]=hashes.pop(k)
    for k,path in [('test','gapparity.py'),('candidate','gapmodel.py'),('shader','gapshader.py'),
                   ('gapplan','gapplan.py'),('coefficients','evidence/gapfit.json'),
                   ('parent_record','evidence/parity_nullspace.json')]:
        hashes[k]=sha(HERE/path)
    return hashes


'''+code[end:]
for a,b in [('import bandmodel as model','import gapmodel as model'),
            ('("sector","canal","ellipse","quartz")','("zircon","opal","galena","umber")'),
            ('HERE/"bandshader.py",tmp','HERE/"gapshader.py",tmp'),
            ('evidence/parity_band.json").write_text','evidence/parity_gap.json").write_text')]:
    assert code.count(a)==1
    code=code.replace(a,b)
exec(compile(code,__file__,'exec'))
