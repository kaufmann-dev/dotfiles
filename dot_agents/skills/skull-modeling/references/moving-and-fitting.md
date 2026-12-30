# Move Jaws, Design Fitting Parts

Contents: [Principle](#principle) · [Head directions](#head-directions) · [Cut and move](#cut-and-move) ·
[Movement](#choose-the-movement) · [Asymmetry](#straighten-an-uneven-jaw) · [Upper jaw](#upper-jaw-le-fort-i) ·
[Lower jaw](#lower-jaw-sagittal-split) · [Hold the pieces](#hold-the-pieces) · [Screws](#screws) · [Nerves](#nerves) ·
[Implants](#implants) · [Labelmap parts](#parts-designed-in-the-labelmap) · [Report](#report)

For models and science projects only. This is not surgical planning, and nothing made here goes into a body.

## Principle

Bone is never resampled. The labelmap stays where it is, a cut only changes labels, and a **pose** saves the
movement as a few numbers. `render`, `scan contacts`, and `mesh` apply it when they run. A change from 4 to 5
mm starts from the original position, so errors do not add up. The finished skull stays whole.

**Two ways.** For a quick look at a movement, use the labelmap and poses as below. For the final pieces, cut the
finished STL files with a script that holds the movement and the cuts as numbers at the top, in a folder of its own.
`scripts/skull_mesh.py` of this skill makes these files, see [printing.md](printing.md#stl-files), and has functions to
import for saving and checking the pieces: `to_mesh`, `write`, `crossing`, `shells`.
The surface stays as it was, and another variant is a copy of the folder. Ask which STL is the base: the full-detail
one is accurate but delicate to print, the printing one is solid.

`export --pose` does resample. Use it only for temporary copies.

## Head Directions

A head never lies straight in the scanner, and a few degrees turn "forward" into "forward and up". Set the
frame once:

```bash
maskctl landmark set porion_l --at X Y Z --json      # top edge of the bony ear canal, left
maskctl landmark set porion_r --at X Y Z --json      # same, right
maskctl landmark set orbitale_l --at X Y Z --json    # lowest point of the left orbit rim
maskctl frame set --level porion_l porion_r orbitale_l --mirror skull,teeth_upper --json
maskctl frame show --json                            # tilt, turn, and lean of the head in the scan
```

This levels the Frankfort plane, the common standard. The middle comes from the mirror plane and is good to
about half a degree, because no face is symmetric. Set the frame before the poses.

## Cut and Move

```bash
maskctl branch create surgery --from FINISHED --json                                           # without -b
maskctl -b surgery select cut --label skull --halfspace X Y Z 0 0 -1 --json                    # below a level
maskctl -b surgery select cut --mode intersect --halfspace X Y Z 0 -1 0 --json                 # and in front of a plane
maskctl -b surgery labels create upper_jaw --id 8 --json
maskctl -b surgery labels relabel -s cut --from skull --to upper_jaw -m "cut the upper jaw" --json
maskctl -b surgery scan islands --labels upper_jaw,skull --json                                # one piece each?

maskctl -b surgery pose set plan_a upper --labels upper_jaw,teeth_upper --move 0 4 0 --rotate 3 0 0 --pivot incisor_edge --json
maskctl -b surgery pose show plan_a --json                                                     # how far each landmark travels
maskctl -b surgery scan contacts --pose plan_a --labels skull,upper_jaw,teeth_upper,teeth_lower,mandible --json
maskctl -b surgery render --pose plan_a --compare REV --json                                   # left before, right after
maskctl -b surgery mesh upper.stl --labels upper_jaw,teeth_upper --pose plan_a --json
```

- `--halfspace` takes a point and a direction, and keeps the side the direction points to.
- `--move` is right, forward, up in mm. `--rotate` is pitch (front up), roll (top to the right), yaw (front to
  the left) in degrees.
- Teeth keep their labels and move with their piece. Leave labels 5 and 6 out, because they are air.
- `overlap_mm3` between bone pieces means that bone would have to be removed there. A gap needs a plate or a
  graft.
- Another variant is `pose copy plan_a plan_b`, not another labelmap. Write one STL per piece.

## Choose the Movement

Ask for the goal first: which profile the owner wants, whether a forward chin is welcome, and whether there is a plan
picture. Averages only describe what is common. They are not a reason to talk the owner out of a goal.

Then measure, in the head frame, on slices and tooth heights: how far the upper jaw (point A), the lower jaw (B), and
the chin lie in front of or behind an upright line through the nasion, the slope of the tooth plane from the incisors
to the first molars, the midlines, and height differences between left and right. Without a clear goal, show two or
three variants next to the current state, from the side with the upright line and from the front, and let the owner
choose.

**From a plan picture:** fit the skin outline of the CT to the photo of the current state (scale, turn, shift), which
gives mm per pixel. Then read how far the outline moves at the base of the nose, the lips, and the chin. Equal shifts
mean a straight movement, different ones a tilt. A lower edge that stays level means nothing moves down. Skin follows
the bone only partly, so the bone has to move at least as far. Say so when a plan needs more than the table below.
Photos with a different head position make the chin value unreliable by several millimetres.

**Moving the upper jaw down (downgrafting)** makes the face longer and shows more teeth. Check the height of the lower
face and how far the upper front teeth reach below the lip line before you suggest it.

| Planned movement                 | Usual in mm     | Extreme |
| -------------------------------- | --------------- | ------- |
| Upper incisor edge forwards      | 4-8             | 9       |
| Upper incisor edge up or down    | 0-3             | 3.6     |
| Back of the palate down          | 4-7 with a tilt | 7.3     |
| Lower incisor edge forwards      | 3-10            | 12.6    |
| Separate chin cut forwards       | 4-6.5           | 10      |
| Tilt with the front up (flatter) | 1-10 degrees    | 10      |

From eleven planning tables and papers. They are plans, and real results fall short of them. What to watch for:

- The extremes are not hard limits. About 10 mm for both jaws is common against sleep apnea. Beyond that, bone grafts
  and stronger plates are usual, and the bone slips back more easily.
- One jaw has no single number. With a tilt, every point moves differently, so name the point with each value.
- "Clockwise" and "counterclockwise" are often mixed up. Say which end goes up or down.
- **Front up, back down** pushes the chin forwards by about 0.6 mm per degree and flattens the lower border. It suits
  a weak chin and a steep tooth plane. **Front down** does the opposite: less chin, steeper border.
- A chin value in a plan contains the jaw movement, the tilt, and the chin cut. Do not add the cut again.

## Straighten an Uneven Jaw

Ask whether the surgery should also correct asymmetry. Then measure against the **upper face** (mirror plane of the
orbits and cheekbones), because a plane through the whole skull already contains the uneven jaw.

- **Measure three things:** middle of the front teeth and of the chin, direction of the tooth row, and height left
  against right.
- **Compare heights place by place:** each pair of teeth, and the lower border every few millimetres. One slope fitted
  over the whole tooth row hides a slant that exists only in front.
- **Bone or teeth?** Compare crown tips, root tips, nose floor, and palate. If the roots and the bone slant too, it is
  the jaw. If only the crowns do, it is the teeth, and moving the jaw is the wrong answer.
- **One correction for both jaws** (turn, level, shift) keeps the bite. Levelling presses the raised side into the
  skull, so lower both jaws by a few tenths and check the distance.
- **What it cannot fix:** a lower border that is uneven while the teeth are level, and the jaw angles, which stay with
  the ramus. Let the jaw implants even them out. A separate small piece for the chin edge is hard to align.
- Report what remains at each place, also where levelling the front made the back slightly worse.

## Upper Jaw (Le Fort I)

Tried on a real skull. A script that computes the cut as a height per position, followed by `import`, gives a better
line than planes in `select`:

- **Height:** from the edge of the nose opening, about 20 mm above the bone edge at the canine, falling slightly to the
  back. Stay above the nose floor, at least 5 mm above the canine root and 2 mm above every other root. Upper wisdom
  teeth reach highest.
- **Sides:** let the line fall by about 0.65 mm per mm from 25 mm beside the middle. A level cut slices off the lower
  edge of the cheekbones.
- **Back:** between the upper jaw and the pterygoid plates, which stay with the skull. The gap runs obliquely: further
  back at the height of the wisdom tooth than at the palate.
- Check that every piece is one piece, and that it holds the whole palate.

Moving only the upper jaw makes the teeth overlap. The lower jaw has to follow. When the back of the jaw moves
down, a wedge opens at the back of the cut. The other way it pushes bone into bone, which has to be trimmed. A
movement straight forward leaves a step in front, and a wedge at the side where the cut slopes, which opens the sinus.

## Lower Jaw (Sagittal Split)

Cut and moved on a real skull; not yet printed. Three pieces: the front part with the teeth and the nerve canal, and
two ramus pieces with the joint and the jaw angle. The ramus pieces stay in place. Give the front part **the same
pose** as the upper jaw, best as one piece of the pose, and the bite stays as it was. A separate chin piece moves
relative to the scan, not to the jaw, so its numbers have to include the movement of the jaw.

- **Inner cut:** level, just above the lingula, at most 7 mm above the opening of the nerve canal. It ends 5 to 6 mm
  behind the lingula. From there the edge runs down and forwards, so that the jaw angle stays with the ramus.
- **Outer cut:** upright at the second molar, right through the lower border. The border behind it stays with the
  ramus.
- **Between them:** a smooth surface about 3.5 mm inside the outer face, at most half the thickness. Fit a low-order
  surface to the outer face, and bend it inwards over the last 3 to 9 mm above the lower edge. Without the bend, the
  split comes out on the outer side above the border. Check with rays from outside where it comes out.
- **Wisdom teeth** keep moving after the scan. Ask whether they still lie there before a cut goes around them.
- **Overlap:** the ramus gets wider to the back, so the front part pushes into the outer plates when it moves
  forwards. Turn the ramus pieces outwards around the joint by 2 to 3 degrees, until nothing comes through the outer
  wall. Surgeons grind down the spots that still press. In a model, ask first: whole pieces that lie inside each other
  show the conflict better, but have to be printed as one part. Never remove bone without showing it.
- **Gap:** the outer gap that the movement leaves stays empty, so that bone could grow in.
- In the STL files, intersect the mesh with a closed cutting body and take the difference for the other side. Cut root
  tips flush with the split, or they stick out of it.

## Hold the Pieces

Built and checked on a real skull; not yet printed. Ask which look the owner wants, best with pictures. Modern plates are
made to measure:

- **Upper jaw:** one frame. A bar runs below the cut from cheekbone to cheekbone, and four arms go up from it, two beside
  the nose opening and two to the buttress below the cheekbones. In a computer model with 9 mm forward, such a part gave
  way much less than small standard plates.
- **Lower jaw:** a double bar per side across the outer cut, with four screws in each piece, high enough to stay clear of
  a jaw implant. From 10 mm on, two plates or a grid held better than one plate.
- **Size:** 0.6 to 1 mm thick, bars about 3 mm wide, rings of 5 to 6 mm around the screws. Printed ones need about 1.5 mm.
  Nobody has tested how much printed ones hold.

Build them in this order:

1. **Trace the nerves,** see [Nerves](#nerves), and build the implants. The plates have to avoid both.
2. **Draw a map of the bone** square to the plate: thickness of the first wall, the cut, the implants, the nerve openings.
   Good bone lies in a narrow strip beside the nose opening and in the buttress; the wall between them is thin.
3. **Shape:** turn the moved bone so that the view runs along one grid axis. Count everything behind the first bone as
   bone, or the plate grows into the sinus. Close the steps with a 4 mm ball, take a layer of even thickness on top, and
   trim it to bars with rings. The plate then bends softly over a step and leaves the gap behind it empty.
4. Design one side, mirror the numbers, and build the other side on its own bone. Stay 0.6 mm away from the implants.

## Screws

For plates and implants alike. Use the same functions for both, and write the screws as parts of their own.

- **The whole ring lies on bone,** not only the hole. Check a disc as wide as the ring. Beside the nose opening, rings
  stuck out over the edge although every screw had enough bone.
- **Direction:** square to the smoothed outside. Taken from the raw surface, a thin sinus wall tilts the screw.
- **Bone:** at least 1.5 mm thick, and at least 1.5 mm from the screw to every root and nerve. Beside a long root, moving
  the screw down does not help; map the distance around it.
- **Length:** measure the bone along the axis of each screw and around its shaft, because beside a step only one side of
  the tip comes out. Go in 5 mm at most, and end at the far side where the bone is thinner. In the thin wall of the
  sinus, let the tip come out by up to 1 mm, or the thread does not grip. One length for all lets tips stick out on the
  inside, and too long screws in the upper jaw went along with a swollen sinus lining.
- **Implants:** put a screw where at least 1 mm of the implant lies under its head, better 1.5 to 3 mm. Thin edges cannot
  hold a head. Sink the head into thick places, and make the screw longer by the same amount.
- **Two pieces of bone:** an implant that crosses a cut needs screws on both sides of it.
- **Look at them** from the inside of the jaw as well, and in a cross-section along the axis of each screw. From outside,
  neither a tip that sticks out nor an empty place under a head shows. Check that no two screws touch.

## Nerves

A CT shows only the canal, never the nerve, and lines through its middle are good to about 1 mm.

- **Lower jaw:** the `teeth` model of TotalSegmentator finds the canals. Its command can crash without a graphics card.
  Then cut the CT to the jaw and call `nnUNet_predict_image` directly. Check the line on slices, because the canal is
  often faint below the molars.
- **Below the eyes:** read the canal off slices, from the floor of the orbit to its opening below the rim.
- Save the points before the surgery, and move those of the lower jaw with the front part.
- The split runs right along the nerve. After a large movement, the rear pieces reach into its way. Say so in the report.
- Draw the nerves as tubes that shine through the bone. Before and after side by side explains them best.

## Implants

Tried for the jaw angles, the lower orbital rim with the cheekbone, and one side of the chin edge. Design against the
**STL of the bone that is printed**, not against the labelmap: smoothing the mesh moves the surface by more than the
gap. A script with the design numbers in tables at the top works better than sculpting, because every wish ("2 mm less
at the angle") is one number.

**Across a jaw cut:** jaw angle implants and the split share the same bone. Move the jaw first, then fit the implants to
the result. The bone has a gap and a step at the outer cut, and a piece shaped on it copies the step and locks. Shape it
on the two real pieces together with a stretched copy of the uncut jaw, whose movement fades from one side of the cut to
the other over 10 mm. With screws on both sides of the cut, such an implant also works as a plate. It bridges the gap
only low down, with a dip in its upper edge, and must not reach into it. In real surgery, jaw angle implants usually
follow 6 to 12 months later, on the healed bone. After every change to the cuts or the movement, build the implants
again.

**Measure first:** widths at the jaw angles and the cheek arches, height of the lower border on both sides,
jaw angle, chin width, slope of the lower border against the Frankfort plane, positions of the nerve openings.
Ask which areas the owner wants to change, and leave the others alone.

**Shape:** an implant is the smoothed bone, pushed outwards, minus the bone and the gap.

```python
# bone: signed distance to the mesh on a 0.3 mm grid, negative inside. move: mm per voxel (x, y, z).
base = gaussian_filter(bone, 2.4 / H)                      # hides muscle marks; 1.0 for a thin rim
swept = minimum.reduce([sample(base, position - t * move) for t in linspace(0, 1, 7)])
f = minimum(swept, bone - (GAP + EDGE))                    # at least EDGE thick, so that the outline is clean
f = minimum(f, closing(f, ball))                           # fills creases; ball 15 to 30 mm
f = maximum(f, -distance_inside_outline)                   # smooth maximum, 0.7 mm; softer frays the edge
f = maximum(f, GAP - bone)                                 # f < 0 is the implant
```

- Unroll the bone: way along the jaw border (or angle around a vertical axis behind the cheek) against height. Draw
  the outline there, and give the push as a smooth curve along the way, rising from the outline inwards.
- Smoothing costs 1 to 2 mm of the push. Measure the result on the mesh and raise the numbers until it fits the plan.
- Start narrow at the jaw angle, with 3 to 4 mm per side, and widen on request. 6 mm is usual and still looked like a
  bulge.
- Let the thickness of a jaw angle grow down to the corner. Full thickness high on the ramus looks boxy from the
  front.
- **Symmetry:** join the bone with its own mirror image, add the wanted corner, and use this one target shape for both
  sides. Each implant fills up to it, so the two differ in thickness and the jaw becomes even. Mirroring one implant
  copies the unevenness of the bone. Print left minus right along the lower border, the back edge, and the outer face.
- Continue the curve that the bone already has. If the ramus flares outwards above the corner, let the implant flare on.
- Draw the lower edge as one even line from the corner to the front end, also across a cut or a dip in the bone. Use one
  long piece per side instead of two short ones.
- A lower corner also flattens the slope of the lower border. Report the new slope.
- After a large jaw advancement, the orbital rim and the cheekbone fall behind, and the area below the eyes looks flat.
  Do not answer that with thickness alone: 8 to 9 mm with most volume at the rim looked fine on the bone and made a ridge
  below the eye on the face. 5 to 6 mm with the volume on the cheekbone looked strong and natural.
- **The ridge of the cheekbone runs high and almost level** towards the ear. Measure its height on the bare bone, angle by
  angle, and keep the ridge of the implant within 2 to 3 mm of it. Shaped from the middle between an upper and a lower
  outline, it sinks at the side, and the cheek looks heavy. Let the thickness rise quickly from the upper edge and fall
  slowly over 15 to 25 mm downwards.
- Next to the outer rim of the orbit, run the upper edge some millimetres up that rim and let it fade out. If it stops
  below, it ends in a ledge.
- **Draw the implant in the color of the bone,** next to the bare bone. Where you still see it, it is not natural yet.
- **Judge it on the face too,** see [face.md](face.md#judge-implants-on-the-face).
- Large is fine, sharp is not. Large pieces look natural when the edges run out into the bone over 10 mm or more.
  Remove ridges as well as creases: close the shape with a ball, then open it with a smaller one.
- **No walls:** an edge can look thin from the front and still end in a step of several millimetres inside the orbit.
  Limit the thickness by the distance to the bare bone, about 0.6 mm per mm, and check it in cross-sections.
- Long thin ends beside the nose and on the cheek arch make a piece hard to fit. End it earlier.
- Do not smooth thin bone, such as the rim beside the nose, by more than 1 mm before pushing. It vanishes, and the
  piece ends abruptly there. Smooth the finished surface instead.
- A jaw angle looks natural with a slim tip up the back edge, full thickness only along the lower edge and the corner,
  and a lower edge that runs evenly into the chin.
- Keep only the outer side of the cheekbone. The sweep also fills its inside, and then the piece cannot be put on.
- Smooth the finished mesh a little (Taubin). It removes grid marks and needle-thin triangles that later cross.

| Place                | Usual in mm                         | Extreme |
| -------------------- | ----------------------------------- | ------- |
| Jaw angle, sideways  | 4-8 per side                        | 3-25    |
| Jaw angle, downwards | 2-6                                 | 12-15   |
| Jaw body             | 2-5                                 | 7       |
| Chin                 | 4-10 forwards, 3-6 down, 33-37 wide | 12      |
| Orbital rim          | 2-5 up, 2-4 forwards                | 5       |
| Cheekbone            | 3-6.5                               | 6.5     |
| Cheek arch           | 1-5, thinning out backwards         | 8       |
| Outline              | 0.5-1, for a printer 0.8-1          | -       |
| Gap to the bone      | 0.3 for a printed model             | 0.2     |

The numbers come from surgeons' pages, papers, and patients' plans. They show what is common, not what is good.
Typical faults there: jaw as wide as the cheek arches (stay at least 5 mm narrower), chin wider than 40, sharp corners,
sudden edges, volume in the hollow below the cheekbone, no lip over the orbital rim.

**Show** the bone alone, the old version, and the new one next to each other from the front. The side view hides too
much width. Look from behind and below yourself: a crease on the inner back edge shows in no other view.

**Check** with the finished meshes: one closed shell, smallest gap at least 0.2 mm, at least 5 mm to the mental and
infraorbital foramen, and a straight way off the bone on which nothing touches. Hard pieces that wrap around the jaw
have to be split. A stand that holds the jaw at the angles is in the way: rest the jaw on the chin and on its inner
sides, and check that its centre of gravity lies between the rests.

## Parts Designed in the Labelmap

For a part that is designed in the labelmap. Tested with a simple shape only. Build the part on the bone at its
original position. The underside then follows the bone by itself, and the part moves with the piece it sits on.

```bash
# A finer copy of the region. World positions stay the same.
maskctl -b BRANCH export part.nii.gz --box X0 Y0 Z0 X1 Y1 Z1 --json
maskctl -w part.work init part.nii.gz --json
maskctl -w part.work resample --spacing-mm 0.2 --json

# Shape it into the bone. Sculpting only fills background, so it follows the surface.
maskctl -w part.work labels create implant --id 9 --json
echo '[{"op":"ellipsoid","action":"paint","center":[60,20,40],"radii":[25,10,15]}]' |
  maskctl -w part.work sculpt -l implant --stdin --json

# Open a gap, then measure it with a pose that moves nothing.
maskctl -w part.work select near --label mandible --dilate 2 --json
maskctl -w part.work labels relabel -s near --from implant --to 0 --json
maskctl -w part.work pose set fit implant --labels implant --json
maskctl -w part.work scan contacts --pose fit --labels mandible,implant --json
maskctl -w part.work scan islands --labels implant --json
maskctl -w part.work scan thin --labels implant --min-mm 1.5 --json

# Write it. The transform is only for a part on a piece that moves.
maskctl -b surgery pose show plan_a --piece upper -o move.json --json
maskctl -w part.work mesh implant.stl --labels implant --transform move.json --json
```

- **Which surface?** Fit the part to the version that is printed. The printing version and the finished skull
  differ, and `mesh` smooths both sides a little: a gap of 0.14 mm between the labels became 0.03 mm between
  the surfaces. Plan 0.3 to 0.5 mm for a normal printer.
- **Other side:** `scan symmetry` gives the mirror plane. Build the part again with mirrored coordinates,
  because the bone differs.
- **A plate across a cut** is better built on the finished STL files, see [Hold the Pieces](#hold-the-pieces).
- Show it on the skull from the front, the side, and obliquely, and give the smallest gap and the thinnest
  place in the report.

## Report

Moving the jaws also changes the face and the airway. To show them before and after, see [face.md](face.md) and
[airway.md](airway.md).

A PDF of the plan has to make sense to someone who was not there. Describe the plan only. Leave out names of
versions, the owner's pictures, earlier attempts, open tasks, and anything about printing, unless the owner
asks for it. Do not add a line about what it is for; ask. Explain special terms and points, name the source of
numbers from papers, and keep the limits of the plan. Take measurements from the finished meshes, and check
that no picture cuts off the skull by accident.

Give each kind of part one color in all pictures. Small parts need a strong contrast to what they sit on: orange screws
show on dark green implants and on grey plates, blue ones nearly vanish.
