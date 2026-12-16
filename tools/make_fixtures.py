# Writes the test scene, tests/scene.gltf and tests/scene.glb, from one description: the
# shape Blender's exporter gives a level, with named objects, a parent and a child, custom
# properties ("extras"), a light, two materials and a texture. Blender is not needed to run
# the tests, so the files are made here and committed; run this again after changing it.
# It writes tests/features.gltf and tests/features.glb too, which hold one of each thing a
# level may have past its objects and meshes, so that the scene's counts stay as they are.
#
#   python3 tools/make_fixtures.py

import base64
import json
import struct
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "tests"


def png(width, height, rgba):
    """An RGBA PNG of one colour."""
    row = b"\x00" + bytes(rgba) * width
    raw = row * height

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))


class Buffer:
    def __init__(self):
        self.data = bytearray()
        self.views = []
        self.accessors = []

    def view(self, data, target=None):
        while len(self.data) % 4:
            self.data.append(0)
        v = {"buffer": 0, "byteOffset": len(self.data), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.data += data
        self.views.append(v)
        return len(self.views) - 1

    def floats(self, rows, kind):
        flat = [x for row in rows for x in row]
        view = self.view(struct.pack("<%df" % len(flat), *flat), 34962)
        width = len(rows[0])
        acc = {"bufferView": view, "componentType": 5126, "count": len(rows), "type": kind}
        if kind == "VEC3":
            acc["min"] = [min(r[i] for r in rows) for i in range(width)]
            acc["max"] = [max(r[i] for r in rows) for i in range(width)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def times(self, values):
        """Key times, an animation's input, which must give its least and greatest."""
        acc = self.floats([(v,) for v in values], "SCALAR")
        self.accessors[acc]["min"] = [min(values)]
        self.accessors[acc]["max"] = [max(values)]
        return acc

    def indices(self, values):
        view = self.view(struct.pack("<%dH" % len(values), *values), 34963)
        self.accessors.append({"bufferView": view, "componentType": 5123,
                               "count": len(values), "type": "SCALAR"})
        return len(self.accessors) - 1


buf = Buffer()
tri = {
    "POSITION": buf.floats([(0, 0, 0), (1, 0, 0), (0, 2, 0)], "VEC3"),
    "NORMAL": buf.floats([(0, 0, 1)] * 3, "VEC3"),
    "TEXCOORD_0": buf.floats([(0, 0), (1, 0), (0, 1)], "VEC2"),
}
tri_indices = buf.indices([0, 1, 2])
quad = {
    "POSITION": buf.floats([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], "VEC3"),
    "NORMAL": buf.floats([(0, 1, 0)] * 4, "VEC3"),
    "COLOR_0": buf.floats([(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1), (1, 1, 1, 1)], "VEC4"),
}
quad_indices = buf.indices([0, 2, 1, 0, 3, 2])
image_view = buf.view(png(2, 2, (255, 0, 0, 255)))

gltf = {
    "asset": {"version": "2.0", "generator": "dazzle-lang/cgltf tests"},
    "extensionsUsed": ["KHR_lights_punctual"],
    "extensions": {"KHR_lights_punctual": {"lights": [
        {"name": "Sun", "type": "point", "color": [1, 0.5, 0.25], "intensity": 20,
         "range": 30},
    ]}},
    "scene": 0,
    "scenes": [{"name": "Level", "nodes": [0, 1, 3], "extras": {"gravity": -9.8}}],
    "nodes": [
        {"name": "Floor", "mesh": 1, "scale": [10, 1, 10], "extras": {"kind": "ground"}},
        {"name": "Player", "mesh": 0, "translation": [1, 2, 3],
         "rotation": [0, 0.7071068, 0, 0.7071068], "children": [2],
         "extras": {"health": 100, "speed": 4.5, "kind": "hero", "boss": False,
                    "loot": {"gold": 7, "kind": "coins"}, "tags": ["a", "b"],
                    "note": "say \"hi\"\n", "lives": -2}},
        {"name": "Sword", "translation": [0, 1, 0]},
        {"name": "Lamp", "translation": [0, 5, 0],
         "extensions": {"KHR_lights_punctual": {"light": 0}}},
    ],
    "meshes": [
        {"name": "Triangle", "primitives": [
            {"attributes": tri, "indices": tri_indices, "material": 0}]},
        {"name": "Quad", "extras": {"walkable": True}, "primitives": [
            {"attributes": quad, "indices": quad_indices, "material": 1}]},
    ],
    "materials": [
        {"name": "Red", "pbrMetallicRoughness": {
            "baseColorFactor": [1, 0, 0, 1], "metallicFactor": 0.25, "roughnessFactor": 0.75,
            "baseColorTexture": {"index": 0}}},
        {"name": "Ground", "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1]},
         "emissiveFactor": [0, 0.5, 0], "doubleSided": True},
    ],
    "textures": [{"source": 0}],
    "images": [{"name": "red", "bufferView": image_view, "mimeType": "image/png"}],
    "bufferViews": buf.views,
    "accessors": buf.accessors,
}

def write_both(name, gltf, buf):
    """`name.gltf`, its buffer a `data:` URI, and `name.glb`, which holds it."""
    data = bytes(buf.data)
    embedded = dict(gltf, buffers=[{"byteLength": len(data), "uri":
        "data:application/octet-stream;base64," + base64.b64encode(data).decode()}])
    (HERE / (name + ".gltf")).write_bytes((json.dumps(embedded, indent=1) + "\n").encode())

    binary = dict(gltf, buffers=[{"byteLength": len(data)}])
    text = json.dumps(binary, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    data += b"\x00" * (-len(data) % 4)
    body = (struct.pack("<II", len(text), 0x4E4F534A) + text
            + struct.pack("<II", len(data), 0x004E4942) + data)
    (HERE / (name + ".glb")).write_bytes(
        struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


write_both("scene", gltf, buf)

(HERE / "broken.gltf").write_bytes('{"asset": {"version": "2.0"}, "nodes": [\n'.encode())

# Names as files write them: escaped, as Blender writes every character past ASCII, a pair of
# escapes for one past the first 65536, and bytes that are no UTF-8, which a file may hold.
names = (b'{"asset": {"version": "2.0"}, "nodes": ['
         b'{"name": "T\\u00fcr"}, {"name": "\\ud83d\\ude00 face"}, '
         b'{"name": "bad \xff\xfe name"}, {"name": "say \\"hi\\""}, '
         b'{"name": "plain \xc3\xa9"}]}\n')
(HERE / "names.gltf").write_bytes(names)

# What a level holds past its objects and their meshes, one of each, in
# tests/features.gltf and tests/features.glb: cameras.
fbuf = Buffer()
features = {
    "asset": {"version": "2.0", "generator": "dazzle-lang/cgltf tests",
              "copyright": "\u00a9 Dazzle tests", "minVersion": "2.0"},
    "extensionsRequired": ["KHR_texture_transform"],
    "scene": 0,
    "scenes": [{"name": "Features", "nodes": [0, 1, 2, 3, 4, 5]}],
    "nodes": [
        {"name": "Eye", "camera": 0, "translation": [0, 2, 10]},
        {"name": "Map", "camera": 1, "translation": [0, 50, 0]},
        {"name": "Car", "mesh": 0},
        # Two drawing one mesh of shape keys: one at weights of its own, one at the mesh's.
        {"name": "Blob", "mesh": 1, "weights": [0.25, 1]},
        {"name": "Blob.001", "mesh": 1},
        # Three of the car drawn at once (EXT_mesh_gpu_instancing): the second a unit along
        # x and a quarter turned round y, the third twice the size, each of its own _ID.
        {"name": "Cars", "mesh": 0, "translation": [0, 0, 10],
         "extensions": {"EXT_mesh_gpu_instancing": {"attributes": {
             "TRANSLATION": fbuf.floats([(0, 0, 0), (1, 0, 0), (0, 0, 0)], "VEC3"),
             "ROTATION": fbuf.floats([(0, 0, 0, 1), (0, 0.70710678, 0, 0.70710678),
                                      (0, 0, 0, 1)], "VEC4"),
             "SCALE": fbuf.floats([(1, 1, 1), (1, 1, 1), (2, 2, 2)], "VEC3"),
             "_ID": fbuf.floats([(1,), (2,), (3,)], "SCALAR")}}}},
    ],
    # A car painted in its lacquer, blue in its "Night" variant and as it is in "Day".
    "meshes": [{"name": "Body", "primitives": [{
        "attributes": {"POSITION": fbuf.floats([(0, 0, 0), (1, 0, 0), (0, 1, 0)], "VEC3"),
                       # A custom attribute, as Blender writes a mesh's own.
                       "_HEAT": fbuf.floats([(0.25,), (0.5,), (1,)], "SCALAR")},
        "material": 2,
        "extras": {"lod": 1},
        "extensions": {"KHR_materials_variants": {"mappings": [
            {"material": 3, "variants": [1]}]}}}]},
        # Two shape keys, named as Blender's exporter names them, in the mesh's extras: Smile
        # lifts the first corner and turns its normal, Grow moves the second.
        {"name": "Blob", "weights": [0.5, 0], "extras": {"targetNames": ["Smile", "Grow"]},
         "primitives": [{
             "attributes": {
                 "POSITION": fbuf.floats([(0, 0, 0), (1, 0, 0), (0, 1, 0)], "VEC3"),
                 "NORMAL": fbuf.floats([(0, 0, 1)] * 3, "VEC3")},
             "targets": [
                 {"POSITION": fbuf.floats([(0, 0, 1), (0, 0, 0), (0, 0, 0)], "VEC3"),
                  "NORMAL": fbuf.floats([(1, 0, -1), (0, 0, 0), (0, 0, 0)], "VEC3")},
                 {"POSITION": fbuf.floats([(0, 0, 0), (2, 0, 0), (0, 0, 0)], "VEC3")},
             ]}]}],
    # Each kind of interpolation, on what make_fixtures writes no other way: Car bounces up
    # along a cubic spline, its first key's tangent out (0, 1, 0) a second; Map turns a
    # quarter round y at once at 1 s; Blob's shape keys go from none to (1, 0.5) by 2 s.
    "animations": [{"name": "Bounce", "extras": {"loop": True},
                    "samplers": [
                        {"input": fbuf.times([0, 1]), "interpolation": "CUBICSPLINE",
                         "output": fbuf.floats([(0, 0, 0), (0, 0, 0), (0, 1, 0),
                                                 (0, 0, 0), (0, 2, 0), (0, 0, 0)], "VEC3")},
                        {"input": fbuf.times([0, 1]), "interpolation": "STEP",
                         "output": fbuf.floats([(0, 0, 0, 1),
                                                 (0, 0.70710678, 0, 0.70710678)], "VEC4")},
                        {"input": fbuf.times([0, 2]),
                         "output": fbuf.floats([(0,), (0,), (1,), (0.5,)], "SCALAR")}],
                    "channels": [
                        {"sampler": 0, "target": {"node": 2, "path": "translation"}},
                        {"sampler": 1, "target": {"node": 1, "path": "rotation"}},
                        {"sampler": 2, "target": {"node": 3, "path": "weights"}}]}],
    # A skin as Blender writes none: its skeleton named, and no inverse bind matrices.
    "skins": [{"name": "Bare", "joints": [3, 4], "skeleton": 3, "extras": {"rig": "test"}}],
    "cameras": [
        {"name": "Lens", "type": "perspective", "extras": {"lens": 50},
         "perspective": {"yfov": 0.75, "aspectRatio": 1.5, "znear": 0.1, "zfar": 100}},
        {"name": "Top", "type": "orthographic",
         "orthographic": {"xmag": 8, "ymag": 6, "znear": 0.5, "zfar": 200}},
        {"name": "Endless", "type": "perspective", "perspective": {"yfov": 1, "znear": 0.01}},
    ],
    # A tiled material: its colour moved, turned and scaled on the UV map, its normal map a
    # WebP alone, as Blender's exporter writes one with Images › WebP, and a sampler.
    "extensionsUsed": ["KHR_texture_transform", "EXT_texture_webp", "KHR_materials_variants",
                       "KHR_materials_clearcoat", "KHR_materials_transmission",
                       "KHR_materials_volume", "KHR_materials_ior", "KHR_materials_specular",
                       "KHR_materials_sheen", "KHR_materials_iridescence",
                       "KHR_materials_anisotropy", "KHR_materials_dispersion",
                       "EXT_mesh_gpu_instancing"],
    "extensions": {"KHR_materials_variants": {"variants": [{"name": "Day"},
                                                           {"name": "Night"}]}},
    "materials": [
        {"name": "Tiled",
         "pbrMetallicRoughness": {"baseColorTexture": {
             "index": 0, "texCoord": 1, "extensions": {"KHR_texture_transform": {
                 "offset": [0.5, 0], "rotation": 1.5707964, "scale": [2, 3], "texCoord": 0}}}},
         "normalTexture": {"index": 1, "scale": 0.5},
         "occlusionTexture": {"index": 0, "texCoord": 1, "strength": 0.25}},
        {"name": "Plain"},
        # Every material extension, each with values other than its defaults.
        {"name": "Lacquer", "extensions": {
            "KHR_materials_clearcoat": {"clearcoatFactor": 0.75,
                                        "clearcoatRoughnessFactor": 0.125,
                                        "clearcoatNormalTexture": {"index": 0}},
            "KHR_materials_transmission": {"transmissionFactor": 0.5},
            "KHR_materials_volume": {"thicknessFactor": 2, "attenuationDistance": 3,
                                     "attenuationColor": [1, 0.5, 0.25]},
            "KHR_materials_ior": {"ior": 1.45},
            "KHR_materials_specular": {"specularFactor": 0.5,
                                       "specularColorFactor": [1, 0.75, 0.5]},
            "KHR_materials_sheen": {"sheenColorFactor": [0.25, 0.5, 1],
                                    "sheenRoughnessFactor": 0.625},
            "KHR_materials_iridescence": {"iridescenceFactor": 1,
                                          "iridescenceThicknessMaximum": 500},
            "KHR_materials_anisotropy": {"anisotropyStrength": 0.5,
                                         "anisotropyRotation": 1.5},
            "KHR_materials_dispersion": {"dispersion": 0.25}}},
        {"name": "Blue", "pbrMetallicRoughness": {"baseColorFactor": [0, 0, 1, 1]}},
    ],
    "textures": [
        {"name": "bricks", "source": 0, "sampler": 0},
        {"extensions": {"EXT_texture_webp": {"source": 1}}},
    ],
    "samplers": [{"magFilter": 9728, "minFilter": 9987, "wrapS": 33071, "wrapT": 33648}],
    "images": [
        {"name": "bricks", "bufferView": fbuf.view(png(2, 2, (128, 64, 32, 255))),
         "mimeType": "image/png"},
        # Not decoded, so not a real WebP: its header, which says what it is.
        {"name": "bumps", "bufferView": fbuf.view(b"RIFF\x04\x00\x00\x00WEBP"),
         "mimeType": "image/webp"},
        # An image held as a `data:` URI, which says its type itself.
        {"name": "dot", "uri": "data:image/png;base64,"
            + base64.b64encode(png(1, 1, (255, 255, 255, 255))).decode()},
    ],
}


def finish(gltf, buf):
    """The buffer's views and accessors in the file, as they stand once all are made."""
    if buf.views:
        gltf["bufferViews"] = buf.views
        gltf["accessors"] = buf.accessors
    return gltf


write_both("features", finish(features, fbuf), fbuf)

# What a file may hold that Blender does not write, in tests/odd.gltf and tests/odd.glb: no
# scene named to show, a primitive of no positions, which nothing draws, and indices a
# sparse accessor of no buffer view gives, all 0 but where its values say.
obuf = Buffer()
square = obuf.floats([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], "VEC3")
heat = obuf.floats([(0.5,), (1.0,), (0.25,), (0.0,)], "SCALAR")
# 0, 2, 1, 0, 3, 2: the 0s are the accessor's own, and the rest its sparse values.
changed_at = obuf.view(struct.pack("<4H", 1, 2, 4, 5))
changed_to = obuf.view(struct.pack("<4H", 2, 1, 3, 2))
obuf.accessors.append({"componentType": 5123, "count": 6, "type": "SCALAR", "sparse": {
    "count": 4, "indices": {"bufferView": changed_at, "componentType": 5123},
    "values": {"bufferView": changed_to}}})
sparse_indices = len(obuf.accessors) - 1
odd = {
    "asset": {"version": "2.0", "generator": "dazzle-lang/cgltf tests"},
    "scenes": [{"name": "First", "nodes": [0]}, {"name": "Second", "nodes": [1]}],
    "nodes": [{"name": "Square", "mesh": 0}, {"name": "Heat", "mesh": 1}],
    "meshes": [
        {"name": "Square", "primitives": [
            {"attributes": {"POSITION": square}, "indices": sparse_indices}]},
        {"name": "Heat", "primitives": [{"attributes": {"_HEAT": heat}}]},
    ],
}
write_both("odd", finish(odd, obuf), obuf)

# Files `Asset::load` refuses, each for one thing in it, which its error names: meshes
# compressed as cgltf does not decode, a buffer of no bytes, an image whose `data:` URI is no
# base64, and an image of neither bytes nor a file.
REFUSED = HERE / "refused"
REFUSED.mkdir(exist_ok=True)
refused = {
    "draco": {"extensionsUsed": ["KHR_draco_mesh_compression"],
              "extensionsRequired": ["KHR_draco_mesh_compression"]},
    "no_bytes": {"buffers": [{"name": "level", "byteLength": 4}]},
    "bad_image": {"images": [{"name": "planks", "uri": "data:image/png;base64,*not*"}]},
    "no_image": {"images": [{"name": "ghost", "mimeType": "image/png"}]},
}
for name, body in refused.items():
    text = json.dumps(dict({"asset": {"version": "2.0"}}, **body), indent=1) + "\n"
    (REFUSED / (name + ".gltf")).write_bytes(text.encode())
