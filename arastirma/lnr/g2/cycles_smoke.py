"""Run with blender --background --factory-startup --python-exit-code 1 -P cycles_smoke.py -- OUT."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
work = Path(__file__).resolve().parent/".work"
if not out.is_relative_to(work) or work.is_symlink():
    raise ValueError("Destination must be under .work")
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.cycles.seed = 62000
scene.cycles.use_denoising = False
scene.render.resolution_x, scene.render.resolution_y = 40, 40
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"
scene.render.threads_mode = "FIXED"
scene.render.threads = 1
bpy.ops.object.camera_add(location=(3., -5., 2.8))
cam = bpy.context.object
scene.camera = cam
cam.rotation_euler = (Vector((0.,0.,.7))-cam.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.mesh.primitive_plane_add(size=20)
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0,0,1))
obj = bpy.context.object
mat = bpy.data.materials.new("test ceramic")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (.55,.2,.07,1)
obj.data.materials.append(mat)
bpy.ops.object.light_add(type="AREA", location=(-1.,-2.,5.))
light = bpy.context.object.data
light.energy = 380
records = {}
for name, bounces, size, rough in (("x", 0, .15, .8), ("t", 4, 2., .28)):
    scene.cycles.max_bounces = bounces
    light.shape, light.size = "DISK", size
    bsdf.inputs["Roughness"].default_value = rough
    file = out/(name+".png")
    scene.render.filepath = str(file)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(file))
    assert tuple(image.size) == (40,40) and max(image.pixels[:][0::4]) > .01
    records[name] = dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                         bounces=bounces, light_size=size, roughness=rough)
assert records["x"]["sha256"] != records["t"]["sha256"]
with (out/"cycles.json").open("x") as fp:
    json.dump(dict(blender=bpy.app.version_string, engine=scene.render.engine,
                   device=scene.cycles.device, samples=scene.cycles.samples,
                   seed=scene.cycles.seed, resolution=[40,40], images=records), fp, indent=2)
