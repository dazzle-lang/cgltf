# cgltf for Dazzle

[cgltf](https://github.com/jkuhlmann/cgltf) 1.15, the glTF 2.0 reader in one C header, for
[Dazzle](https://github.com/dazzle-lang/Dazzle). It reads a scene made in Blender, or in any
editor that writes glTF, object by object: each node's name, its place in the hierarchy, its
transform, the mesh it draws, its material and its custom properties. A game finds its
spawn points, its doors and its enemies by name or by property, and gives each the
components it needs.

```toml
[dependencies]
gltf = { git = "https://github.com/dazzle-lang/cgltf", version = "0.3.0" }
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
    let box = mesh.bounds() or return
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
| `Asset` | `load`, `default_scene`, `generator`, `copyright`, `version`, `min_version`, `extensions_used`, `extensions_required`, `extras`, `rest_pose`; of each kind, scenes, nodes, meshes, materials, lights, cameras, skins, animations and images, all of them (`meshes()`, whose `len` is how many), one by its index (`mesh(i)`) and the first of a name (`find_mesh`); the material variants, `variant_count`, `variant_name`, `find_variant` (`KHR_materials_variants`) |
| `Scene` | `name`, `nodes` (its top), `all_nodes` (its whole tree), `extras` |
| `Node` | `name`, `parent`, `children`, `descendants`, `find_child`, `translation`, `rotation`, `scale`, `local_transform`, `world_transform`, `world_position`, `world_rotation`, `world_scale`, `mesh`, `weights` (its shape keys'), `skin`, `light`, `camera`, its instances (`EXT_mesh_gpu_instancing`): `instance_count`, `instance_transforms`, `instance_world_transforms`, `instance_attribute_names`, `instance_attribute`; `extras`, `index` |
| `Mesh` | `name`, `primitives`, `primitive`, `bounds`, `nodes` (those that draw it), its morph targets, Blender's shape keys: `target_count`, `target_name`, `find_target`, `weights`; `extras`, `index` |
| `Primitive` | `positions`, `normals`, `tangents`, `texcoords`, `colors`, `indices`, `vertex_count`, `index_count`, `topology`, `bounds`, `material`, `material_in` (a variant's), `attribute_names` and `attribute` (any by its name, Blender's custom `_HEAT` among them, as `Floats`), `extras`; its morph targets, `target_count`, `target_positions`, `target_normals`, `target_tangents`, and its keys read once, to blend by weights once or every frame, `morph`; its skin's `joints` and `joint_weights`, and itself posed by its joints, `skinned_positions` and `skinned_normals` |
| `Material` | `name`, `base_color`, `metallic`, `roughness`, `emissive`, `alpha_mode`, `alpha_cutoff`, `double_sided`, `unlit`; the extensions' `clearcoat`, `transmission`, `volume`, `ior`, `specular`, `sheen`, `iridescence`, `anisotropy`, `dispersion` and `diffuse_transmission`; and each of its textures, glTF's and the extensions', by its `TextureKind`: `texture(.BaseColor)`, `texture(.ClearcoatNormal)` |
| `Texture` | `image` (its PNG or JPEG, else its WebP or KTX2), `webp_image`, `basisu_image`, `texcoord` (which UV map), `transform` (`KHR_texture_transform`, with `apply`), `scale` (a normal map's scale, an occlusion map's strength), `mag_filter`, `min_filter`, `wrap_u`, `wrap_v`, `name`, `extras` |
| `Image` | `name`, `mime_type`, and either `bytes` (what a `.glb` or a `data:` URI holds) or `uri` and `path` (a file beside a `.gltf`): the one is `none` where the other is there |
| `Morph` | a primitive's shape keys read once: `blend` (to a set of weights, `false` when they did not change), `positions`, `normals`, `weights`, `target_count`, `vertex_count`, `moved_count` |
| `Skin` | `name`, `joint`, `joints` (nodes, a Blender armature's bones), `find_joint`, `skeleton`, `inverse_bind_matrices`, `joint_matrices` (each joint's, as a `Pose` places its nodes), `extras` |
| `Animation` | `name`, `channel`, `channels`, `start` and `end` (in seconds), `apply` (what it moves at a time, into a pose: two into one to play both), `extras` |
| `Channel` | `node`, `path` (`Translation`, `Rotation`, `Scale`, `Weights`), `interpolation` (`Linear`, `Step`, `CubicSpline`), `times`, `values`, `sample` (its value at a time) |
| `Pose` | each node's `translation`, `rotation`, `scale` and `weights`, and the `set_` of each, `local_transform`, `world_transform`, `world_transforms`; `Asset::rest_pose` is the file's, which `Animation::apply` moves |
| `Light` | `name`, `kind`, `color`, `intensity`, `range`, `cone` (`KHR_lights_punctual`) |
| `Camera` | `name`, `projection`, `yfov`, `aspect_ratio`, `magnification`, `znear`, `zfar`, `extras` |
| `Extras` | `number`, `text`, `flag`, `object`, and arrays of each kind: `numbers`, `texts`, `objects`; `has`, `keys`, `json` |

Vectors and matrices are `std`'s, `Vec3`, `Quat` and `Mat4`, so the module depends on no
engine. A primitive's arrays are copied out of the file: every kind of number glTF allows,
normalized or sparse, is read as floats, and indices and joints as `u32`, as the GPU takes
them. Images are not decoded: their bytes, or their file, are for the program's image
library. What a method reads it copies, and what it copies has no field to write, so
nothing looks like a way to change the asset: `material.clearcoat()`'s `factor()` is read.
Counts, indices and a UV map's or a colour set's number are `usize`, as a `List`'s are.

**With raylib.** [`examples/raylib_model`](examples/raylib_model/src/raylib_model.dz) is a
file to copy into a program that draws glTF with raylib's binding 0.5.0, one function to a
job: a primitive's positions, normals and UV map, which raylib takes as `std`'s `Vec3` and
`Vec2` are, its indices narrowed to raylib's 16 bits, its material's base colour, its node's
world transform, and its base colour texture, from the image's bytes or its file, each
image decoded once and made a texture for each model painted with it, which the model frees
as it goes. What raylib cannot draw, a primitive
past 65,536 vertices or of points or lines, and an image it cannot read, is an error that
says why, never a crash. [`examples/viewer`](examples/viewer/src/main.dz) draws a level
with a copy of it, and [`examples/shapekeys`](examples/shapekeys/src/main.dz) a head that
talks.

**Error handling.** `Asset::load` returns an `Error` whose `code` is a `GltfError`, so
`e.code == gltf::GltfError::NotFound as u32` tells a missing file from a broken one. It
refuses what it could only read wrong, its message naming the file and what in it: a
buffer it has no bytes for, an image of neither bytes nor a file, an image whose `data:`
URI is no base64, and meshes compressed with Draco or meshopt, `GltfError::Unsupported`,
which cgltf does not decode. Nothing in an asset that loads reads as zeros in place of
what it could not read. An index past what the asset holds panics, saying which, as a
`List` does. What the file leaves out is `none`: the scene to show, where it names none
(`default_scene`), a mesh's box, where it has no vertices (`bounds`).

**Animations.** A Blender action is an animation, and its exporter writes an object's and its
shape keys' as two: `apply` both to one pose, `Asset::rest_pose`, to play both at once.
A pose holds every node as it is placed then, `world_transform` for an object,
`weights` for one of shape keys, `Skin::joint_matrices` for one an armature moves:

```dz
let mut pose = asset.rest_pose()
walk.apply(&mut pose, time)
blink.apply(&mut pose, time)
let joints = skin.joint_matrices(&pose, &body)
let vertices = primitive.skinned_positions(joints[..])
```

The matrices are glTF's joint matrices, so a shader that skins on the GPU takes them as
they are. Times are in seconds, frame `f` at `f` over the frame rate as Blender writes them.

**Stepping through.** `for mesh in asset.meshes()` steps through every mesh, and so for each
kind; each such iterator's `len` is how many there are, the one count of them there is, and
`asset.mesh(i)` is the one of an index another gives, `Node::index` or a `Pose`'s. `Scene::all_nodes` and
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
each frame took 0.5 ms. A shape wanted once, a mesh at its file's weights, is one `blend`.
[`examples/shapekeys`](examples/shapekeys/src/main.dz) does so with raylib: a head that
talks and blinks, and whose other keys the keyboard moves, lit by a shader of its own. It
runs in a browser as well, `dz run examples/shapekeys --target web`: a browser draws with
WebGL, whose shaders are GLSL ES 1.00, so the example keeps a second copy of each,
`vert_web.glsl` and `frag_web.glsl`, and `#if OS_WEB` picks them; its window is resizable,
which in a page makes the canvas as large as the page. raylib's own `rl::Model::load` reads no morph targets. The exporter
writes each key's normals with **Data › Shape Keys › Shape Key Normals**; without them a key
moves its vertices and leaves their normals as the Basis has them.

The tests hold the module to what Blender writes: [`tools/blender_scene.py`](tools/blender_scene.py)
builds a level in Blender 5.3 and exports it with Blender's own exporter, as `tests/blender.glb`
and `tests/blender/level.gltf`; [`tools/blender_rig.py`](tools/blender_rig.py) exports what
moves, shape keys among it, as `tests/rig.glb`, from Blender 5.2.

## What is not bound yet

- Reading a file from memory rather than from a path, and meshes compressed with Draco
  (`KHR_draco_mesh_compression`) or meshopt (`EXT_meshopt_compression`), which cgltf
  itself does not decode: `Asset::load` refuses a file that needs them.
- Writing a file.
- The old `KHR_materials_pbrSpecularGlossiness`, which `KHR_materials_specular` replaced.

## Beside raylib

raylib compiles its own copy of cgltf into itself, for `LoadModel`. This module's copy has
its functions renamed, `cgltf_parse` to `dzcgltf_parse`, so a program can use both.

## Versions

| This module | cgltf | Dazzle |
|---|---|---|
| 0.3.0 | 1.15 | `master` of 2026-12-16 or later; changes what a program writes, below |
| 0.2.0 | 1.15 | `master` of 2026-12-16 or later |
| 0.1.1 | 1.15 | `master` of 2026-12-16 or later |
| 0.1.0 | 1.15 | `master` of 2026-12-16 or later; a name past ASCII is read as the file escapes it, `T\u00fcr` |

0.3.0 changes what a program written for 0.2.0 writes, so that there is one way to do each
thing, a failure is one, and counts are `usize`:

- How many of a kind is its iterator's `len`: `asset.meshes().len()` for `mesh_count()`,
  and so `node.children().len()`, `mesh.primitives().len()`, `skin.joints().len()` and
  `animation.channels().len()`.
- A material's textures are `texture(kind)` alone: `texture(.BaseColor)` for
  `base_color_texture()`, and `texture(.BaseColor)`'s `image()` for `base_color_image()`;
  so for the normal, occlusion, emissive and metallic-roughness ones.
- Shape keys are blended by `Primitive::morph` and `Morph::blend` alone:
  `morphed_positions` and `morphed_normals` are gone.
- An animation's pose is `Asset::rest_pose` and `Animation::apply`: `Animation::pose` is
  gone. `Skin::joint_matrices(&pose, &node)` takes the pose, `joint_matrices_in` is gone.
- `Image::bytes` and `Image::uri` are `none` where they were empty; `Mesh::bounds`,
  `Primitive::bounds` are `none` for no vertices, and `Asset::default_scene` for a file
  that names none, which was its first.
- `Asset::load` refuses compressed meshes (`GltfError::Unsupported`), a buffer of no
  bytes and an image of none.
- The extensions' values, `Clearcoat` and the rest, `TextureTransform` and `Floats`, are
  read by methods: `coat.factor()`, `t.offset()`, `heat.width()`.
- `texcoords`, `colors`, `joints` and `joint_weights` take a `usize` set, and
  `Texture::texcoord` is one.

## License

MIT, as cgltf is. See [LICENSE](LICENSE).
