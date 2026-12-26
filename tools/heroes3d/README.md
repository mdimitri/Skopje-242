# 3D people

Builds the skinned models in `assets/heroes3d/`: the 24 heroes after their avatar pictures in `assets/likovi/`, and the 77
street models (including the player placeholder) (`npc-<role>.glb`).

    pip install bpy scikit-image pillow numpy
    cd tools/heroes3d && python export.py stojan ../../out

Five heroes are sculpted by hand (`h_<id>.py`). Everybody else is a few lines of measurements, colours, clothes and things
to hold in `cast_people.py`, sculpted by `people.py`. `--mesh` skips the renders and sample animations.
`sdf.py` sculpts and reduces blobs, `body.py` builds the welded body and its weights, `build.py` makes the Blender scene.

- Skeleton: the 15 bones of `src/herobody.py` with the same names (`arm-1` = right arm). Rest pose is an A-pose; joint
  positions follow each avatar's proportions, so game poses transfer as rotations (`poses.py`).
- One body mesh per hero plus a separate mesh per hand prop, each bound to the same skeleton; one UV layout per mesh.
- Material slots are named `<id>_<part>` and hold flat placeholder colours.
- In the game: `src/heromesh.py` loads the GLB, poses it with the game's frames and solves the hands and feet for the
  hero's own proportions. After exporting a model into `assets/heroes3d/`, run `python lod.py <id>` for the middle and
  far versions; a new person also needs the hand length in `heromesh.HAND`. Check with `tools/shot_hero_models.py`.
- Sculpt the mouth closed (`Lips` = an upper and a lower tube that touch). `heromesh.LiveFace` turns the `EyeWhite`, `Iris`
  and `Pupil` corners toward the camera and opens the mouth while the hero speaks; it needs those four material names.
