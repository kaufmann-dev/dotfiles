# Move Jaws, Design Fitting Parts

Contents: [Principle](#principle) · [Head directions](#head-directions) · [Cut and move](#cut-and-move) ·
[Upper jaw](#upper-jaw-le-fort-i) · [Lower jaw](#lower-jaw-sagittal-split) · [Implants](#implants) · [Plates](#plates-and-simple-parts)

For models and science projects only. This is not surgical planning, and nothing made here goes into a body.

## Principle

Bone is never resampled. The labelmap stays where it is, a cut only changes labels, and a **pose** saves the
movement as a few numbers. `render`, `scan contacts`, and `mesh` apply it when they run. A change from 4 to 5
mm starts from the original position, so errors do not add up. Work on a branch of its own. The finished skull
stays whole.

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

## Upper Jaw (Le Fort I)

Tried on a real skull. The cut runs level above the root tips, about 5 mm or more above those of the canines,
from the edge of the nose opening back to the gap between the upper jaw and the pterygoid plates. The plates
stay with the skull. Two planes are enough: one level, one upright in front of the plates. Check in slices
that no root is cut and that the piece holds the whole palate.

Moving only the upper jaw makes the teeth overlap. The lower jaw has to follow. When the back of the jaw moves
down (front up), a wedge opens at the back of the cut. The other way it pushes bone into bone.

## Lower Jaw (Sagittal Split)

Not tried yet. Plan: three labels, the part with the teeth and two rear parts with the joints. The rear parts
stay in place, so that the joints stay in their sockets. Give the part with the teeth **exactly the same pose
numbers and pivot** as the upper jaw, and the bite stays as it was. A separate chin piece moves relative to
the scan, not to the jaw, so its numbers have to include the movement of the jaw.

The real cut splits the ramus lengthwise: level above the mandibular foramen inside, down along the front
edge, upright on the outside near the second molar. For a model, the simplest cut that shows the movement is
enough. Ask how true it should be.

## Implants

Tried for the jaw angles and for the lower orbital rim with the cheekbone. Design against the **STL of the bone that
is printed**, not against the labelmap: smoothing the mesh moves the surface by more than the gap. A script with the
design numbers in tables at the top works better than sculpting, because every wish ("2 mm less at the angle") is one
number.

**Measure first:** widths at the jaw angles and the cheek arches, height of the lower border on both sides, jaw angle,
chin width, positions of the nerve openings. Ask which areas the owner wants to change, and leave the others alone.

**Shape:** an implant is the smoothed bone, pushed outwards, minus the bone and the gap.

```python
# bone: signed distance to the mesh on a 0.3 mm grid, negative inside. move: mm per voxel (x, y, z).
base = gaussian_filter(bone, 2.4 / H)                      # hides muscle marks; 1.0 for a thin rim
swept = minimum.reduce([sample(base, position - t * move) for t in linspace(0, 1, 7)])
f = minimum(swept, bone - (GAP + EDGE))                    # at least EDGE thick, so that the outline is clean
f = maximum(f, -distance_inside_outline)                   # smooth maximum, about 1 mm
f = maximum(f, GAP - bone)                                 # f < 0 is the implant
```

- Unroll the bone: way along the jaw border (or angle around a vertical axis behind the cheek) against height. Draw the
  outline there, and give the push as a smooth curve along the way, rising from the outline inwards.
- Smoothing costs 1 to 2 mm of the push. Measure the result on the mesh and raise the numbers until it fits the plan.
- Let the thickness of a jaw angle grow down to the corner. Full thickness high on the ramus looks boxy from the front.
- Plan the new lower border as one height for both sides. Mirroring one implant copies the unevenness of the bone.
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

**Check** with the finished meshes: one closed shell, smallest gap at least 0.2 mm, at least 5 mm to the mental and
infraorbital foramen, and a straight way off the bone on which nothing touches. Hard pieces that wrap around the jaw
have to be split. A stand that holds the jaw at the angles is in the way: rest the jaw on the chin and on its inner
sides, and check that its centre of gravity lies between the rests.

## Plates and Simple Parts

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

- **Which surface?** Fit the part to the version that is printed. The print branch and the finished skull
  differ, and `mesh` smooths both sides a little: a gap of 0.14 mm between the labels became 0.03 mm between
  the surfaces. Plan 0.3 to 0.5 mm for a normal printer.
- **Other side:** `scan symmetry` gives the mirror plane. Build the part again with mirrored coordinates,
  because the bone differs.
- **A plate across a cut** needs the moved position of both pieces. Build it on a temporary `export --pose`
  copy and write it without a transform.
- Show it on the skull from the front, the side, and obliquely, and give the smallest gap and the thinnest
  place in the report.
