# cgltf for Dazzle

[cgltf](https://github.com/jkuhlmann/cgltf) 1.15, the glTF 2.0 reader in one C header, for
[Dazzle](https://github.com/dazzle-lang/Dazzle). It reads a scene made in Blender, or in any
editor that writes glTF, object by object: each node's name, its place in the hierarchy, its
transform, the mesh it draws, its material and its custom properties. A game finds its
spawn points, its doors and its enemies by name or by property, and gives each the
components it needs.

```toml
[dependencies]
gltf = { git = "https://github.com/dazzle-lang/cgltf", version = "0.2.0" }
std  = { open = true }
```

It needs `dz` built from Dazzle's `master` of 2026-12-16 or later, whose import reads
cgltf's `cgltf_size` as a `usize`.

```dz
fn main() {
    let level = gltf::Asset::load("level.glb") or { e ->
        eprintln!("{}", e.message)
        return
    }
    for node in level.nodes() {
        let kind = node.extras().text("kind") or continue
        let at = node.world_position()
        println!("{} is a {} at {}, {}, {}", node.name(), kind, at.x, at.y, at.z)
    }
    let door = level.find_node("Door") or return
    let mesh = door.mesh() or return
    let box = mesh.bounds()
    println!("the door is {} wide", box.size().x)
}
```

`dz build` fetches this module and cgltf, at the commits your project's `dazzle.lock` pins,
and compiles cgltf into your program, on every system Dazzle builds for. cgltf reads the
file and nothing else: there is no window, no GPU and nothing to install.

## What it reads

An `Asset` is the file, `.gltf` or `.glb`, read whole and checked by cgltf's validator, and
freed when it goes out of scope. Everything in it is a view of it, which the compiler holds
to the asset's lifetime, numbered as the file numbers it, so an index is the same on each
load of the same file:

| | |
|---|---|
| `Asset` | `load`, `default_scene`, `generator`, `copyright`, `version`, `min_version`, `extensions_used`, `extensions_required`, `extras`; of each kind, scenes, nodes, meshes, materials, lights, cameras and images, one by its index (`mesh(i)`), all of them (`meshes()`), the first of a name (`find_mesh`) and how many (`mesh_count`); the material variants, `variant_count`, `variant_name`, `find_variant` (`KHR_materials_variants`) |
| `Scene` | `name`, `nodes` (its top), `all_nodes` (its whole tree), `extras` |
| `Node` | `name`, `parent`, `children`, `descendants`, `find_child`, `translation`, `rotation`, `scale`, `local_transform`, `world_transform`, `world_position`, `world_rotation`, `world_scale`, `mesh`, `weights` (its shape keys'), `skin`, `light`, `camera`, its instances (`EXT_mesh_gpu_instancing`): `instance_count`, `instance_transforms`, `instance_world_transforms`, `instance_attribute_names`, `instance_attribute`; `extras`, `index` |
| `Mesh` | `name`, `primitives`, `bounds`, `nodes` (those that draw it), its morph targets, Blender's shape keys: `target_count`, `target_name`, `find_target`, `weights`; `extras` |
| `Primitive` | `positions`, `normals`, `tangents`, `texcoords`, `colors`, `indices`, `vertex_count`, `index_count`, `topology`, `bounds`, `material`, `material_in` (a variant's), `attribute_names` and `attribute` (any by its name, Blender's custom `_HEAT` among them, as `Floats`), `extras`; its morph targets, `target_positions`, `target_normals`, `target_tangents`, and itself with them blended in by weights, `morphed_positions` and `morphed_normals`, or its keys read once to blend every frame, `morph`; its skin's `joints` and `joint_weights`, and itself posed by its joints, `skinned_positions` and `skinned_normals` |
| `Material` | `name`, `base_color`, `metallic`, `roughness`, `emissive`, `alpha_mode`, `alpha_cutoff`, `double_sided`, `unlit`, and the texture of each, `base_color_texture`, `metallic_roughness_texture`, `normal_texture`, `occlusion_texture`, `emissive_texture`, or its image alone, `base_color_image` and the rest; the extensions' `clearcoat`, `transmission`, `volume`, `ior`, `specular`, `sheen`, `iridescence`, `anisotropy`, `dispersion` and `diffuse_transmission`, and any texture, theirs too, by its `TextureKind`: `texture(.ClearcoatNormal)` |
| `Texture` | `image` (its PNG or JPEG, else its WebP or KTX2), `webp_image`, `basisu_image`, `texcoord` (which UV map), `transform` (`KHR_texture_transform`, with `apply`), `scale` (a normal map's scale, an occlusion map's strength), `mag_filter`, `min_filter`, `wrap_u`, `wrap_v`, `name`, `extras` |
| `Image` | `name`, `mime_type`, `bytes` (what a `.glb` or a `data:` URI holds), `uri` and `path` (a file beside a `.gltf`) |
| `Morph` | a primitive's shape keys read once: `blend` (to a set of weights, `false` when they did not change), `positions`, `normals`, `weights`, `target_count`, `vertex_count`, `moved_count` |
| `Skin` | `name`, `joint_count`, `joint`, `joints` (nodes, a Blender armature's bones), `find_joint`, `skeleton`, `inverse_bind_matrices`, `joint_matrices` (each joint's, as the asset places its nodes) and `joint_matrices_in` (as a `Pose` does), `extras` |
| `Animation` | `name`, `channel_count`, `channel`, `channels`, `start` and `end` (in seconds), `pose` (every node at a time), `apply` (into a pose, to play two at once), `extras` |
| `Channel` | `node`, `path` (`Translation`, `Rotation`, `Scale`, `Weights`), `interpolation` (`Linear`, `Step`, `CubicSpline`), `times`, `values`, `sample` (its value at a time) |
| `Pose` | each node's `translation`, `rotation`, `scale` and `weights`, and the `set_` of each, `local_transform`, `world_transform`, `world_transforms`; `Asset::rest_pose` is the file's |
| `Light` | `name`, `kind`, `color`, `intensity`, `range`, `cone` (`KHR_lights_punctual`) |
| `Camera` | `name`, `projection`, `yfov`, `aspect_ratio`, `magnification`, `znear`, `zfar`, `extras` |
| `Extras` | `number`, `text`, `flag`, `object`, and arrays of each kind: `numbers`, `texts`, `objects`; `has`, `keys`, `json` |

Vectors and matrices are `std`'s, `Vec3`, `Quat` and `Mat4`, so the module depends on no
engine. `rl::Vector3::from_vec3` and `rl::Matrix::from_mat4` hand them to raylib, and
[`examples/viewer`](examples/viewer/src/main.dz) draws a scene with it, each object a model
of its own, painted with its base colour texture: its image's bytes, or its file, handed to
`rl::Image::load_from_memory` or `rl::Image::load`, read at the UV map the texture names
and moved as its `KHR_texture_transform` says. A primitive's arrays are copied out of the file: every kind of number glTF
allows, normalized or sparse, is read as floats, and indices as `u32`. Images are not
decoded: their bytes, or their file, are for the program's image library.

**Error handling.** `Asset::load` returns an `Error` whose `code` is a `GltfError`, so
`e.code == gltf::GltfError::NotFound as u32` tells a missing file from a broken one. An
index past what the asset holds panics, saying which, as a `List` does.

**Animations.** A Blender action is an animation, and its exporter writes an object's and its
shape keys' as two: `pose` one at a time and `apply` the other to the same pose to play
both. A pose holds every node as it is placed then, `world_transform` for an object,
`weights` for one of shape keys, `Skin::joint_matrices_in` for one an armature moves:

```dz
let mut pose = walk.pose(time)
blink.apply(&mut pose, time)
let joints = skin.joint_matrices_in(&pose, &body)
let vertices = primitive.skinned_positions(joints[..])
```

The matrices are glTF's joint matrices, so a shader that skins on the GPU takes them as
they are. Times are in seconds, frame `f` at `f` over the frame rate as Blender writes them.

**Stepping through.** `for mesh in asset.meshes()` steps through every mesh, and so for each
kind; each such iterator's `len` is how many there are. `Scene::all_nodes` and
`Node::descendants` walk a tree depth first, each node before its children, and
`Mesh::nodes` steps through the nodes that draw a mesh: Blender's linked duplicates.

## From Blender

Export with File › Export › glTF 2.0. Each Blender object is a node with its name, and its
mesh, light or nothing (an empty); a mesh of several materials is a mesh of several
primitives. Tick **Include › Custom Properties** to have the objects' custom properties in
their `extras`: an integer or a float is a `number`, a string a `text`, a boolean a `flag`,
a vector or a colour `numbers`, and a list of strings a script gave an object,
`obj["tags"] = ["boss"]`, `texts`. Blender is Z-up and glTF Y-up: the exporter turns the
scene so, with **Transform › +Y Up**, which is its default, and Blender's (x, y, z) is read
as (x, z, -y). Two objects that are linked duplicates draw one mesh, the same `Mesh::index`.

**Shape keys** are morph targets: each key past the Basis is one, named as the key, and each
key's Value is its weight, `Mesh::weights`. To draw a mesh with its keys moving, a mouth
talking, read its keys once with `Primitive::morph`, then each frame set their weights,
blend, and write the shape to the GPU when it changed:

```dz
let mut face = mesh.primitive(0).morph()
let open = mesh.find_target("MouthOpen") or 0
let mut weights = node.weights()
// each frame:
weights[open] = loudness
if face.blend(weights[..]) {
    model.mesh_mut(0).set_vertices(to_rl(face.positions())[..])
    model.mesh_mut(0).set_normals(to_rl(face.normals())[..])
}
```

`blend` works out only the vertices some key moves, from keys it holds in memory. On a face
of 33,000 vertices and eight keys, a quarter of it moved by some key and two keys moving,
it takes 0.2 ms a frame (clang, `--release`, Windows), where reading the keys from the file
each frame, `morphed_positions` and `morphed_normals`, takes 0.5 ms.
[`examples/shapekeys`](examples/shapekeys/src/main.dz) does so with raylib: a head that
talks and blinks, and whose other keys the keyboard moves. raylib's own `rl::Model::load` reads no morph targets. The exporter
writes each key's normals with **Data › Shape Keys › Shape Key Normals**; without them a key
moves its vertices and leaves their normals as the Basis has them.

The tests hold the module to what Blender writes: [`tools/blender_scene.py`](tools/blender_scene.py)
builds a level in Blender 5.3 and exports it with Blender's own exporter, as `tests/blender.glb`
and `tests/blender/level.gltf`; [`tools/blender_rig.py`](tools/blender_rig.py) exports what
moves, shape keys among it, as `tests/rig.glb`, from Blender 5.2.

## What is not bound yet

- Reading a file from memory rather than from a path, and meshes compressed with Draco
  (`KHR_draco_mesh_compression`) or meshopt (`EXT_meshopt_compression`), which cgltf
  itself does not decode.
- Writing a file.
- The old `KHR_materials_pbrSpecularGlossiness`, which `KHR_materials_specular` replaced.

## Beside raylib

raylib compiles its own copy of cgltf into itself, for `LoadModel`. This module's copy has
its functions renamed, `cgltf_parse` to `dzcgltf_parse`, so a program can use both.

## Versions

| This module | cgltf | Dazzle |
|---|---|---|
| 0.2.0 | 1.15 | `master` of 2026-12-16 or later |
| 0.1.1 | 1.15 | `master` of 2026-12-16 or later |
| 0.1.0 | 1.15 | `master` of 2026-12-16 or later; a name past ASCII is read as the file escapes it, `T\u00fcr` |

## License

MIT, as cgltf is. See [LICENSE](LICENSE).
