"""Compare the two released GoruntuKoruma headers on controlled, artificial NR inputs."""
from pathlib import Path
import csv
import hashlib
import subprocess
import sys
import tempfile

import numpy as np

WIDTH, HEIGHT, FRAMES = 320, 192, 16
Y, X = np.indices((HEIGHT, WIDTH))


def scene(t):
    # Stationary overlays on top of a fast pan. Reveal the wall in frame 9.
    stripe = (X+37*t) % 83
    base = np.clip(12+stripe*1.6+Y*.3, 0, 255)
    a = np.stack((base, base*.8, 245-base), axis=2)
    a[:47, :132] = (7, 8, 9)
    a[9:45:2, 64:127] = (18, 20, 19)
    a[(Y<52) & (X>=150) & ((X+t*4)%9==0)] = (245, 245, 240)
    a[(Y>=53) & (Y<115) & (X<80) & ((3*X+Y+7*t)%11<2)] = (30, 16, 4)
    a[60:116, 90:140] = (170, 157, 151)
    if t < 9:
        a[57:120, 86:145] = (8, 13, 10)
    a[(Y>114) & (Y<157) & (X>195) & (X<205+2*(Y-114))] = (63, 65, 71)
    if t == 11:
        a = a + 90
    if t == 13:
        a[(X-240)**2+(Y-85)**2 < 35**2] = (255, 175, 48)
    a[26:39, 215:291] = (20, 20, 25)
    a[28:37, 217:290:3] = (22, 213, 243)
    a[95, 152:169] = a[87:104, 160] = (255, 251, 238)
    a[163:182, 76:244] = (0, 0, 0)
    a[166:179, 80:239:4] = (236, 236, 236)
    return np.rint(a.clip(0, 255)).astype('uint8')


def rgba(rgb):
    return np.dstack((rgb,np.full((HEIGHT,WIDTH), 255, np.uint8))).tobytes()


def main(old, new, target):
    boxes = dict(dark=(0,47,0,62),texture=(9,45,64,127),line=(0,23,150,315),
                 hair=(53,115,0,80),reveal=(60,116,90,140),gun=(114,158,193,300),
                 hud=(26,39,215,291),cross=(87,104,152,169),subtitle=(163,182,76,244),
                 flash=(47,121,195,294),pan=(0,HEIGHT,0,WIDTH))
    frames = np.stack([scene(t) for t in range(FRAMES)])
    # A reproducible imperfect NR answer. No NN, driver timing or game inference.
    altered = np.rint(frames*.9 + np.concatenate([frames[:1],frames[:-1]])*.1).astype('uint8')
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for n, exe in enumerate([old, new]):
            d = root/str(n)
            d.mkdir()
            for i in range(FRAMES):
                (d/f'giris-{i:03}.rgba').write_bytes(rgba(frames[i]))
                (d/f'nr-{i:03}.rgba').write_bytes(rgba(altered[i]))
            subprocess.run([exe, d, str(WIDTH), str(HEIGHT), str(FRAMES),'1','1','1','0','10'],
                           check=True, timeout=240)
            raw = b''.join((d/f'cikis-{i:03}.f16').read_bytes() for i in range(FRAMES))
            out = np.frombuffer(raw, np.float16).reshape(FRAMES, HEIGHT, WIDTH, 4).astype(float)
            if not np.isfinite(out).all():
                raise ValueError('invalid pixels')
            print('RGBA16F', n, hashlib.sha256(raw).hexdigest())
            if n == 0:
                reference = raw
            else:
                mismatch = raw != reference
        for name, (y,z,x,w) in boxes.items():
            sample = out[:, y:z, x:w, :3]*255
            original = frames[:, y:z, x:w].astype(float)
            residual = sample - original
            for i, a in enumerate(sample):
                dx = np.abs(np.diff(a,axis=1)).mean()
                base = np.abs(np.diff(original[i],axis=1)).mean()
                change = None if not i else np.abs(residual[i]-residual[i-1]).max()
                rows.append([name,i,np.abs(residual[i]).mean(),np.abs(residual[i]).max(),
                             change,dx-base,np.abs(residual[i].mean((0,1))).max()])
        with target.open('x', encoding='utf8',newline='') as f:
            writer=csv.writer(f,lineterminator='\n')
            writer.writerow(['roi','frame','mae','max_abs','max_residual_change','x_detail_delta','max_channel_bias'])
            for row in rows:
                writer.writerow([round(x,5) if isinstance(x,float) else x for x in row])
                print('ROI',','.join('' if x is None else f'{x:.5f}' if isinstance(x,float) else str(x) for x in row))
        if mismatch:
            raise ValueError('different historical output')
        print('PASS matching pairs',len(rows),FRAMES*WIDTH*HEIGHT)


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
