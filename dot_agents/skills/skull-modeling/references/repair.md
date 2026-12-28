# Repair Bone from the CT

For holes, missing walls, false bone, and closed canals. Read [anatomy.md](anatomy.md) before you decide that
an opening is a defect.

## Find Defects

No single scan finds them all. Combine:

- **Your eyes.** `slice --image ct` every 2 to 3 slices through the region, and renders from outside and
  inside: `render --camera X Y Z --yaw D --pitch D` looks around in a cavity from any empty voxel. Yaw 0 looks
  to the front, 90 to the patient's right, pitch 90 up. `pick` turns pixels into voxels.
- **Small openings:** `scan openings --labels skull --max-radius-mm 1.6 --image ct --box ...`. An opening
  whose `inside` values look like its `wall` is probably false. Go through them one by one.
- **Missing partitions:** `scan unwalled --image ct --range-a -1100 -600 --range-b -100 300 --box ...` finds
  air that touches soft tissue with no bone between them. In the nose this is normal, in a sinus it is not.
- **Left against right:** look at the mirrored place. `scan asymmetry` helps a little.

A plain comparison "bright in the CT, not labelled" gives hundreds of hits and misses the real defects.

## Decide

| The CT shows                                       | Do                                                  |
| -------------------------------------------------- | --------------------------------------------------- |
| A clear bony wall, the labels have a hole          | Close it along the wall in the CT                   |
| A clear passage, the labels are closed             | Open it as wide as in the CT, then save a check     |
| A faint wall, bone on both ends, other side closed | Rebuild it 2 voxels thick, and report it as rebuilt |
| Nothing clear, or only one noisy slice             | Leave it and report it                              |
| No data (purple)                                   | Do not judge it from this scan                      |

- Walls thinner than about 1 mm look soft and grey in the CT. Orbit roof, orbit floor, sella floor, ethmoid
  walls, and the walls around the carotid canal are real even where they look open.
- One dark value proves nothing, because noise reaches the value of air. Use the coordinates to tell whether a
  place is inside the scan.
- Take the outline from the CT at half height between bone and its surroundings, not from a fixed threshold.

## Edit

- **A few voxels:** `sculpt -l skull --paint-voxels P.npy --erase-voxels E.npy`. It refuses the whole edit if
  a voxel is not what you expect.
- **A wall:** draw it slice by slice where the CT shows it, one to two voxels thick, following its curve. A
  flat slab, a straight tube, or a stretched sheet is always visible later.
- **A hole in a thin plate:** `clean --heal-holes --hole-axis x --max-hole-mm 2` in a box that contains only
  this plate. A wide box also closes real fissures.
- **A canal:** carve along its centre line in the CT with the measured radius, and keep its walls. Often the
  wall between the canal and a sinus was lost, so that the canal looks like a window into the sinus. Then
  rebuild the wall, and do not close the canal.
- **False bone in air:** erase it, but protect thin walls next to it. Repeat the checks for every sinus wall
  nearby.
- **Fused parts** (jaw joint, turbinate and septum): separate them along the gap in the CT. `labels separate`
  helps when both parts are thick.
- Leave out nasal lining. It covers every wall and once added thousands of false voxels.

Things that failed: repeated automatic plugging in the nose, which joined septum and turbinates; copying from
the first segmentation; mirroring one side onto the other; straightening a crooked septum.

## Prove It

`path` tells whether two places are connected and how wide the way is. Checks save that for later:

```bash
# Is the canal open in the labels, and how wide is it in the CT?
maskctl path --from X Y Z --to X Y Z --via X Y Z --box X0 Y0 Z0 X1 Y1 Z1 --image ct --open-range -350 300 --json
# Is the wall closed, also at voxel corners?
maskctl path --from X Y Z --to X Y Z --box X0 Y0 Z0 X1 Y1 Z1 --connectivity 26 --json

maskctl check add ovale_left connected --from X Y Z --to X Y Z --via X Y Z --min-radius-mm 0.8 --box X0 Y0 Z0 X1 Y1 Z1
maskctl check add sella_floor separated --from X Y Z --to X Y Z --connectivity 26 --box X0 Y0 Z0 X1 Y1 Z1
maskctl check add one_skull max-components --labels skull --max 1
```

- Canals with nerves and vessels are soft tissue in the CT (`--open-range -350 300`). Air passages are about
  -1100 to -600.
- **`path` takes the widest way.** Without `--via` inside the canal it takes a detour: checks of the optic
  canal went through the fissure below it and would have passed with the canal closed. `only_way: false` warns
  of this.
- **`leaves_box: true`** means sealed only inside the box.
- Add a check only after it failed on the version with the defect.
- Pass `--through 0,5,6` if the way crosses a labelled sinus.

After every repair, look at the outer surface and at the faces of the work box too. One repair at the edge of
the scan left a wedge of false bone that only the owner noticed.
