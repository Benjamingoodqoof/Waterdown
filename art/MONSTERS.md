# REM CYCLE: the monsters

This file shows each monster made for the game, with its renders and what it is. Each
monster's own README has the full details: parts, textures, importing, the rig and how to
rebuild it. [ANIMATIONS.md](ANIMATIONS.md) covers all the animations, and [KILLS.md](KILLS.md)
covers the kills.

The Aquarist, who replaced Dewey on floor 1, isn't covered here.

## At a glance

| Monster | Floor | Height in Studio | What it is | Its trick | Kill |
|---|---|---|---|---|---|
| [Dewey, the poster monster](#dewey-the-poster-monster) | 1 (replaced by the Aquarist) | 10 studs | A gaunt figure made of soaked company posters, wearing a cracked mascot mask | None | Neck snap |
| [CRT Man, the Stand-In](#crt-man-the-stand-in) | 2 | 11 studs | A very tall man in a long orange suit with a CRT monitor for a head | Copies a player: their face comes up on his screen, then he glitches into them | Collar grab (and a choke lift in disguise) |
| [The Litter](#the-litter) | 3 | Stack 10 studs, litterlings 1.2 studs | A swarm of knee-high, hairy, eight-legged creatures, and the monster they make by climbing onto each other | Pours out of the vents, then forms the stack and scatters again | Bite |
| [The Receiver](#the-receiver) | 4 | 10 studs | A hunched man made of coiled phone cord, with a water-filled glass phone for a head | Fake phone calls (the dial in his chest spins), and he glows red in the floor-4 alarm | Neck grab and stab |
| [The Attendant](#the-attendant) | 3 (the eco hotel) | 8.6 studs | A very tall hotel attendant in a porcelain-white uniform, with a glass-bulb head behind a slit mask, glass leaves and huge claw hands | None yet | None yet |
| [Nightbloom](#nightbloom) | 3 (replaced by the Attendant) | 7.8 studs (not in Studio yet) | A smooth shadow figure with a moonflower head holding one eye, wrapped in vines | None yet | None yet |

The heights are the sizes you set the models to in Studio, next to a 5-stud R6 player.

---

## Dewey, the poster monster

**Floor 1, replaced by the Aquarist.** Folder: [`poster_monster/`](poster_monster/README.md)

![Dewey turnaround](poster_monster/renders/turnaround.png)

A gaunt, 9 ft figure made of the building's own promo posters, soaked through, wearing a
cracked plastic mask of the company's droplet mascot.

- **Body:** a pinched waist, a long thin neck, and arms so long that the rolled-poster claws
  hang past the knees. It's one papier-mâché body underneath, so everything grows out of the
  torso.
- **Posters:**
  - Glossy Frutiger Aero ads (glass towers, bubbles, tropical fish, rainbows) selling a
    "promised future" ("Smile. Tomorrow is watching.").
  - They're glued on in overlapping rows like shingles and water-damaged, with tide lines,
    running ink and mould. The lower body is the most soaked.
  - Six sheets peel away from the body and flutter.
- **Chest:** torn open on one side, with rolled-poster ribs hanging off a rolled-poster
  sternum.
- **Mask:** taped crooked onto a balled-up head of posters. It has deep empty eye sockets
  with black streaks running from them, and a painted grin cut open with a knife. It's cracked
  through, with a chunk missing.

![Dewey's mask](poster_monster/renders/idle_studio_head.png)

![Dewey in the atrium](poster_monster/renders/atrium_low.png)

**How he moves:** he's paper, so his steps are light, landing toes first. He walks as a slow,
crouched stalk with his arms dragging behind him. His run leans in, with the long arms
swinging loose like pendulums and his head locked ahead.

**Animations:** Idle, Walk, Run, Kill.

**Kill, a neck snap:** he clamps his claws on the player's head, pulls their face up to his
mask, snaps their neck and drops them. From the player's eyes, the cracked mask fills the
view, then the view whips round.

---

## CRT Man, the Stand-In

**Floor 2.** Folder: [`stand_in/`](stand_in/README.md)

![CRT Man turnaround](stand_in/renders/studio_turnaround.png)

A very tall, very thin man, 8.75 ft, in a long orange suit, with a boxy 90s CRT monitor where
his head should be. He stands slightly stooped, the monitor tipped forward.

- **Head:** a chunky orange plastic monitor with vents, four buttons and a power button.
  - A green light shows he's watching.
  - A sticker on the side reads "PROPERTY OF ORANGE COURT, ASSET 2-0417".
  - The screen shows warm static, scanlines and a NO SIGNAL box.
- **No neck:** two thick cables twist up out of his collar into the monitor. A third hangs
  from the back of the monitor down to his knees, ending in a blue VGA plug, and sways as he
  walks.
- **Suit:**
  - A long single-breasted orange coat down past his knees, with a cream shirt and a narrow
    dark tie.
  - Creased trousers and brown dress shoes.
  - Long, thin, pale peach fingers.

![CRT Man's head](stand_in/renders/studio_head.png)

![CRT Man in a dark hallway](stand_in/renders/hall_hallway.png)

**His trick: copying a player.** He picks someone, and their face comes up on his screen. He
grabs both sides of the monitor and wrenches at it while his body glitches apart, then he
steps out looking exactly like them. The screen is its own part (`Screen`), so the game can
put the player's headshot on it.

**Animations:** Idle, Walk, Run, Transform, TransformLoop, Kill, and a disguised kill.

**Kill, a collar grab:** he grabs the player by the collar and holds their face to his
screen. Their avatar shows on it with static building, until they die. **In disguise** he
kills as the copied player instead: a stop-motion walk over, then a one-handed choke lift.

---

## The Litter

**Floor 3.** Folder: [`litter/`](litter/README.md)

![The stack turnaround](litter/renders/stack_turnaround.png)

A swarm of knee-high black creatures that pour out of the air vents, and the hunched, 9 ft
monster they make when 30 of them climb onto each other.

**A litterling:**

![A litterling](litter/renders/litterling_close.png)

- **Size:** about 1.2 studs tall and 2.4 studs across its legs.
- **Body:** lumpy and tick-like, with a pinched waist and a bloated, folded back. It's black
  and leathery where it's bare, and elsewhere it's covered in coarse, matted hair with vent
  dust and lint caught in it.
- **Face:** six wet black eyes (two big, four small) with a pale eyeshine that glints in the
  dark. Under them is a wide, lipless mouth with two rows of yellowed needle teeth.
- **Legs:** eight thin, jointed, hairy legs whose knees rise above the body, ending in hooked
  claws.

**The stack** is 30 litterlings clinging on at every angle:

- **Body:** a barrel torso of ten creatures, a head of two, and arms and legs that are chains
  of them.
- **The mass:** the ones packed in the middle are crushed into a lumpy mass, with legs jutting
  out and eyes peering from the gaps.
- **Hands and feet:** the creature at the end of each arm spreads its legs into five clawed
  fingers, and the ones at the bottom splay theirs on the floor as toes.
- **Movement:** it never stops heaving. The creatures keep shifting and looking about, and
  every footstep sends a wobble up through them.

![The swarm](litter/renders/swarm.png)

**Its trick: the swarm becomes the stack.** Litterlings scurry out of the vents. In `Form`,
they crawl up over each other into the stack, with the head going on last before it rears up.
In `Scatter`, they crawl back down and scuttle outward into a ring. Their eyeshine glints back
at the player in a dark hallway.

**Animations:**
- **The stack:** Idle, Walk, Run, Form, Scatter, Kill.
- **A litterling:** Idle, Walk, Run.

**Kill, a bite:** the stack pins the player's arms and hoists them up to its head creature. It
bites down over their head, thrashes them and throws them down.

---

## The Receiver

**Floor 4.** Folder: [`receiver/`](receiver/README.md)

![The Receiver turnaround](receiver/renders/studio_turnaround.png)

An 8 ft man made entirely of thick, tangled, coiled black phone cord.

- **Head:** a smoked black glass desk phone with an empty cradle.
  - It's two-thirds full of murky water, with an oily film, stuck bubbles and a floating
    scrap of leaf.
  - The dial is torn out of its face, leaving a cracked black socket with a pinprick of light
    deep inside.
- **Body:** the cords are laid like muscle. They hoop round a barrel chest as ribs, twist into
  a tiny bound waist and swell into heavy forearms and calves. Cords are bound round every
  joint, ending in torn copper wire.
- **Pose:** hunched, with his head hanging forward over a hump in his back, long arms reaching
  forward and his knees bent and bowed.
- **Dial heart:** the torn-out dial is set into his chest. It has a chrome ring, a smoked glass
  finger wheel and digits out of order. It sits on its own bone, so it can spin.
- **Hands:**
  - The fingers are ribbed cords with chrome claw tips.
  - His left hand grips his handset, which is joined to the phone by a real coiled cord.

![The Receiver's dial heart](receiver/renders/studio_dial.png)

![The Receiver in the floor-4 alarm](receiver/renders/closet_alarm_three.png)

**His tricks:**
- **Fake calls:** he lifts the handset to his head and listens while the dial in his chest
  turns like a rotary phone's.
- **The floor-4 alarm:** his shell glows red, and his finger holes and the pinprick in his
  socket burn red (above).
- **Wet trail:** he leaves a trail of water behind him.

**Animations:** Idle, Walk, Run, CallStart, CallLoop, Kill.

**Kill, a neck grab and stab:** he lifts the player by the neck, raises his claw over his
head and drives it down through their chest. Then he rips it out and flings them aside.

---

## The Attendant

**Floor 3, the eco hotel. Replaces Nightbloom.** Folder: [`attendant/`](attendant/README.md)

![The Attendant, concept vs model](attendant/renders/concept_vs_model.png)

A very tall, thin hotel attendant for the green and white eco hotel, with very long arms and long slim legs.

- **Uniform:** a glossy porcelain-white double-breasted uniform:
  - lime piping and gold buttons;
  - broad square shoulders with epaulettes;
  - a corset waist with lime glass side windows;
  - coat tails that flare from the waist and end in pointed front panels and back tails.
- **Head:** a lime glass bulb on a slanting chrome-and-glass neck. In front of it is a white pod mask split by a
  deep black slit, with a beak-like point under the bulb. Four glass leaves with lime rims cup the bulb, and he
  wears a white pillbox cap.
- **Hands:** huge porcelain claws with long hooked fingers that hang to the knee.
- **Shoes:** chunky white loafers with lime bands and a dark heel.

![The Attendant's head](attendant/renders/detail_head.png)

**Status:** modelled, rigged and skinned (`Attendant.blend`, 52 bones), with three animations:
- **Idle** (6 s): a predator keeping up a professional front, leaning in with his head locked on, breathing slowly,
  his claws flexing.
- **Walk** (3.33 studs/s): long, measured strides with a restrained arm swing.
- **Run** (11.6 studs/s): the chase. He pitches forward into long, low strides with his head still locked on,
  his long arms swinging loose and the claws dragging behind.

No kill yet. See [ANIMATIONS.md](ANIMATIONS.md#the-attendant).

---

## Nightbloom

**Floor 3 rework, replaced by the Attendant.** Folder: [`nightbloom/`](nightbloom/README.md)

![Nightbloom turnaround](nightbloom/renders/nightbloom_turnaround.png)

A rework of the floor-3 monster, made for the reworked floor 3 (a green and white eco hotel).
It's a tall shadow figure that a houseplant has grown through, going for a dreamcore
look mixed with Frutiger eco plants. The Attendant has replaced it on floor 3.

- **Body:** one smooth, simplified, matte black silhouette, with sloped shoulders, a slight
  hunch, a narrow waist and long tapering limbs.
- **Head:** a white moonflower with five rounded petals that curl back. A single large eye
  bulges from its throat, and its stem rises out of the neck.
- **Plants:** a ruff of glossy leaves bursts out of the collar. Five vines wind down the body
  and limbs, with leaves that get smaller and lime-green toward the tips, and a few small
  white flowers.

![Nightbloom's head](nightbloom/renders/nightbloom_head.png)

![Nightbloom in the dark](nightbloom/renders/nightbloom_dark.png)

**Status:** modelled, rigged and skinned (`export/Nightbloom.fbx`), with no animations or
kill yet.
