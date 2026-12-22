# 3D hero models

Builds the skinned hero models in `assets/heroes3d/` that replicate the avatar pictures in `assets/likovi/`.

    pip install bpy scikit-image pillow numpy
    cd tools/heroes3d && python export.py stojan ../../out

One file per hero (`h_<id>.py`): measurements, colours, head sculpt, clothes, props and the avatar pose.
`sdf.py` sculpts and reduces blobs, `body.py` builds the welded body and its weights, `build.py` makes the Blender scene.

- Skeleton: the 15 bones of `src/herobody.py` with the same names (`arm-1` = right arm). Rest pose is an A-pose; joint
  positions follow each avatar's proportions, so game poses transfer as rotations (`poses.py`).
- One body mesh per hero plus a separate mesh per hand prop, each bound to the same skeleton; one UV layout per mesh.
- Material slots are named `<id>_<part>` and hold flat placeholder colours.
- In the game: `src/heromesh.py` loads the GLB, poses it with the game's frames and solves the hands and feet for the
  hero's own proportions. After exporting a model into `assets/heroes3d/`, run `python lod.py <id>` for the middle and
  far versions; a new hero also needs its hand length in `heromesh.HAND`. Check with `tools/shot_hero_models.py`.
- Sculpt the mouth closed (`Lips` = an upper and a lower tube that touch). `heromesh.LiveFace` turns the `EyeWhite`, `Iris`
  and `Pupil` corners toward the camera and opens the mouth while the hero speaks; it needs those four material names.
