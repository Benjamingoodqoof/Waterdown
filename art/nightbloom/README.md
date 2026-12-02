# Nightbloom (floor 3)

Replaces the Litter stack on the reworked floor 3. It's a tall shadow figure that a houseplant
has grown through. A moonflower has bloomed where its head should be, with a single eye in its
throat. Glossy leaves burst out of its collar like a ruff, and vines grow out of the shadow and
wind down its body and limbs.

This is a rebuild of your own `Nightbloom.blend`. It keeps your idea, your textures, your
material names and your rig, and redoes the shapes.

![before and after](renders/before_after.png)

![turnaround](renders/nightbloom_turnaround.png)

![head](renders/nightbloom_head.png)

![in the dark](renders/nightbloom_dark.png)

## What was off, and what changed

- **The body was an anatomical mannequin:** squared shoulder pads, a flat, boxy torso of even
  width (half as deep as it was wide), noodle arms hanging dead straight, claw hands and flat
  flipper feet. It read as a man in a black bodysuit, which fought the dreamcore look. It's now
  one smooth, simplified silhouette, matte black with no muscles or anatomy:
  - The shoulders slope up into the neck, and the upper back is rounded into a slight hunch.
  - The torso tapers to a narrow waist.
  - The limbs are long and taper from full at the top to thin wrists and ankles.
  - The hands are slender, with long fingers that hang relaxed.
  - The feet are small and pointed.
- **The head floated:** the flower sat on a thin stem coming from behind the shoulders, and
  from the side it was a long trumpet pointing up and forward. It now sits low, right on the
  collar, framed by the ruff, so it reads as the head. Its stem rises out of the shadow's neck
  into the back of the flower.
- **The flower didn't read as a flower:** from the front it was a white pentagon. It's now five
  rounded petals, notched apart, with the green band of your texture down the middle of each
  one. The petals curl back a little at the tips. Behind the face, the throat swells into a
  bulb that holds the eye, then narrows into a green calyx.
- **The eye was small and sunk in the trumpet:** it's bigger now, a third of the flower's width,
  and bulges out of the throat behind a maroon lip (the dark centre of your flower texture).
- **The vines were wrapped at random:** they were evenly spread like a garland, with a lawn of
  grass on one shoulder. Now they're placed by hand:
  - A dense ruff of big leaves bursts out of the collar, a few rising behind the flower.
  - Five vines grow out of the shadow there: across the chest and down the right leg, down the
    left arm onto the back of the hand, down the back onto the left thigh, round the right
    upper arm, and a short one on the chest.
  - Leaves get smaller and younger (lime) toward the vine tips, and little white flowers are
    tucked in here and there.
  - The grass is gone.

## Files

| File | What it is |
|---|---|
| `nightbloom.blend` | The model, rigged and skinned, with your materials (textures linked from `textures/`, as before) |
| `export/Nightbloom.fbx` | The same for Roblox's 3D Importer, textures embedded |
| `textures/` | Your three maps, unchanged |
| `renders/` | The previews above |
| `src/nightbloom_build.py`, `src/nightbloom_export.py` | The scripts that make them |

## For Roblox

- **Size:** 7.8 studs tall, with the origin at the pelvis and the soles 3.59 studs below it.
  That's the same as your model, so your HipHeight and hitbox still fit.
- **Rig:** the same 57 bones, with the same names and hierarchy, moved to fit the new body. The
  one rename is a mesh: the eye's mesh is now `Eyeball` instead of `Eye`. Roblox matches
  animation tracks to parts and bones by name, so a mesh called `Eye` would take the `Eye`
  bone's track and freeze.
- **Meshes:** `Body`, `Flower`, `Eyeball`, `PlantsTorso`, `PlantsArms`, `PlantsLegs`, about 41k
  triangles in all and under 14k each. Every vertex has at most four bones, as Roblox requires.
- **Leaves and petals have a front and a back,** so they show from both sides without
  `DoubleSided`.
- **The FBX carries the colour maps only.** For the leaves' and the flower's gloss, set
  `textures/nightbloom_plants_roughness.png` as the `RoughnessMap` of their SurfaceAppearance
  (Roblox reads roughness from the red channel, like your material did).
- **No animations yet.** The rest pose stands upright with its arms hanging.

## Rebuilding

Needs `pip install bpy scikit-image` (Blender as a Python module, and marching cubes). From `src/`:

```bash
python3 nightbloom_build.py ../nightbloom.blend   # the model, rig and skinning
python3 nightbloom_export.py ../nightbloom.blend ../export
```

How it's built:

- **Body:** a signed distance field made of capsules and ellipsoids blended together, meshed with
  marching cubes and decimated. Its normals come from the smooth shape, so it shades evenly. Its
  proportions are the joint positions `J` and the shapes in `body_sdf()`.
- **Flower:** rows of rings, from the throat out over the petals and back down into the calyx
  (`FLOWER_ROWS`, `outline()`).
- **Vines:** `vine_specs()` holds the guide points they follow over the body. Each one is
  projected onto the surface.
