import hashlib, math, struct, subprocess, sys
from pathlib import Path

exe, model = (Path(a).resolve() for a in sys.argv[1:3])
want = "e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b"
if hashlib.sha256(model.read_bytes()).hexdigest() != want:
    raise ValueError("Özgün S32 bekleniyor")
w = h = 48
n = w*h
def probe(dx=0, dy=0, pattern=False):
    x = []
    for j in range(h):
        for i in range(w):
            a, b = i-dx, j-dy
            v = (0.8 if a >= 24 else 0.1)
            if pattern:
                v = (0.8 if a >= 24 + (b % 7) - 3 else 0.1) + (b % 4)*0.02
            x.extend([v]*3)
    src = struct.pack("<%df" % (3*n), *x)
    cmd = [str(exe), str(model), str(w), str(h), "layers"]
    raw = subprocess.run(cmd, input=src, stdout=subprocess.PIPE, check=True).stdout
    if len(raw) != 4*n*(32+32+3+3):
        raise ValueError("Ara tensör boyutu")
    values = struct.unpack("<%df" % (70*n), raw)
    if not all(map(math.isfinite, values)):
        raise ValueError("Sonlu olmayan değer")
    delta, y = values[-6*n:-3*n], values[-3*n:]
    x32 = struct.unpack("<%df" % (3*n), src)
    return tuple(a+b for a,b in zip(x32, delta)), y

def rgb(arr, i, j):
    k = 3*(j*w+i)
    return tuple(round(t, 7) for t in arr[k:k+3])

pre, post = probe()
for i in (16, 22, 23, 24, 25, 32):
    print("x", i, "önce", rgb(pre,i,24), "sonra", rgb(post,i,24))
ref = probe(pattern=True)[1]
worst = 0.0
for dy in range(4):
    for dx in range(4):
        test = probe(dx,dy,True)[1]
        worst = max(worst, max(abs(ref[3*(j*w+i)+c]-test[3*((j+dy)*w+i+dx)+c])
            for j in range(6,39) for i in range(6,39) for c in range(3)))
print("16 konumda hizalı iç bölgenin en büyük farkı", worst)
