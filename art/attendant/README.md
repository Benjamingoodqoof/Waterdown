# The Attendant (floor 3)

The floor-3 monster for the eco hotel, replacing Nightbloom. He's a very tall, thin hotel attendant in a glossy
porcelain-white double-breasted uniform with lime piping and gold buttons. His head is a lime glass bulb on a
chrome-and-glass neck, behind a white pod mask with a deep black slit. Four glass leaves cup the bulb, and he wears
a white pillbox cap. His hands are huge porcelain claws.

The model was first built in another chat. This pass refines it against the concept (`concept/attendant_concept.png`),
using the blueprint sheet only as a guide.

![concept vs model](renders/concept_vs_model.png)

Concept on top, model below, at the same height (8.6 studs to the top of the cap), orthographic.

![before and after](renders/before_after.png)

The model as it came in (top) and after this pass (bottom).

## What was off, and what changed

- **Arms and shoulders.**
  - *Before:* each sleeve swelled into a big ball behind the shoulder, and the arm hung from the back of the
    body.
  - *Now:* the shoulders are broad and square like the concept's. A near-level shoulder line runs from the collar
    out to the epaulettes, then rounds over into a big round sleeve head. The arm hangs from under the end of the
    shoulder and overlaps the torso's back half instead of sitting behind it. From the front it angles out to the
    elbow and wrist as in the concept. The upper arm is slimmer. The epaulettes are wider and thicker, and lie on
    the shoulder with their gold studs at the outer end.
- **Torso.** A deeper chest pushing forward and a rounded upper back, as in the concept's profile. The upper torso
  keeps its slight 3° forward lean.
- **Hands.**
  - *Before:* the fingers fanned out like a rake.
  - *Now:* the palm faces the thigh. The fingers are gently spread, hook in toward the palm and draw out into long
    claws. The thumb hangs beside them instead of sticking out sideways, and the knuckles and digits are a little
    fuller.
- **Coat and hips.** The coat tails flare like the concept's peplum: about ±0.75 studs at the hem corners, with
  the front points angling forward. The back tails stand a little off the seat and hang lower.
- **Legs.** The legs are closer together, with a slimmer shin, a knee and a fuller calf in profile.
- **Shoes.** Chunky loafers now:
  - a tall, round toe box and a vamp rising to a high instep;
  - toes turned out a little more, as in the concept's front view;
  - a sole that follows the upper from the toe back under a lifted arch to a dark block heel. It used to be a
    flat plank.
- **Head and mask.**
  - *Mask:* it was a drop hanging in front of the bulb. Now it's a shell lying on the bulb, its front running in
    one convex curve down to a beak-like point under the bulb.
  - *Bulb and neck:* the bulb sits higher, on a visible slanting neck: a lime glass tube between chrome rings,
    rising out of the collar.
  - *Leaves:* the near leaf no longer fans out so far in 3/4 view.

![head](renders/detail_head.png)

![shoulders](renders/detail_shoulders.png)

![hands](renders/detail_hands.png)

![legs and hands](renders/detail_lower.png)

![shoes](renders/detail_shoes.png)

![stress pose](renders/pose_test.png)

The stress pose (arm raised out, elbow bent hard, high step, head turned and tipped) checks that the new shoulders,
neck, knees and shoes deform cleanly.

## Files

| Path | What it is |
|---|---|
| `Attendant.blend` | The rigged model. 1 Blender unit = 1 stud, he faces -Y, and the floor is at z = -4.3 (hips at the origin). Scene at 24 fps, no actions yet |
| `textures/attendant_palette_*.png` | One 256 px palette atlas (4 x 4 colour cells: color, roughness, metalness) for every opaque part. Each face sits in one cell, so colours break exactly on mesh edges. `_coat.png` is a Blender-only clearcoat mask |
| `concept/attendant_concept.png` | The concept turnaround |
| `renders/` | The stills above |
| `src/` | The scripts that build all of it (see Rebuilding) |

## Parts and budget

| MeshPart | Triangles | Roblox setup |
|---|---|---|
| Head (mask, slit, cap, leaf rims) | 9,476 | SurfaceAppearance: palette ColorMap, RoughnessMap, MetalnessMap |
| Glass (bulb, leaves, neck tube, torso core) | 6,544 | No texture: Material Glass, a dense olive-lime Color (about `#7DA51E`), Transparency about 0.2 |
| Torso (the jacket shell with both upper sleeves, and the collar) | 8,784 | Palette atlas |
| Trim (piping, buttons, emblem, name bar, epaulettes, the chrome neck) | 8,894 | Palette atlas |
| CoatTails | 8,636 | Palette atlas |
| Arms (forearms, elbow rings, cuffs) | 5,208 | Palette atlas |
| Hands | 9,200 | Palette atlas |
| Legs (the trousers and lime stripes) | 9,448 | Palette atlas |
| Shoes | 9,284 | Palette atlas |
| **Total** | **75,474** | |

Every part is under 10k triangles, and every vertex has at most 4 bone weights. Every vertex is weighted, and the
weights are normalised.

## Rig (`Attendant_Rig`, 52 bones, 50 deforming)

The bones use R15-style names like the other monsters:

- `Root`, `HumanoidRootNode`, `LowerTorso`, `UpperTorso`, `Neck`, `Head`
- the arms
- hands with three-segment fingers and thumbs (the claws are the last segment)
- the legs and feet

Extra bones:

- `MaskLeft`, `MaskRight`: the two halves of the mask, so the slit can open.
- `LeafLeft`, `LeafRight`: the pair of leaves on each side (flare, flinch, droop).

The forward lean is baked into the rest pose, so the rig has no pose offsets. The upper sleeves and sleeve heads are
part of the jacket surface. Their weights blend from the torso to the arm across the shoulder, so the shoulder
stretches instead of tearing. The shoes are rigid to the feet.

## Rebuilding

The scripts run on Blender's Python module (`pip install bpy`):

```
python3 src/build.py            # writes Attendant.blend next to src/; or pass another path
```

This rebuilds the file from scratch in about 20 seconds. It also rewrites the palette textures in `textures/`.

- `build.py` loads the modules in order through `at_build.py`.
- The shapes are plain tables you can edit:
  - torso: `TORSO` in `at_body.py`
  - coat: `SKIRT`
  - legs: `LEG`, `LEG_X`
  - shoes: `SHOE`
  - head: `BULB`, `LEAVES` in `at_head.py`
  - bones: `_ARM`, `_LEG`, `HEAD_Y`, `NECK0`/`NECK1` in `at_rig.py`
- The jacket, trousers, mask and hands are signed distance fields, meshed, relaxed along the surface and shaded
  with the field's own normals.
