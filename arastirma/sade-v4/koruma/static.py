from pathlib import Path
import json,subprocess,sys,tempfile,hashlib
h=Path(__file__).resolve().parent
out={}
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    repo=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else h.parents[2]
    subprocess.run([sys.executable,'-B',str(h/'make.py'),tmp],cwd=repo,check=True)
    for f in sorted(root.glob('*.comp')):
        p=h/'static'/f.stem/'shadercheck.json'
        if '--build' in sys.argv:
            subprocess.run([sys.executable,'-B',str(h/'shadercheck.py'),'--repo',str(repo),'--candidate',str(f),'--out',str(p.parent)],check=True)
        r=json.loads(p.read_text())
        assert not r['failures'] and r['sources']['candidate']['input_sha']==hashlib.sha256(f.read_bytes()).hexdigest()
        for key,s in r['comparisons'].items():
            assert s['interface_equal']
            if key.startswith('fallback'):assert s['binary_equal']
            for k in ['image_reads','image_writes','barriers']:assert s['delta'][k]==0
        for name,z in r['sources'].items():
            label=f.stem if name=='candidate' else name
            out[label]={k:v['counts'] for k,v in z['variants'].items()}
assert len(out)==10
(h/'evidence/static.json').write_text(json.dumps(out,indent=2)+'\n')
print({k:s['sade']['math'] for k,s in out.items()})
