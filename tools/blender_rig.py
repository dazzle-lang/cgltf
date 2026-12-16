# Builds what moves in Blender and exports it with Blender's own glTF exporter, as
# tests/rig.glb: a head of shape keys, a body an armature skins, an action that waves its
# arm and smiles, and a camera. The tests read it, so what Blender writes of shape keys,
# skins and animations, and not only what tools/make_fixtures.py writes, is what the
# binding is held to.
#
#   blender --background --factory-startup --python tools/blender_rig.py
#
# Blender is Z-up and glTF Y-up: the exporter writes Blender's (x, y, z) as (x, z, -y).

import math
from pathlib import Path

import bpy

TESTS = Path(__file__).resolve().parent.parent / "tests"

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras,
                   bpy.data.armatures, bpy.data.actions):
    for item in list(collection):
        collection.remove(item)

scene = bpy.context.scene
scene.name = "Rig"
scene.frame_start = 1
scene.frame_end = 25
scene.render.fps = 24
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080


def add(name, data, location):
    o = bpy.data.objects.new(name, data)
    o.location = location
    scene.collection.objects.link(o)
    return o


# A head of three shape keys: Smile lifts its top half a unit, Blink narrows it to half, and
# MouthOpen drops its bottom half a third of a unit, what examples/shapekeys talks with.
bpy.ops.mesh.primitive_cube_add(size=1.0)
cube = bpy.context.active_object
face = cube.data
face.name = "Face"
bpy.data.objects.remove(cube, do_unlink=True)
head = add("Head", face, (3.0, 0.0, 1.0))
# A list of strings, as a script gives one: Blender's UI makes no such property.
head["tags"] = ["boss", "caf\u00e9"]
head.shape_key_add(name="Basis")
smile = head.shape_key_add(name="Smile", from_mix=False)
for v, point in zip(face.vertices, smile.data):
    if v.co.z > 0:
        point.co = (v.co.x, v.co.y, v.co.z + 0.5)
blink = head.shape_key_add(name="Blink", from_mix=False)
for v, point in zip(face.vertices, blink.data):
    point.co = (v.co.x * 0.5, v.co.y, v.co.z)
mouth = head.shape_key_add(name="MouthOpen", from_mix=False)
for v, point in zip(face.vertices, mouth.data):
    if v.co.z < 0:
        point.co = (v.co.x, v.co.y, v.co.z - 0.3)
# Set, or Blender 5.2's exporter writes their weights as 1.
blink.value = 0.0
mouth.value = 0.0

# An armature of two bones, the arm the root's child, and a body of three rings it skins:
# the bottom ring the root's, the top the arm's, the middle half each's.
rig_data = bpy.data.armatures.new("Skeleton")
rig = add("Rig", rig_data, (0.0, 0.0, 0.0))
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
root = rig_data.edit_bones.new("Root")
root.head = (0.0, 0.0, 0.0)
root.tail = (0.0, 0.0, 1.0)
arm = rig_data.edit_bones.new("Arm")
arm.head = (0.0, 0.0, 1.0)
arm.tail = (0.0, 0.0, 2.0)
arm.parent = root
bpy.ops.object.mode_set(mode="OBJECT")

corners = [(-0.25, -0.25), (0.25, -0.25), (0.25, 0.25), (-0.25, 0.25)]
vertices = [(x, y, z) for z in (0.0, 1.0, 2.0) for (x, y) in corners]
faces = []
for ring in range(2):
    for i in range(4):
        a = ring * 4 + i
        b = ring * 4 + (i + 1) % 4
        faces.append((a, b, b + 4, a + 4))
body_mesh = bpy.data.meshes.new("Body")
body_mesh.from_pydata(vertices, [], faces)
body = add("Body", body_mesh, (0.0, 0.0, 0.0))
body.parent = rig
root_group = body.vertex_groups.new(name="Root")
arm_group = body.vertex_groups.new(name="Arm")
root_group.add([0, 1, 2, 3], 1.0, "REPLACE")
root_group.add([4, 5, 6, 7], 0.5, "REPLACE")
arm_group.add([4, 5, 6, 7], 0.5, "REPLACE")
arm_group.add([8, 9, 10, 11], 1.0, "REPLACE")
body.modifiers.new("Armature", "ARMATURE").object = rig

# The actions: Wave turns the arm a quarter around x from frame 1 to 25, and Smiling
# takes the head from no smile to a whole one meanwhile. The exporter writes the head's
# weights as they are on frame 1, which the second sets: none of either.
bone = rig.pose.bones["Arm"]
bone.rotation_mode = "QUATERNION"
bone.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
bone.keyframe_insert("rotation_quaternion", frame=1)
bone.rotation_quaternion = (math.cos(math.pi / 4), math.sin(math.pi / 4), 0.0, 0.0)
bone.keyframe_insert("rotation_quaternion", frame=25)
rig.animation_data.action.name = "Wave"
smile.value = 0.0
smile.keyframe_insert("value", frame=1)
smile.value = 1.0
smile.keyframe_insert("value", frame=25)
face.shape_keys.animation_data.action.name = "Smiling"

camera = bpy.data.cameras.new("Lens")
camera.lens = 50.0
camera.clip_start = 0.1
camera.clip_end = 100.0
add("Eye", camera, (0.0, -10.0, 1.0)).rotation_euler = (math.radians(90.0), 0.0, 0.0)

bpy.ops.export_scene.gltf(filepath=str(TESTS / "rig.glb"), export_format="GLB",
                          export_cameras=True, export_animations=True, export_skins=True,
                          export_morph=True, export_morph_normal=True, export_apply=False,
                          export_yup=True, export_extras=True)
