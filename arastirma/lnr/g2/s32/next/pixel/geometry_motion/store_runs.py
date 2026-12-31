"""Archive only code identities, small fitted weights and anonymized development scores."""
from pathlib import Path
import gzip,json
import gmnet as g,gmtrain as t,train

def export():
    for k in ('models','experiments'):(g.HERE/k).mkdir(exist_ok=True)
    results={}
    for path in sorted((g.WORK/'runs').glob('*/done.json')):
        name=path.parent.name
        model=path.parent/'model.lnr'
        data=json.loads(path.read_bytes())
        if (data['task']!=t.key(data['recipe']) or g.sha(model)!=data['model'] or
            data['log'][-1]['step']!=data['recipe']['args']['steps'] or name!=data['recipe']['args']['name']):
            raise ValueError(name+' identity')
        results[name]=t.summary(data)
        weight=g.HERE/'models'/f'{name}.lnr'
        report=g.HERE/'experiments'/f'{name}.json.gz'
        for f,blob in [(weight,model.read_bytes()),(report,gzip.compress(path.read_bytes(),mtime=0))]:
            if f.exists():
                if f.read_bytes()!=blob:raise ValueError('would replace '+name)
            else:train.write(f,blob)
    train.record(g.HERE/'experiments/dev.json',results)
    return results

def review():
    from frontier import frozen
    rows={}
    for path in sorted((g.HERE/'models').glob('*.lnr')):
        name=path.stem
        q=frozen(name)
        recipe=q['recipe']
        if (g.sha(path)!=q['model'] or g.encode(g.load(path))!=path.read_bytes() or q['task']!=t.key(recipe) or
            recipe['parent']!=g.PARENT_SHA or recipe['args']['name']!=name or
            recipe['args']['steps']!=q['log'][-1]['step']):raise ValueError('task mismatch '+name)
        rows[name]=t.summary(q)
    if rows!=json.loads((g.HERE/'experiments/dev.json').read_bytes()):raise ValueError('inventory mismatch')
    return len(rows)

if __name__=='__main__':print(len(export()),review())
