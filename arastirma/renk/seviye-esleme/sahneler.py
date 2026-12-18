"""Test scenes for the level-match research, built from the World at War capture of 11 Dec 2026
(Lemmylevni-Kareler.7z, not in the repository: game frames). Pass the extracted folder to scenes()."""
import os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
import sim


def load(folder, p, size=(1280, 720)):
    return np.asarray(Image.open(os.path.join(folder, p)).convert('RGB').resize(size, Image.LANCZOS), np.float32) / 255


def sky(h, w, seed=3):
    rng = np.random.default_rng(seed)
    yy = np.linspace(0, 1, h)[:, None]
    base = 245 - 70 * yy                      # bright at the top, ~175 at the horizon
    cloud = gaussian_filter(rng.standard_normal((h, w)), 18); cloud /= cloud.std()
    v = np.clip(base + 12 * cloud, 0, 255) / 255
    rgb = np.stack([v * .93, v * .97, v * 1.0], -1)
    return np.clip(rgb, 0, 1).astype(np.float32)


def grey(x, keep=.35, tint=(.006, .012)):
    """Call of Duty 2-like near-grey, warm-tinted version of a scene (C ~0.01-0.03)."""
    L = sim.lab(sim.s2l(x)); L[..., 1] = L[..., 1] * keep + tint[0]; L[..., 2] = L[..., 2] * keep + tint[1]
    return sim.l2s(np.clip(sim.unlab(L), 0, 1)).astype(np.float32)


def scenes(folder):
    mid = load(folder, '20261211-023713-derinlik/renk-000.png')
    fog = gaussian_filter(mid, (4, 4, 0))
    fog = (23 / 255 + 0.30 * fog + 0.15 * (mid - fog)).astype(np.float32)   # smooth haze, floor ~24, little texture
    out = (24 / 255 + 0.8 * mid).astype(np.float32)
    s = sky(720, 1280)
    m = np.zeros((720, 1280, 1), np.float32); m[:300] = 1
    m = gaussian_filter(m, (6, 6, 0))
    outdoor = (m * s + (1 - m) * out).astype(np.float32)
    return {'waw-indoor': mid, 'waw-fog24': fog, 'waw-outdoor-sky': outdoor,
            'cod2-grey-indoor': grey(mid), 'cod2-grey-sky': grey(outdoor)}
