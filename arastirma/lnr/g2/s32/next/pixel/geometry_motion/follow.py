"""Choose follow-up experiments from development outcomes only."""
from gmtrain import config

def propose(rows):
    def dev(name,k):return rows[name]['dev']['summary'][k]
    def priority(name):
        return sum(dev(name,k)*w for k,w in [('ray_all',1),('ray_moving',1),
            ('ray_metal',.25),('ray_stone',.6),('light_all',1),('light_reverse2',2),('light_forward2',1)])
    first=min(('D05','D06','D07','D07local','D09'),key=priority)
    full=rows[first]['recipe']['args']
    def adapt(name,**kw):
        a=dict(full,**kw)
        a['name']=name
        return a
    if 'D10' not in rows:
        # A weak neutral response in normal lighting calls for explicit low-gap supervision.
        return adapt('D10',trust=.8)
    if 'D11' not in rows:
        return adapt('D11',flags=full['flags']|64)
    if 'D12' not in rows:
        return adapt('D12',scratch=True)
    if 'D13' not in rows:
        return adapt('D13',flags=full['flags']|16,exposure=.5)
    if 'D14' not in rows:
        return adapt('D14',body=.001,stone=1.,metal=.85)
    return None
