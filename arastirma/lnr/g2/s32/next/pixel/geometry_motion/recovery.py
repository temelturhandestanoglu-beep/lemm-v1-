"""Recovery and reproducibility do not use device- or time-dependent state."""
import gmnet as g,gmbank,gmtrain as t,train

def local(name,**kw):
    return t.config(name,15,**dict(dict(steps=1200,lr=.006,body=.002,hidden=24,tail=.5),**kw))
def test():
    tr,dev=map(gmbank.bank,('train','dev'))
    from frontier import guarded
    c=guarded('D25',steps=1200)
    root=g.WORK/'restart25'
    if not (root/'done.json').exists():
        if not (root/'state.pt').exists():t.fit(c,tr,dev,stop=400,folder=root)
        restored=t.fit(c,tr,dev,folder=root)
    else:restored=t.fit(c,tr,dev,folder=root)
    print('restored',restored['resume'],t.summary(restored),flush=True)
    ordinary=t.fit(c,tr,dev)
    if (restored['resume']!=400 or ordinary['resume'] or ordinary['model']!=restored['model'] or
        ordinary['log']!=restored['log'] or ordinary['task']!=restored['task']):raise ValueError('resume')
    train.record(g.WORK/'recovery25.json',dict(interrupted=400,steps=c['steps'],task=ordinary['task'],
        full=ordinary['model'],restart=restored['model'],same_history=True))
    print('uninterrupted',t.summary(ordinary),flush=True)
    for seed in (947,2027):
        c=guarded('D25s'+str(seed),steps=1200,seed=seed)
        print(c['name'],t.summary(t.fit(c,tr,dev)),flush=True)
if __name__=='__main__':test()
