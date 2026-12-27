"""PRISM37 input generator. Importing this module creates no image, coordinate or mask."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
PLAN = D/"PRISM37-PLAN.md"
PLAN_PIN = "238a99a92284780d46d31758fb18064a83ab5f114d99dc1045ed42e5fb9c3a77"
W, H, AGES, MARGIN = 368, 208, 6, 5
RATES = (30, 60)
CASES = tuple(f"{side}/{colour}/{guide}" for side in ("normal", "mirror")
              for colour in ("rgb", "bgr") for guide in ("exact", "spill"))
GROUPS = ("phase1", "phase5", "fixed", "pulse", "hair", "plant", "background", "line",
          "dark", "light", "even", "odd", "near", "far", "would_edit")
# Base, warm ink, green ink on dark and light. Then the two occluders.
PALETTE = ((13, 18, 26), (249, 173, 84), (67, 245, 137),
           (238, 233, 222), (97, 42, 9), (11, 91, 43), (87, 39, 224), (221, 72, 143))
# Tile, radius in eighths, ink index, vertices in pixels. Later lines win ties.
PATHS = (
    (0, 3, 1, ((3, 3), (9, 11), (10, 20), (5, 29), (4, 36), (8, 45))),
    (0, 5, 2, ((11, 3), (16, 10), (17, 20), (12, 32), (14, 39), (21, 45))),
    (0, 5, 1, ((19, 2), (24, 9), (25, 17), (20, 27), (19, 34), (25, 43))),
    (0, 3, 2, ((25, 2), (29, 11), (28, 20), (24, 32), (29, 40))),
    (1, 5, 2, ((13, 46), (16, 35), (15, 25), (19, 14), (17, 4))),
    (1, 3, 1, ((16, 36), (8, 34), (3, 26), (11, 30), (16, 36))),
    (1, 3, 2, ((16, 30), (24, 27), (29, 19), (21, 22), (16, 30))),
    (1, 3, 1, ((16, 22), (8, 17), (4, 8), (13, 14), (16, 22))),
    (1, 3, 1, ((19, 15), (26, 11), (28, 4), (21, 9), (19, 15))),
    (1, 5, 2, ((18, 10), (13, 6), (12, 2))),
)


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def length(fps):
    _require(fps in RATES, "frame rate")
    return 13 if fps == 30 else 25


def cases(fps):
    length(fps)
    return CASES


def parts(case):
    _require(case in CASES, "unknown case")
    return tuple(case.split("/"))


def _integer(value):
    a = np.asarray(value)
    _require(a.dtype.kind in "iu", "integer coordinates")
    return a.astype(np.int64, copy=False)


def tick(fps, t):
    a = _integer(t)
    _require(np.all((a >= 0) & (a < length(fps))), "frame")
    return a*(2 if fps == 30 else 1)


def _camera(q):
    return np.minimum(q, 6)-np.clip(q-10, 0, 4)


def camera(fps, t):
    return _camera(tick(fps, t))


def screen_x(fps, case, x, t):
    """World column to screen column. The two integer arguments may broadcast."""
    side, _, _ = parts(case)
    a = _integer(x)
    _require(np.all((0 <= a) & (a < W)), "world x")
    raw = (a-camera(fps, t)) % W
    return W-1-raw if side == "mirror" else raw


def _origin(q):
    c, u = int(_camera(q)), min(q, 14)
    return (0, 74*8+66*u-6*c, 294*8-62*u-2*c)


def _segments():
    for shape, r, ink, points in PATHS:
        for (x, y), (a, b) in zip(points, points[1:]):
            yield shape, r, ink, x*8, y*8, a*8, b*8


def _capsule(x, y, x0, y0, x1, y1, radius):
    """Squared point/segment distance compared by exact integer cross products."""
    u, v = x-x0, y-y0
    dx, dy = x1-x0, y1-y0
    dot, norm = u*dx+v*dy, dx*dx+dy*dy
    return np.where(dot <= 0, u*u+v*v <= radius**2,
                    np.where(dot >= norm, (x-x1)**2+(y-y1)**2 <= radius**2,
                             (u*dy-v*dx)**2 <= radius**2*norm))


def _offsets():
    sample = np.arange(16, dtype=np.int64)
    return 1+2*(sample % 4), 1+2*(sample//4)


def _tiles():
    sx, sy = _offsets()
    x = 8*np.arange(64, dtype=np.int64)[None, :, None]
    y = 8*np.arange(48, dtype=np.int64)[:, None, None]+sy
    ink = np.zeros((2, 48, 64, 16), np.uint8)
    for j, phase in enumerate((1, 5)):
        for shape, radius, color, x0, y0, x1, y1 in _segments():
            hit = _capsule(x % 256+sx-phase, y, x0, y0, x1, y1, radius)
            ink[j][hit & (x//256 == shape)] = color
    return ink


@lru_cache(maxsize=1)
def _ground():
    y, x = np.indices((H, W), dtype=np.int32)
    active = (8 <= y) & (y < H-8)
    lane = (y-8)//48
    phase = lane % 2
    pulse = active & (lane >= 2)
    dark = (x//64) % 2 == 0
    hair = (x//32) % 2 == 0
    ink = _tiles()[phase, (y-8) % 48, x % 64]
    ink[~active] = 0
    line = (ink != 0).any(-1)
    masks = dict(line=line, background=active & ~line, hair=line & hair, plant=line & ~hair,
                 dark=active & dark, light=active & ~dark, phase1=active & (phase == 0),
                 phase5=active & (phase == 1), fixed=active & ~pulse, pulse=pulse)
    palette = ink+3*(~dark[..., None]).astype(np.uint8)
    for a in (*masks.values(), palette):
        a.flags.writeable = False
    return palette, masks


def line_masks():
    """World [y,x] booleans. Both exterior margins are outside every detail group."""
    return _ground()[1].copy()


def _occluders(q):
    _, a, b = _origin(q)
    sx, sy = _offsets()
    x = np.arange(W, dtype=np.int64)[None, :, None]*8+sx
    y = np.arange(H, dtype=np.int64)[:, None, None]
    # Local vertical coordinate in each repeated 48-row panel.
    v = ((y-8) % 48)*8+sy-192
    u, w = x-a, x-b
    active = (y >= 8) & (y < H-8)
    near = active & (abs(v) <= 160) & (u >= -96) & (u <= 144) & ((u <= 48) | ((v+160) % 64 < 32))
    leaf = (w >= -176) & (w < -48) & (8*abs((v+48) % 96-48) <= 3*(w+176))
    far = active & (abs(v) <= 160) & (((w >= -48) & (w <= 96)) | leaf)
    return near, far & ~near


def _winner(near, far):
    """Indices 0 = ground, 1 = comb, 2 = leaf. Ties prefer the nearer surface."""
    ground = 16-near-far
    return np.where((near >= ground) & (near >= far), 1, np.where(far >= ground, 2, 0)).astype(np.uint8)


def _encode(sums, pulse):
    return ((sums*np.where(pulse[..., None], 3, 4)+32)//64).astype(np.uint8)


@lru_cache(maxsize=32)
def _raster(q, event):
    """World RGB, dominant layer and top occluder from a single exact supersample grid."""
    ink, masks = _ground()
    if event:
        a, b = _occluders(q)
        ink = np.where(a, 6, np.where(b, 7, ink))
        near = a.sum(-1, dtype=np.int32)
        far = b.sum(-1, dtype=np.int32)
        winner = _winner(near, far)
        covered = np.where(near > 0, 1, np.where(far > 0, 2, 0)).astype(np.uint8)
    else:
        winner = covered = np.zeros((H, W), np.uint8)
    sums = np.asarray(PALETTE, np.uint8)[ink].sum(-2, dtype=np.int32)
    rgb = _encode(sums, masks["pulse"] & (6 <= q < 10))
    for a in (rgb, winner, covered):
        a.flags.writeable = False
    return rgb, winner, covered


def _q(fps, t):
    q = tick(fps, t)
    _require(np.ndim(q) == 0, "single frame")
    return min(14, int(q))


def _history(fps, t):
    q = _q(fps, t)
    p = _q(fps, max(0, int(t)-1))
    return p, q


def _spill(prev, current):
    return (prev != 0) & (current == 0)


def support(fps, case, t):
    """Eligible world addresses under EITHER guide. No edits in the exact stream."""
    parts(case)
    p, q = _history(fps, t)
    return _spill(_raster(p, True)[1], _raster(q, True)[2])


def _format(rgb, chosen, guide, shifts, roll, mirror, bgr):
    h, w = chosen.shape
    c = np.full((h, w, 4), 255, np.uint8)
    c[..., :3] = rgb[..., ::-1] if bgr else rgb
    z = np.array([.875, .25, .5], "<f4")[chosen]
    m = np.zeros((h, w, 2), "<f2")
    dx = np.asarray(shifts, dtype=np.int32)[guide]
    m[..., 0] = (-dx if mirror else dx)/8
    moved = [np.roll(a, -roll, axis=1) for a in (c, m, z)]
    return tuple(np.ascontiguousarray(a[:, ::-1] if mirror else a) for a in moved)


def planes(fps, case, t, event=True):
    """A single screen-space RGBA8, backward RG16F pixel motion and R32F depth triple."""
    side, color, mode = parts(case)
    _require(isinstance(event, (bool, np.bool_)), "event")
    p, q = _history(fps, t)
    rgb, winner, covered = _raster(q, bool(event))
    guide = winner
    if event and mode == "spill":
        prev = _raster(p, True)[1]
        guide = np.where(_spill(prev, covered), prev, winner)
    c = int(_camera(q))
    shifts = [8*(c-int(_camera(p)))+a-b for a, b in zip(_origin(p), _origin(q), strict=True)]
    return _format(rgb, winner, guide, shifts, c, side == "mirror", color == "bgr")


@lru_cache(maxsize=2)
def layers(fps):
    covered = np.stack([_raster(_q(fps, t), True)[2] for t in range(length(fps))])
    covered.flags.writeable = False
    return covered


def _addresses(covered, margin, ages):
    frames, h, w = covered.shape
    last = np.where(covered != 0, np.arange(frames)[:, None, None], -1).max(0)
    around = np.lib.stride_tricks.sliding_window_view(last, (5, 5)).max((-1, -2))
    keep = (last >= 0) & (last < frames-ages)
    keep[2:-2, 2:-2] &= around == last[2:-2, 2:-2]
    keep[:margin] = keep[-margin:] = False
    keep[:, :margin] = keep[:, -margin:] = False
    y, x = np.nonzero(keep)
    return np.column_stack((x, y, last[y, x]+1)).astype("<i4")


@lru_cache(maxsize=2)
def _coordinates(fps):
    xyz = _addresses(layers(fps), MARGIN, AGES)
    _require(len(xyz) > 1000, "six-age cohort")
    xyz.flags.writeable = False
    return xyz


def coordinates(fps, case):
    parts(case)
    length(fps)
    return _coordinates(fps)


def groups(fps, case):
    x, y, t = coordinates(fps, case).T
    before = layers(fps)[t-1, y, x]
    labels = line_masks()
    out = {k: labels[k][y, x] for k in GROUPS[:10]}
    hit = np.zeros(len(t), bool)
    for i in np.unique(t):
        ix = t == i
        hit[ix] = support(fps, case, i)[y[ix], x[ix]]
    out.update(even=t % 2 == 0, odd=t % 2 == 1, near=before == 1, far=before == 2, would_edit=hit)
    return out


def _pairs(xyz, masks, axis, h, w):
    _require(axis in ("x", "y"), "axis")
    x, y, t = xyz.T
    addr = np.full((h, w), -1, "<i4")
    addr[y, x] = np.arange(len(x), dtype="<i4")
    j = addr[y+int(axis == "y"), x+int(axis == "x")]
    i = np.flatnonzero((j >= 0) & (t == t[j]))
    j = j[i]
    pairs = np.column_stack((i, j)).astype("<i4")
    same = (masks["dark"][i] == masks["dark"][j]) & ((y[i]-8)//48 == (y[j]-8)//48)
    dark = same & masks["dark"][i] & masks["background"][i] & masks["background"][j]
    line = same & (masks["line"][i] ^ masks["line"][j])
    directed = pairs[line].copy()
    reverse = masks["line"][j[line]]
    directed[reverse] = directed[reverse, ::-1]
    return dict(all=pairs, line=directed, dark=pairs[dark])


def detail_pairs(fps, case, axis):
    """Same-start right/down pairs. The line subset is oriented ink first."""
    return _pairs(coordinates(fps, case), groups(fps, case), axis, H, W)


def check_masks(fps, case):
    """Post-freeze only. These checks return no selected output values."""
    bits = layers(fps)
    _require(not bits[:, :, :38].any() and not bits[:, :, 330:].any(), "quiet strip")
    xyz = coordinates(fps, case)
    x, y, t = xyz.T
    _require(np.all(np.diff(y*W+x) > 0) and min(t) >= 1 and max(t)+AGES <= length(fps), "address order")
    sx = screen_x(fps, case, x, t+np.arange(AGES)[:, None])
    _require(sx.min() >= MARGIN and sx.max() < W-MARGIN, "screen margin")
    _require(np.all(bits[t-1, y, x] != 0), "last cover")
    for frame, layer in enumerate(bits):
        opened = t <= frame
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                _require(not layer[y[opened]+dy, x[opened]+dx].any(), "not clear")
    # Check projection and displacement on the true eligible subset, not just guide hashes.
    side, color, _ = parts(case)
    for i, layer in enumerate(bits):
        exact = planes(fps, f"{side}/{color}/exact", i)[1]
        spill = planes(fps, f"{side}/{color}/spill", i)[1]
        cols = screen_x(fps, case, np.arange(W), i)
        altered = np.any(exact[:, cols] != spill[:, cols], axis=2)
        eligible = support(fps, case, i)
        _require(np.array_equal(altered, eligible), "guide support")
        _require(not (eligible & (layer != 0)).any(), "covered guide")
        if i == 0 or int(tick(fps, i)) > 14:
            _require(not exact.any() and not spill.any(), "resting motion")
    masks = groups(fps, case)
    _require(tuple(masks) == GROUPS and all(v.shape == t.shape and v.dtype == bool for v in masks.values()),
             "group identity")
    for keys in (("phase1", "phase5"), ("fixed", "pulse"), ("hair", "plant", "background"),
                 ("near", "far"), ("dark", "light"), ("even", "odd")):
        _require(np.all(sum(masks[k].astype(int) for k in keys) == 1), "group partition")
    return True


_CPP = r"""
static_assert(W==368 && H==208 && Length==@LENGTH@);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr int rate37=@RATE@;
int case37=-1;
void set37(int k){
    if(k<0 || k>=8)throw std::runtime_error("PRISM37 case");
    case37=k;
}
int tick37(int i){
    if(i<0 || i>=int(Length))throw std::runtime_error("PRISM37 frame");
    return (60/rate37)*i;
}
int camTick37(int q){return std::min(q,6)-std::clamp(q-10,0,4);}
int camera37(int i){return camTick37(tick37(i));}
int screen37(int x,int i){
    if(x<0 || x>=int(W) || case37<0)throw std::runtime_error("PRISM37 projection");
    int a=(x+int(W)-camera37(i))%int(W);
    return case37>=4?int(W)-1-a:a;
}
int origin37(int k,int q){
    int c=camTick37(q),u=std::min(q,14);
    return k==1?74*8+66*u-6*c:(k==2?294*8-62*u-2*c:0);
}
constexpr int palette37[][3]={@PALETTE@};
constexpr int path37[][7]={@SEGMENTS@};
bool inside37(int x,int y,const int* p){
    long long u=x-p[3],v=y-p[4],dx=p[5]-p[3],dy=p[6]-p[4],r=p[1];
    long long dot=u*dx+v*dy,norm=dx*dx+dy*dy;
    if(dot<=0)return u*u+v*v<=r*r;
    if(dot>=norm)return (x-p[5])*(x-p[5])+(y-p[6])*(y-p[6])<=r*r;
    long long cross=u*dy-v*dx;
    return cross*cross<=r*r*norm;
}
struct Tile37{
    uint8_t ink[2][48][64][16]{};
    Tile37(){
        for(int f=0;f<2;f++)for(int y=0;y<48;y++)for(int x=0;x<64;x++)for(int j=0;j<16;j++){
            int a=8*(x%32)+1+2*(j%4)-(1+4*f),b=8*y+1+2*(j/4);
            for(const auto& p:path37)if(x/32==p[0] && inside37(a,b,p))ink[f][y][x][j]=uint8_t(p[2]);
        }
    }
};
struct Cell37{
    uint8_t rgb[3]{};
    uint8_t owner=0,covered=0;
};
std::vector<Cell37> grid37(int q,bool event){
    static const Tile37 tile;
    const int a=origin37(1,q),b=origin37(2,q);
    std::vector<Cell37> pixels(W*H);
    for(int y=0;y<int(H);y++){
        const bool active=y>=8 && y<int(H)-8;
        const int lane=active?(y-8)/48:0,local=active?(y-8)%48:0;
        const int light=lane>=2 && q>=6 && q<10 ? 3:4;
        for(int x=0;x<int(W);x++){
            auto& pixel=pixels[y*W+x];
            int nearCount=0,farCount=0,s[3]={};
            for(int j=0;j<16;j++){
                int px=8*x+1+2*(j%4),v=local*8+1+2*(j/4)-192;
                int u=px-a,w=px-b;
                int id=3*((x/64)%2)+(active?tile.ink[lane%2][local][x%64][j]:0);
                if(event && active && std::abs(v)<=160){
                    if(u>=-96 && u<=144 && (u<=48 || (v+160)%64<32)){
                        ++nearCount;id=6;
                    }else if((w>=-48 && w<=96) || (w>=-176 && w<-48 &&
                              8*std::abs((v+240)%96-48)<=3*(w+176))){
                        ++farCount;id=7;
                    }
                }
                for(int k=0;k<3;k++)s[k]+=palette37[id][k];
            }
            int back=16-nearCount-farCount;
            pixel.owner=nearCount>=back && nearCount>=farCount?1:(farCount>=back?2:0);
            pixel.covered=nearCount?1:(farCount?2:0);
            for(int k=0;k<3;k++)pixel.rgb[k]=uint8_t((light*s[k]+32)/64);
        }
    }
    return pixels;
}
const std::vector<Cell37>& raster37(int q,bool event){
    static std::vector<Cell37> cache[2][15];
    auto& v=cache[event?1:0][std::min(q,14)];
    if(v.empty())v=grid37(std::min(q,14),event);
    return v;
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned i,bool front){
    if(case37<0 || i>=Length)throw std::runtime_error("PRISM37 order");
    int q=tick37(int(i)),p=tick37(i?int(i)-1:0);
    int dc=camTick37(q)-camTick37(p);
    auto& now=raster37(q,front);
    auto& before=raster37(p,front);
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        int j=y*int(W)+x,sx=screen37(x,int(i));
        const auto& px=now[j];
        int guide=px.owner;
        if(front && (case37&1) && !px.covered && before[j].owner)guide=before[j].owner;
        int dx=8*dc+origin37(guide,p)-origin37(guide,q);
        if(case37>=4)dx=-dx;
        uint8_t colour[4]={px.rgb[0],px.rgb[1],px.rgb[2],255};
        if(case37&2)std::swap(colour[0],colour[2]);
        _Float16 motion[2]={static_cast<_Float16>(dx/8.f),static_cast<_Float16>(0)};
        float depth=px.owner==1?.25f:(px.owner==2?.5f:.875f);
        std::memcpy(c.mapped+y*c.pitch+4*sx,colour,4);
        std::memcpy(m.mapped+y*m.pitch+4*sx,motion,4);
        std::memcpy(z.mapped+y*z.pitch+4*sx,&depth,4);
    }
}
"""


def _literal(rows):
    return ",\n".join("{"+",".join(str(i) for i in row)+"}" for row in rows)


def scene(fps):
    """Literal C++20 for a host that supplies Frame, W, H, Length and standard headers."""
    n = length(fps)
    return (_CPP.replace("@LENGTH@", str(n)).replace("@RATE@", str(int(fps)))
            .replace("@PALETTE@", _literal(PALETTE)).replace("@SEGMENTS@", _literal(_segments())))


def plan():
    """Static identities only. This routine never instantiates any scene or raster."""
    _require(sha256(PLAN.read_bytes()).hexdigest() == PLAN_PIN, "plan")
    return dict(name="PRISM37", strength=3., sizes=[W, H], ages=AGES, margin=MARGIN,
                order=list(CASES), groups=list(GROUPS), lengths={str(k): length(k) for k in RATES},
                frames_per_method_net=2*len(CASES)*sum(length(k) for k in RATES),
                calls_per_method_net=2*len(CASES)*sum(length(k)+1 for k in RATES),
                plan_sha256=PLAN_PIN, scene_sha256={str(k): sha256(scene(k).encode()).hexdigest() for k in RATES},
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
