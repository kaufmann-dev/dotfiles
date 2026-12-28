# Move Jaws, Design Fitting Parts

Contents: [Principle](#principle) · [Head directions](#head-directions) · [Cut and move](#cut-and-move) ·
[Upper jaw](#upper-jaw-le-fort-i) · [Lower jaw](#lower-jaw-sagittal-split) · [Implants](#implants-and-plates)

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

## Implants and Plates

Build the part on the bone at its original position. The underside then follows the bone by itself, and the
part moves with the piece it sits on.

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
- **Shape:** edges taper onto the bone, no undercuts that stop it from sliding on, holes for screws only as
  decoration. Keep nerve openings (mental, infraorbital) free with a margin.
- **Other side:** `scan symmetry` gives the mirror plane. Build the part again with mirrored coordinates,
  because the bone differs.
- **A plate across a cut** needs the moved position of both pieces. Build it on a temporary `export --pose`
  copy and write it without a transform.
- Show it on the skull from the front, the side, and obliquely, and give the smallest gap and the thinnest
  place in the report.
