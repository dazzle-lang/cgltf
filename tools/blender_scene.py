# Builds a level in Blender and exports it with Blender's own glTF exporter, as a game's
# would be: tests/blender.glb, everything in one file, and tests/blender/level.gltf, its
# buffers and its image in files beside it. The tests read both, so what Blender writes,
# and not only what tools/make_fixtures.py writes, is what the binding is held to.
#
#   blender --background --factory-startup --python tools/blender_scene.py
#
# Blender is Z-up and glTF Y-up: the exporter writes Blender's (x, y, z) as (x, z, -y).

import math
from pathlib import Path

import bpy

TESTS = Path(__file__).resolve().parent.parent / "tests"

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.images):
    for item in list(collection):
        collection.remove(item)

scene = bpy.context.scene
scene.name = "Level"
scene["gravity"] = -9.8


def material(name, color, image=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.6
    if image is not None:
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def add(name, data, location, collection=scene.collection):
    o = bpy.data.objects.new(name, data)
    o.location = location
    collection.objects.link(o)
    return o


def cube_mesh(name, size=1.0):
    bpy.ops.mesh.primitive_cube_add(size=size)
    o = bpy.context.active_object
    mesh = o.data
    mesh.name = name
    bpy.data.objects.remove(o, do_unlink=True)
    return mesh


grass = material("Grass", (0.1, 0.6, 0.1, 1.0))
bpy.ops.mesh.primitive_plane_add(size=2.0)
ground = bpy.context.active_object
ground.name = "Ground"
ground.data.name = "GroundMesh"
ground.scale = (10.0, 10.0, 1.0)
ground.data.materials.append(grass)
ground["kind"] = "ground"

player = add("Player", cube_mesh("PlayerMesh"), (0.0, 0.0, 1.0))
player.rotation_euler = (0.0, 0.0, math.radians(90.0))
player.data.materials.append(material("Skin", (1.0, 0.5, 0.25, 1.0)))
player["kind"] = "player"
player["health"] = 100
player["speed"] = 4.5
player["boss"] = False
player["tint"] = (1.0, 0.5, 0.0)
player["note"] = 'say "hi"'

sword = add("Sword", None, (0.5, 0.0, 1.0))
sword.parent = player
sword["socket"] = "hand"

goblin = cube_mesh("Goblin", 0.8)
goblin["loot"] = 7
goblin.materials.append(material("Green", (0.2, 0.8, 0.2, 1.0)))
for i, x in enumerate((4.0, -4.0)):
    enemy = add(f"Enemy.{i + 1:03}", goblin, (x, 3.0, 0.4))
    enemy["kind"] = "enemy"

# A crate of two materials, one of them textured: a mesh of two primitives.
image = bpy.data.images.new("planks", 4, 4)
image.pixels = [0.6, 0.4, 0.2, 1.0] * 16
image.filepath_raw = str(TESTS / "planks.png")
image.file_format = "PNG"
image.save()
crate_mesh = cube_mesh("CrateMesh")
crate_mesh.materials.append(material("Wood", (1.0, 1.0, 1.0, 1.0), image))
crate_mesh.materials.append(material("Metal", (0.5, 0.5, 0.55, 1.0)))
for i, poly in enumerate(crate_mesh.polygons):
    poly.material_index = 1 if i < 2 else 0
add("Crate", crate_mesh, (-2.0, -2.0, 0.5))

door = add("Tür", cube_mesh("DoorMesh"), (0.0, -6.0, 1.0))
door["kind"] = "door"

lamp = bpy.data.lights.new("Lamp", "POINT")
lamp.color = (1.0, 0.8, 0.6)
lamp.energy = 100.0
add("Lamp", lamp, (0.0, 0.0, 4.0))
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 3.0
add("Sun", sun, (0.0, 0.0, 10.0))

common = dict(export_extras=True, export_lights=True, export_apply=False, export_yup=True)
bpy.ops.export_scene.gltf(filepath=str(TESTS / "blender.glb"), export_format="GLB", **common)
(TESTS / "blender").mkdir(exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(TESTS / "blender" / "level.gltf"),
                          export_format="GLTF_SEPARATE", **common)
(TESTS / "planks.png").unlink()
