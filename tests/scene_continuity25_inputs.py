"""Deterministic row-major raw Trust textures. Motion is in full-resolution picture pixels."""
from dataclasses import dataclass, field
import struct


@dataclass
class Scene:
    width: int = 31
    height: int = 19
    background: float = .30
    cut: int = 0
    history: int = 1
    depth_both: int = 1
    now: list = field(init=False)
    before: list = field(init=False)
    flow: list = field(init=False)
    depth: list = field(init=False)
    previous_depth: list = field(init=False)

    def __post_init__(self):
        size = self.width * self.height
        self.now = [self.background] * size
        self.before = self.now.copy()
        self.flow = [(0, 0)] * size
        self.depth = [2.] * size
        self.previous_depth = self.depth.copy()

    def at(self, x, y):
        return y * self.width + x

    def patch(self, image, x, y, value):
        for row in range(y-1, y+2):
            start = self.at(x-1, row)
            image[start:start+3] = [value] * 3

    def anchors(self):
        for j in range(3):
            for i in range(3):
                yield int((i + .5) * self.width / 3), int((j + .5) * self.height / 3)

    def encode(self, guard, memory):
        # P followed by t0..t7. Both motion inputs are RGBA16F, depth/luma are R32F.
        if len(memory) != len(self.now):
            raise ValueError("previous mask has the wrong extent")
        constants = struct.pack('<4I4f2I2f5If2I', self.width, self.height, self.width, self.height,
                                .15, 2., .25, .5, 0, self.history, 2., .15,
                                0, 0, self.depth_both, 1, 0, 0., 1, guard)
        motion = b''.join(struct.pack('<4e', x, y, 0, 0) for x, y in self.flow)
        floats = struct.Struct(f'<{len(self.now)}f')
        return b''.join([constants, motion, motion, floats.pack(*self.depth),
                         floats.pack(*self.previous_depth), floats.pack(*self.now),
                         floats.pack(*self.before), memory, struct.pack('<I', self.cut)])


def registration(width, height, center):
    scene = Scene(width, height)
    for index, (x, y) in enumerate(scene.anchors()):
        # The old fractional anchor samples .50 while the loaded anchor texel is .60.
        if width == 24:
            for dx, dy, value in [(-1, -1, .4), (-1, 0, .5), (0, -1, .5)]:
                scene.before[scene.at(x+dx, y+dy)] = value
        else:
            fx = (index % 3 + .5) * width / 3 - .5
            fy = (index // 3 + .5) * height / 3 - .5
            weight = (1 - abs(fx-x)) * (1 - abs(fy-y))
            if weight < .999:
                scene.patch(scene.before, x, y, (.5 - .6 * weight) / (1 - weight))
        scene.before[scene.at(x, y)] = .60
    scene.now = scene.before.copy()
    scene.patch(scene.now, *center, .56)
    return scene


def exposure(gain, moving_smoke):
    scene = Scene()
    scene.now = [gain * value for value in scene.before]
    if moving_smoke:
        accent = .56 if gain > 1 else .155
        scene.patch(scene.before, 20, 12, accent)
        scene.patch(scene.now, 10, 6, accent)
    return scene


def reprojected(gain, anchor_flow):
    scene = Scene()
    for x, y in scene.anchors():
        scene.before[scene.at(x-2, y+1)] = .55
    for y in range(scene.height):
        for x in range(scene.width):
            previous = scene.at(max(x-2, 0), min(y+1, scene.height-1))
            scene.now[scene.at(x, y)] = scene.before[previous] * gain
    scene.patch(scene.now, 10, 6, .56 if gain > 1 else .155)
    scene.flow = [(-4, 2)] * len(scene.now)
    for x, y in scene.anchors():
        scene.flow[scene.at(x, y)] = anchor_flow
    return scene


def wire(picture_dx):
    scene = Scene(background=.12)
    for y in range(2, 17):
        scene.before[scene.at(8, y)] = scene.now[scene.at(10, y)] = .9
    # A fixed reticle drawn into raw luma. No native HUD layer or compositor is involved.
    for image in [scene.now, scene.before]:
        for y in range(4, 16):
            image[scene.at(21, y)] = .9
        for x in range(17, 26):
            image[scene.at(x, 10)] = .9
    scene.flow = [(picture_dx, 0)] * len(scene.now)
    return scene
