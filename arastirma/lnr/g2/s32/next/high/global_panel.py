"""Version 13. Evaluate the original 32x32 meter on the full source, then the central 96x96."""
import hashlib
import subprocess as sp
import numpy as np


def specialize(source):
    def change(a,b):
        nonlocal source
        if source.count(a)!=1:
            raise ValueError('Unexpected CPU source '+a)
        source=source.replace(a,b)
    change('std::vector<V> src(n),out(n),delta(n);',
           'std::vector<V> src(n),out(96*96),delta(96*96);')
    change('std::vector<float> first(n*c),second(n*c);',
           'std::vector<float> first(96*96*c),second(96*96*c);')
    # Keep all taps, the global pass and both experts unchanged. Only restrict output coordinates.
    change('for(int j=0;j<h;j++)for(int i=0;i<w;i++){', '''if(w<96||h<96||argc!=4)throw std::runtime_error("panel size");
        std::cout.write(reinterpret_cast<const char*>(&ratio),sizeof(ratio));
        const int top=h/2-48,left=w/2-48;
        for(int j=top;j<top+96;j++)for(int i=left;i<left+96;i++){''')
    change('int idx=j*w+i;','int idx=(j-top)*96+i-left;')
    change('auto x=src[idx];','auto x=src[j*w+i];')
    return source


def predict(home,linear,full=False):
    h,w,_=linear.shape
    raw=sp.check_output([home/('cpu' if full else 'center'),home/'weights.lnr',str(w),str(h)],
                        input=linear.astype('<f4',copy=False).tobytes(),timeout=30)
    y=np.frombuffer(raw,dtype='<f4')
    if not np.isfinite(y).all() or y.min()<0 or y.max()>1:
        raise ValueError('Nonfinite or out-of-range output')
    if full:
        return y.reshape(h,w,3)[h//2-48:h//2+48,w//2-48:w//2+48]
    return float(y[0]),y[1:].reshape(96,96,3)


def compile_check(home):
    path=home/'runtime/center.cpp'
    cpp=specialize((home/'runtime/cpu.cpp').read_text())
    path.write_text(cpp)
    sp.run(['g++','-std=c++17','-O3','-ffp-contract=off',path,'-o',home/'center'],
           cwd=home,check=True)
    # Same local 168x168 region, two different outer regions. A crop-only call cannot distinguish them.
    rng=np.random.default_rng(2027)
    local=rng.random((168,168,3),dtype=np.float32)
    rows=[]
    for r in (.02,.92):
        field=np.full((233,311,3),r,dtype=np.float32)
        field[32:200,71:239]=local
        ratio,region=predict(home,field)
        target=predict(home,field,full=True)
        equal=bool(np.array_equal(target,region))
        if not equal:
            raise ValueError('Full CPU vs specialized CPU mismatch')
        rows.append(dict(outside=r,ratio=ratio,bitwise_equal=equal,
                         target=hashlib.sha256(target.tobytes()).hexdigest()))
    return dict(script=hashlib.sha256(cpp.encode()).hexdigest(),cpu=hashlib.sha256((home/'center').read_bytes()).hexdigest(),
                original_frame=[311,233],rows=rows,
                responds_to_context=rows[0]['ratio']!=rows[1]['ratio'] and rows[0]['target']!=rows[1]['target'])


def measure(home,x,y):
    from game.proof import floats,codes
    linear=floats(np.arange(256,dtype=np.uint8))[x[:,:,:3]]
    ratio,estimate=predict(home,linear)
    h,w=linear.shape[:2]
    ref=y[h//2-48:h//2+48,w//2-48:w//2+48,:3]
    delta=np.abs(ref.astype('i2')-codes(estimate))
    return int(delta.max()),ratio
