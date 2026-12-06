# The Attendant (floor 3)

The floor-3 monster for the eco hotel, replacing Nightbloom. He's a very tall, thin hotel attendant in a glossy
porcelain-white double-breasted uniform with lime piping and gold buttons. His head is a lime glass bulb on a
chrome-and-glass neck, behind a white pod mask with a deep black slit. Four glass leaves cup the bulb, and he wears
a white pillbox cap. His hands are huge porcelain claws.

The model was first built in another chat. Four passes here refine it against the concept
(`concept/attendant_concept.png`), using the blueprint sheet only as a guide.

![turnaround](renders/turnaround.png)

Front, 3/4, side and back, orthographic.

![concept vs model](renders/concept_vs_model.png)

Concept on top, model below, at the same height (8.6 studs to the top of the cap), orthographic.

![before and after](renders/before_after.png)

The model as it came in (top) and as it is now (bottom).

## Animations

So far the Idle, the Walk and the Run. They're keyed into `Attendant.blend` and exported to `export/` (see Files). It is 30 fps, in
place, loops seamlessly (the last frame equals the first) and uses plain rotation keys, plus location keys on
`LowerTorso`. The list of every monster's animations is in [ANIMATIONS.md](../ANIMATIONS.md).

No animation plays from the bind pose (arms hanging stiffly out to the sides, legs locked): each has its own pose.

### Idle (180 frames, 6 s, loops)

![Idle stance and a claw flex](renders/idle_keyframes.png)

What he plays whenever he stands still between moves, so it's an even loop with no one-off moment in it.

**The stance: a predator keeping up a professional front.**

- **Professional:** upright, chest up and shoulders square, his back straight. His feet are neat, a little apart.
- **Predatory:**
  - He hinges forward at the hips (3°) and leans in from the chest (7°).
  - His neck pushes forward, with the head tipped back against it so it stays level, looking just down and
    ahead at whoever is in front of him.
  - His knees are soft (about 12°), with the right foot set back and turned out, so he's ready to move.
  - His arms are carried forward of the coat, elbows bent about 50°, wrists cocked. The claws are fanned and
    half-hooked back toward his legs.

**Over the loop:**

| Time | What moves |
|---|---|
| Whole loop | He swells twice, slowly (3 s each): the chest lifts 2.4°, the hips rise 0.016 studs, and the arms and head ride part of it. It's controlled, not a heaving human breath. The feet stay planted |
| 0.1-3.4 s | His left claws flex: the fingers hook in one after another, little finger first, about 36° more from knuckle to tip. They hold, then ease back open. The thumb and wrist close a little with them |
| 3.1-6.4 s | His right claws do the same (the last of it runs into the start of the next loop) |

- **His whole body breathes.** At the top of each swell:
  - the head moves 0.10 studs;
  - the shoulders 0.05;
  - the hands 0.03, so they never move on their own while the rest of him is still.
- **Clean:** no part passes through another at any frame (arms, hands, coat, legs).
- In Studio, play it at priority `Idle` and let it loop.

### Walk (48 frames, 1.6 s, loops)

![Walk key frames](renders/walk_keyframes.png)

Long, measured strides: two steps in 1.6 s, each foot travelling 3.2 studs while it's down. That's **3.33 studs/s**:
at any other WalkSpeed, play it with `track:AdjustSpeed(humanoid.WalkSpeed / 3.33)`. He keeps the idle's carriage:
- the hips hinged and the chest leaning in;
- the neck forward and the head level;
- the claws half-hooked.

- **Feet.**
  - Each foot lands on its heel with the leg nearly straight (about 9° at the knee) and rolls flat.
  - It peels off over the toe of its stiff loafer. The shoe rolls on its actual sole, so it never sinks into the
    floor.
  - Its foot travels back at exactly the ground speed while it's down, and comes in to land at that speed, so
    nothing slides.
  - The swinging knee folds to about 65° and the toe clears the floor by about 0.19 studs as it passes the
    standing leg.
- **Hips.** They rise and fall 0.18 studs per step, exactly as much as the legs need to reach the floor (worked
  out from the legs, then smoothed), so the knees never lock or overreach.
- **Counter-rotation, subtle.**
  - The pelvis turns 5° with each step (the leading leg's hip forward) and dips 2° toward the swinging leg,
    shifting a little over the standing foot.
  - The chest turns back against it, so the shoulders turn 3° the other way, and stay level.
- **Head.** The neck and head take all of that back, so the head stays level and looking straight ahead; it only
  rises and falls with the step.
- **Arms.** A restrained swing, 7° each way from the shoulder, each arm coming forward with the opposite leg, a
  touch late. The elbow bends a little more as it comes forward, later still.
- **Hands and claws.** They hang loose and follow the arm:
  - the hand trails the swing at the wrist (9°);
  - the claws trail it further still, joint by joint, so they curl as the arm comes forward and open out as it
    goes back.
- **Clean:** no part passes through another at any of the 48 frames, and the loop joins exactly.

### Run (20 frames, 0.67 s, loops)

![Run key frames](renders/run_keyframes.png)

The chase, where the professional front drops. Three steps a second with a moment in the air between them, each
foot travelling 3.33 studs while it's down. That's **20 studs/s**, about 6.7 studs a step: at any other WalkSpeed,
play it with `track:AdjustSpeed(humanoid.WalkSpeed / 20)`.

- **Carriage.** He pitches well forward of the walk: the hips hinge 15° and the chest leans in a further 15°, so
  his chest leans 38° (20° in the walk). The neck takes the head back, so it stays level and locked ahead, as in
  every other animation.
- **Feet.**
  - Each foot lands flat, a touch onto the ball, just ahead of him, with the knee bent about 16°. It settles flat
    and pushes off well behind him over the toe of its stiff loafer (the heel rises 30°, the knee 23°). The shoe
    rolls on its actual sole, so it never sinks into the floor.
  - Its foot travels back at the ground speed while it's down, and is already moving back as it lands, so
    nothing skids.
  - Each foot is down for a quarter of the cycle, so both are in the air for about 0.17 s between steps.
- **Legs.** The foot eases off the floor and the heel kicks up behind (the knee folds to 123°). Then the knee
  drives through and the shin reaches out, the knee straightening steadily as the foot comes down onto the floor.
  The swinging knee turns out a little so it passes clear of the standing leg.
- **Hips.** They rise and fall evenly, 0.24 studs: lowest as each foot takes his weight (the knee bends to about
  40°) and highest in the middle of the time in the air. They're set as high as the standing leg can reach, so it
  never locks or overreaches.
- **Counter-rotation.** The pelvis turns 6° with each step and dips 2.5° toward the swinging leg; the chest turns
  11° back against it, so the shoulders turn 5° the other way. Each landing jolts through the chest (3°), but the
  neck and head take all of it back, so the head only rises and falls with the stride.
- **Arms.** Long and loose, the elbows only bent about 35°. Each swings from the shoulder (27° forward, 24° back),
  coming forward with the opposite leg. The forearm drags behind the swing and bends in late as it comes forward.
- **Hands and claws.** The hands trail the swing at the wrist (16°). The claws are fanned wider and hooked
  further than in the walk, and trail it further still, joint by joint: they hook as the arm comes forward and
  open out as it goes back.
- **Clean:** no part passes through another at any of the 20 frames (arms, hands, coat, legs, and one leg or
  shoe against the other), and the loop joins exactly.
- In Studio, play it at priority `Movement`, in place of the walk when he chases.

### The coat and the shoulders in motion

![Coat and shoulder, before and after](renders/coat_shoulders_before_after.png)

- **The coat hangs from his hips.** It used to be weighted up to 72% to the thighs, so its tails followed the legs
  even where they didn't touch it, and got dragged and pinched between them. Now it's fixed to the pelvis down
  to the waist, and below that it's split into four flaps (front and back, left and right) on their own bones.
  - Every frame of every animation, the trousers are posed and tested against the coat's lining. Each flap swings
    out only as far as it must to keep 0.03 studs clear of a thigh pushing into it. Then it settles back.
  - In the run, each front flap swings out up to 25° as its knee drives through. In the walk it's up to 7°, and in
    the idle it doesn't move. The back tails are never reached by the thighs, so they always hang straight.
- **The trim moves with the jacket.** The epaulettes, the piping, the front flap and the side windows used to
  have their own, cruder weights. When the arm swung forward in the run, the epaulette tore away from the
  shoulder and the armhole piping slid over the sleeve. Now each of them copies its weights from the jacket
  surface directly under it, so it moves exactly with that surface.
- **Re-import the model.** The rig gained the four coat bones, so import `export/Attendant.fbx` again before
  using the animations.

## Fourth pass: angular hands and the last trim joins

![third pass vs fourth pass](renders/pass4_before_after.png)

Third pass on top of each pair, fourth pass below. The views are the waist corner, the collar's front, the
epaulette's tip, the epaulette from above, the back of the shoulder, and the hand from the front, in 3/4, from the
side and in perspective.

- **Hands.** Resculpted to be bony and angular like the concept's, instead of soft and lumpy.
  - *Fingers:* each bone is a straight, tapered segment, and the joints show as crisp bends, not round swellings.
  - *Claws:* straight needles that hook slightly toward the palm near the point.
  - *Back of the hand:* flatter. The metacarpals fan from the wrist and end in the knuckles, with shallow valleys
    between them. The round knuckle balls are gone.
  - *Thumb:* built the same way, and posed as one smooth arc, like a relaxed thumb:
    - it leaves the palm on the thumb side, angled out toward the leg at about 40 degrees;
    - each bone turns a little further down than the one before, with no sharp turn;
    - the claw carries on the same curve, and its point hooks in toward the fingers. It used to point straight
      down from a thumb that pointed out sideways.
- **Trim.** The last loose ends are joined.
  - *Waist:* the coat's front-edge piping starts at the bottom front corner of his right window's frame, so the edge
    runs continuously from the window down the coat. It used to start on its own just below.
  - *Collar:* the piping down his right front edge ends where the collar meets the chest, and the double-breasted
    front edge starts from that same point. One line now runs from the V across the chest. They used to end and
    start separately.
  - *Epaulettes:* the piping runs round the foot of each board, where it meets the jacket, including round the
    rounded outer tip. It used to run along the top edge and dip under the tip.
  - *Armhole seams:* each runs from the epaulette's foot down the front of the arm to the side window, then up the
    back of the arm to the epaulette again, ending in its piping at both ends. It used to tunnel under the board.

## Third pass: the thumb, the shoulders and joined-up trim

This pass keeps the second pass's sculpt, proportions and rig. It fixes the thumb, smooths the shoulders into the
sleeves, and joins the piping into one connected network.

![second pass vs third pass](renders/pass3_before_after.png)

Second pass on top of each pair, third pass below. The views are the collar, the back of the shoulder, the side
window, the back yoke, the hand from the front and the hand in 3/4.

- **Thumb.**
  - *Before:* it came straight out of the wrist, a stiff spike running down beside the palm.
  - *Now:* it grows out of the hand, as in the concept:
    - its first bone runs inside the edge of the palm;
    - it leaves the hand about 40% of the way to the knuckles, through a flat web of skin;
    - it swings out toward the leg at about 45 degrees, then hooks down, with the claw turning back in;
    - it's thicker at the root and tapers into a claw like the fingers.
- **Shoulders.**
  - *Before:* the sleeve head was hard-joined to the sleeve, which left a crease and wavy shading under the deltoid.
  - *Now:* the head is blended into the sleeve (over about 0.12 studs), so the deltoid flows smoothly into the arm
    and the chest. Its shape and width are unchanged.
- **Piping.** Every line now starts and ends on another line, or runs into the jacket.
  - *Armhole seams:* each is a closed loop that follows where the sleeve meets the jacket. It runs from the top of
    the side window, up under the epaulette and back down. It used to stop in a blunt cap.
  - *Side windows:* the frame is one closed tube, laid over the edge of the lime lining so the lining's jagged
    colour edge is hidden. The two ribs inside follow the window's curve and run into the frame at both ends,
    instead of floating. The kink and the doubled line are gone.
  - *Back yoke:* it ends on the armhole seams instead of stopping in mid-back.
  - *Collar:*
    - closed into a V at the front;
    - piped up his left front edge, round the top and down his right edge;
    - its base sinks into the jacket and follows the chest down at the front, so no dark gap shows under it.
  - *Double-breasted front edge:* one tube from the foot of the collar's V across the chest into the frame of his
    right window. It used to start on its own beside the collar.
  - *Epaulettes:* they follow the shoulder's curve across their width and along their length, instead of
    standing off it like shelves. They have rounded ends, piping all round and two gold studs.

## Second pass: sleeker and cleaner

This pass keeps the first pass's structure. The head, mask, neck, waist, proportions, rig and shoe design are
unchanged. It slims and sharpens the swollen parts, so the model reads as a deliberate sculpt rather than inflated
geometry.

![first pass vs second pass](renders/pass2_before_after.png)

![second pass details](renders/pass2_details.png)

First pass on top of each pair, second pass below: shoulders, hands, shoes.

- **Shoulders.**
  - *Before:* the sleeve head was a near-round ball (about 0.50 x 0.51 x 0.54 studs) that swelled up past the
    shoulder line.
  - *Now:* it's a deltoid, an egg shape drawn out along the upper arm (about 0.41 across and 0.62 long). It caps
    the top of the arm and tapers into the sleeve. It blends into the chest more tightly, so a faint groove
    separates shoulder from chest instead of one swollen mass.
  - *Still broad:* the deltoid sits a little further out, so the shoulders keep their width: half-width at
    shoulder height went from 1.17 to 1.15 studs (the concept's is about 1.18).
  - *Epaulettes:* 0.05 studs shorter, to sit on the new shoulder.
- **Upper torso.** The chest and upper back are a few percent slimmer:
  - chest half-width 0.74 to 0.71 studs;
  - chest depth in front 0.50 to 0.465;
  - back 0.51 to 0.485;
  - the row under the arms 0.84 to 0.81.

  The waist is unchanged, so the taper is as strong as before. The lime glass side windows narrow with the
  chest.
- **Hands.** Same bones, so the hands and claws are just as long.
  - *Palm:* thinner front to back and a little narrower at the knuckles. The heel of the hand and the tendon
    ridges are leaner.
  - *Fingers:* about 7% thinner at the base, and they taper steadily from the knuckle instead of staying even for
    two thirds of their length. They draw out into finer needle claws.
  - *Joints:* the finger joints are long, bony swellings along the digit instead of round balls, and the
    knuckles stay defined, so the hands are slimmer without being simplified.
- **Shoes.** The same loafer design (toe box, high vamp, arched sole, block heel), about 9% narrower at the
  widest point (half-width 0.197 to 0.180 studs). The toe is a touch lower and finer, and the shoes sit slightly
  closer together.
- **Surface.** The jacket and hands are sampled more finely, with more triangles and more surface relaxing,
  so the shoulders, chest and fingers are smooth and even. The jacket went from 7,600 to 8,500 triangles and
  each hand from 4,600 to 4,900.

## First pass: what was off, and what changed

- **Arms and shoulders.**
  - *Before:* each sleeve swelled into a big ball behind the shoulder, and the arm hung from the back of the
    body.
  - *Now:* the shoulders are broad and square like the concept's. A near-level shoulder line runs from the collar
    out to the epaulettes, then rounds over into the sleeve head (a round ball in the first pass, a deltoid since
    the second). The arm hangs from under the end of the shoulder and overlaps the torso's back half instead of
    sitting behind it. From the front it angles out to the elbow and wrist as in the concept. The upper arm is
    slimmer. The epaulettes are wider and thicker, and lie on the shoulder with their gold studs at the outer end.
- **Torso.** A deeper chest pushing forward and a rounded upper back, as in the concept's profile. The upper torso
  keeps its slight 3° forward lean.
- **Hands.**
  - *Before:* the fingers fanned out like a rake.
  - *Now:* the palm faces the thigh. The fingers are gently spread, hook in toward the palm and draw out into long
    claws. The thumb hangs beside them instead of sticking out sideways (reshaped again in the third and fourth passes), and the
    knuckles and digits are a little fuller.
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
| `Attendant.blend` | The rigged model with its animations (the `Idle`, `Walk` and `Run` actions on `Attendant_Rig`). 1 Blender unit = 1 stud, he faces -Y, and the floor is at z = -4.3 (hips at the origin). Scene at 30 fps |
| `export/Attendant.fbx` | The rigged model in its rest pose, with the palette textures embedded, for importing into Studio |
| `export/Attendant_Idle.fbx`, `export/Attendant_Walk.fbx`, `export/Attendant_Run.fbx` | The animations, to import with the Animation Editor (rig and meshes, no textures) |
| `export/Attendant.glb` | The model with every animation |
| `export/Attendant_Roblox.blend` | The .blend with every action and its textures packed, for exporting with a Roblox plugin |
| `textures/attendant_palette_*.png` | One 256 px palette atlas (4 x 4 colour cells: color, roughness, metalness) for every opaque part. Each face sits in one cell, so colours break exactly on mesh edges. `_coat.png` is a Blender-only clearcoat mask |
| `concept/attendant_concept.png` | The concept turnaround |
| `renders/` | The stills above |
| `src/` | The scripts that build all of it (see Rebuilding) |

## Parts and budget

| MeshPart | Triangles | Roblox setup |
|---|---|---|
| HeadShell (mask, slit, cap, leaf rims) | 9,476 | SurfaceAppearance: palette ColorMap, RoughnessMap, MetalnessMap |
| Glass (bulb, leaves, neck tube, torso core) | 6,544 | No texture: Material Glass, a dense olive-lime Color (about `#7DA51E`), Transparency about 0.2 |
| Torso (the jacket shell with both upper sleeves, and the collar) | 9,903 | Palette atlas |
| Trim (piping, buttons, emblem, name bar, epaulettes, the chrome neck) | 9,796 | Palette atlas |
| CoatTails | 8,936 | Palette atlas |
| Arms (forearms, elbow rings, cuffs) | 5,208 | Palette atlas |
| Hands | 9,885 | Palette atlas |
| Legs (the trousers and lime stripes) | 9,448 | Palette atlas |
| Shoes | 9,264 | Palette atlas |
| **Total** | **78,460** | |

Every part is under 10k triangles, and every vertex has at most 4 bone weights. Every vertex is weighted, and the
weights are normalised.

The head's MeshPart is called `HeadShell`, not `Head`. Roblox matches animation tracks to parts and bones by name, so
a part named `Head` would take the `Head` bone's track, and the head would stay frozen while the rest moved. The
build stops with an error if a mesh is ever named like a bone. If you imported the earlier model with a `Head` part,
re-import `export/Attendant.fbx` before using the animations.

## Rig (`Attendant_Rig`, 56 bones, 54 deforming)

The bones use R15-style names like the other monsters:

- `Root`, `HumanoidRootNode`, `LowerTorso`, `UpperTorso`, `Neck`, `Head`
- the arms
- hands with three-segment fingers and thumbs (the claws are the last segment)
- the legs and feet

Extra bones:

- `MaskLeft`, `MaskRight`: the two halves of the mask, so the slit can open.
- `LeafLeft`, `LeafRight`: the pair of leaves on each side (flare, flinch, droop).
- `CoatFrontLeft`, `CoatFrontRight`, `CoatBackLeft`, `CoatBackRight`: the coat's four flaps, hinged at the waist.
  The animations swing them out only where a thigh pushes them (see above).

The forward lean is baked into the rest pose, so the rig has no pose offsets. The upper sleeves and sleeve heads are
part of the jacket surface. Their weights blend from the torso to the arm across the shoulder, so the shoulder
stretches instead of tearing. Everything lying on the jacket (the epaulettes, the piping, the front flap, the side
windows) copies the weights of the jacket surface under it. The coat follows the pelvis, and below the waist its
four flaps. Each trouser vertex follows the leg it is nearer to, so the legs separate cleanly
when they swing apart instead of webbing across the inseam. The two sides only blend at the seat. The hem follows
the shin, not the foot, so it doesn't fold when the ankle bends. The shoes are rigid to the feet.

## Rebuilding

The scripts run on Blender's Python module (`pip install bpy`):

```
python3 src/build.py            # writes Attendant.blend next to src/; or pass another path
python3 src/at_animate.py       # keys the animations into Attendant.blend
python3 src/at_export.py        # writes export/ from Attendant.blend
```

`build.py` rebuilds the file from scratch, without any actions, in about 30 seconds. It also rewrites the palette
textures in `textures/`. So always run `at_animate.py` after it, then `at_export.py`.

- `build.py` loads the modules in order through `at_build.py`.
- The animations are in `at_animate.py`, one function per action, built on the shared `anim_core.py`. The idle
  stance is the `POSE` table (hips, chest, neck and head angles, where the feet and wrists go, which way the hands
  and palms face, the claws' half-hook and fan). The arms and legs reach those points by IK, then everything is
  keyed as plain rotations. The claw flex's timing and angles are in `claws`. The walk is the `WALK` table (stride,
  timing, foot roll, the pelvis's turn, dip and sway, the arm swing and how late the hand and claws trail it).
  The run is the `RUN` table (stride and timing, where the feet land and push off, the heel kick, the foot's roll,
  the bounce and when the hips are lowest, the lean, the pelvis's turn and the chest's jolt, the arms' hang and swing, the claws' hook
  and fan).
- The shapes are plain tables you can edit:
  - torso: `TORSO` in `at_body.py`
  - coat: `SKIRT`
  - legs: `LEG`, `LEG_X`
  - shoes: `SHOE`
  - head: `BULB`, `LEAVES` in `at_head.py`
  - bones: `_ARM`, `_LEG`, `HEAD_Y`, `NECK0`/`NECK1` in `at_rig.py`
- The jacket, trousers, mask and hands are signed distance fields, meshed, relaxed along the surface and shaded
  with the field's own normals.
