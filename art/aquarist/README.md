# The Aquarist (floor 1)

Replaces Dewey (the poster monster) on the reworked floor 1. He's a tall jointed doll, about 10
studs to the tips of his fins: a fishbowl for a head with a white mask and orange fins, a
ribcage holding a glass tank with a koi in it, and long thin limbs.

The model and rig are your own (`aquarist.blend`). These are his Idle, Walk and Run, reworked, and two
extra idles. Your Kill action is in the file untouched.

## Files

| File | What it is |
|---|---|
| `aquarist.blend` | Your model and rig, with the new animations (and your Kill) |
| `export/Aquarist_Idle.fbx`, `_Idle2.fbx`, `_Idle3.fbx`, `_Walk.fbx`, `_Run.fbx` | One animation each, for the Animation Editor's FBX import |
| `export/Aquarist_Roblox.blend` | The same as `aquarist.blend`, for exporting the actions with your plugin |
| `src/aquarist_animate.py`, `src/aquarist_export.py` | The scripts that make them |

The textures aren't packed into the .blend (their paths point to `textures/roblox/`), so the
FBX files carry the rig and meshes but no textures. They're only for the animations; keep the
model you already imported.

## Animations

All five are in place (the Humanoid does the moving), loop seamlessly (the last frame equals
the first), and are keyed on every frame. **They're at 24 fps**, as your file was, so your Kill
keeps the timing it was made at. The legs were solved with IK while animating, then written
out as plain rotation keys, so nothing needs a constraint or a special exporter. Only
`LowerTorso` has translation keys; every other bone is rotation only.

His look: the body moves with weight, but **the bowl is carried level**, as if it's full of
water. The head holds its angle in the world while the body bobs, leans and twists under it, so
his gaze stays locked ahead even at a sprint. The koi swims in the chest tank and gets sloshed
about when he moves, and the ribs rattle on every footfall.

| Action | Length | Feel |
|---|---|---|
| `Idle` | 144 frames (6 s) | Standing tall with his weight on one leg, shifting it to the other and back. Two slow breaths that open the ribcage. He looks slowly to his right, then the bowl jerks over into a sudden doll-like tilt, the mask slipping a little; he holds it, then eases back. His long fingers ripple shut and open, little finger first, one hand then the other. The koi swims a lap of the tank |
| `Idle2` | 144 frames (6 s) | A variant of `Idle`: the same stance, breathing and fingers, but he looks slowly to his left instead, and the bowl tips over the other way, a little sooner and a little less; his weight goes over to the right leg earlier, and the left hand's fingers ripple first |
| `Idle3` | 144 frames (6 s) | A variant of `Idle`: he keeps his weight on the left leg and looks down at the floor in front of him, the bowl tipping over a little; then it ticks back up and glances right, then left, and settles. The right hand curls and opens slowly, and later the left index finger taps twice against the thumb |
| `Walk` | 26 frames (1.08 s) | Long, deliberate strides, heel to toe. The hips sway over the planted foot and turn with the stride, the chest turns against them. The long arms swing loosely, the forearm and hand trailing the upper arm. The bowl stays level and steady |
| `Run` | 14 frames (0.58 s) | A chase, flat out. He runs hunched right over, the bowl tipped toward you and cocked to one side, staring you down while the body pounds along under it. The long arms hang a little out from his sides and swing big and loose from the shoulder, the forearms and hands dragging behind the swing, the fingers held in a loose, splayed claw. Long strides with the body in the air between them, the heel kicked up high behind and the knee driven through; each foot comes down flat and heavy, and the chest jolts forward with it |

**The three idles are variants of one idle.** They share their first and last frame (the same
pose, exactly), and none strays far from it, so he can break into a walk at any moment without
it looking odd. Pick one at random each time he stops, so it isn't always the same look and the
same tilt; or loop one and switch to another when its track loops (`track.DidLoop`).

### What was wrong with the old ones

- **Feet:** the walk's planted feet skated (up to 0.08 studs a frame) and sank into the floor;
  the run's sank up to 0.1 studs. Now planted feet stay exactly where they landed, and nothing
  goes through the floor.
- **No weight:** everything moved on even sine waves. Now the pelvis rises and falls with the
  legs (it's worked out from where the planted feet are, so the legs never stretch or snap
  straight), the hips sway and turn, the chest counter-turns, and the arms trail and whip.
- **The run:** both arms reached forward the whole time and never swung back, and the body
  folded over. Now it's a real sprint: arms pumping through, a forward lean, a flight phase.

### Speed

The feet are matched to these ground speeds (1 Blender unit = 1 stud, the scale your model is
at):

- **Walk:** 6.9 studs/s
- **Run:** 30.5 studs/s

At any other WalkSpeed, scale the track so the feet don't skate:
`track:AdjustSpeed(humanoid.WalkSpeed / 30.5)` for the run, `/ 6.9` for the walk. If you scale
the model in Studio, scale these numbers by the same amount.

### Importing

Import each `Aquarist_<Action>.fbx` with the Animation Editor's FBX import onto your Aquarist,
or open `export/Aquarist_Roblox.blend` and export the actions on `Aquarist_Rig` with your plugin,
as before.

**If the mask stays frozen in Studio:** the mesh `Mask` has the same name as the bone `Mask`.
Roblox matches animation tracks to parts and bones by name, so a part named like a bone can take
that bone's track. Renaming the mesh (for example to `MaskMesh`) avoids it.

## Rebuilding

Needs `pip install bpy` (Blender as a Python module). Uses `../shared/anim_core.py`. From `src/`:

```bash
python3 aquarist_animate.py ../aquarist.blend ../aquarist.blend   # rebuilds the five animations (the rest of the file is kept)
python3 aquarist_export.py ../aquarist.blend ../export            # the FBX files and Aquarist_Roblox.blend
```

The gaits are tuned at the top of each function in `aquarist_animate.py`: `WALK` and `RUN` hold
the stride, how long a foot is down (`duty`), the step height and the foot angles. The ground
speed is printed when it runs.
