---
name: skull-modeling
description: Turns CT scans of a head into an accurate 3D skull labelmap and models made from it, using the segctl and maskctl command-line tools. Covers segmenting and merging scans, repairing bone from the CT, replacing teeth with an intraoral scan, smoothing, printable versions and STL files, moving jaw parts, plates, screws, nerves, implants that fit, and the face and the airway before and after a jaw surgery. Use for any task that involves segctl, maskctl, a .segwork or .maskwork folder, a labelmap of a skull, jaw, or teeth, or the face or airway in a head CT.
---

# Skull Modeling

`segctl` turns scans into a first labelmap. `maskctl` looks at the labelmap, edits it, checks it, and exports
it. This page is the overview. Read it, then only the chapter for your task.

| Task                                                                     | Read                                                      |
| ------------------------------------------------------------------------ | --------------------------------------------------------- |
| Make a labelmap from CT scans, or merge two scans                        | [scan-to-labelmap.md](references/scan-to-labelmap.md)     |
| Fix holes, missing walls, false bone, or closed canals                   | [repair.md](references/repair.md)                         |
| Decide whether an opening, gap, or plate is real                         | [anatomy.md](references/anatomy.md)                       |
| Replace blurry CT teeth with a 3D tooth scan, or touch teeth             | [teeth.md](references/teeth.md)                           |
| Remove steps and seams, smooth, give it the final look                   | [finishing.md](references/finishing.md)                   |
| Make a version to print, STL files, or a stand                           | [printing.md](references/printing.md)                     |
| Cut and move the jaws, design implants, plates, and screws, trace nerves | [moving-and-fitting.md](references/moving-and-fitting.md) |
| Measure or show the airway, also after a jaw surgery                     | [airway.md](references/airway.md)                         |
| Show the face before and after a jaw surgery or implants                 | [face.md](references/face.md)                             |
| Look up JSON formats, sweep names, scan kinds, or error codes            | [maskctl-reference.md](references/maskctl-reference.md)   |

A new skull goes through them in this order: labelmap, repair, teeth, finishing. Printing starts
from the finished labelmap. Jaw surgery and implants start from the finished STL files, in a folder of their own that
only reads the base. Face and airway start from the CT, because the labelmap has no soft tissue.

## Start Here

`segctl`, `maskctl`, and `TotalSegmentator` have to be on the `PATH`, and `uv` for the scripts. If one is missing, tell
the owner what to install, and do not work around it:

```bash
cargo install --git https://github.com/kaufmann-dev/maskctl     # needs Rust
cargo install --git https://github.com/kaufmann-dev/segctl
```

TotalSegmentator: <https://github.com/wasserth/TotalSegmentator#installation>. It is only needed for a new labelmap.

1. Read `AGENTS.md` next to the labelmap. It holds what is true for this person only: labels, branches, real
   asymmetries, earlier surgery, decisions of the owner. It wins over this skill. If it is missing, ask about
   surgery, fractures, and missing teeth, and create it. Add such facts there, never to this skill, which is
   public.
2. Get an overview:
   ```bash
   maskctl info --json                      # grid, labels, boxes
   maskctl branch list --json
   maskctl -b BRANCH log --json             # what was done and why
   maskctl -b BRANCH check list --json      # what must stay true
   maskctl image list --json                # is the CT there?
   ```
3. If the CT is missing, add it before anything else:
   ```bash
   segctl scan add ct.zip --name a --json   # skip if .segwork/ has it
   segctl scan export a /tmp/ct.nii.gz --json
   maskctl image add ct /tmp/ct.nii.gz --json
   ```

A labelmap from elsewhere becomes a workspace with `maskctl init labelmap.nii.gz`.

Labels of `segctl`: 1 mandible, 2 lower teeth, 3 skull, 5 maxillary sinuses, 6 frontal sinuses, 7 upper teeth.
**5 and 6 are air**, laid over the empty space. The skull must be right without them.

## The Working Loop

Use this loop for every edit, whatever the chapter.

1. **Work on a copy or a test branch.** `maskctl branch create try --from BRANCH`, then `-b try`. `scan` saves
   selections into the workspace, so run many scans in a copy of `.maskwork/`.
2. **Look at the CT and the labels together**, in all three directions:
   ```bash
   maskctl -b try slice --image ct --window -1000 1500 --axis coronal --at 285 --box X0 Y0 Z0 X1 Y1 Z1 --grid --json
   maskctl -b try slice --image ct --window -1000 1500 --ortho --at-xyz X Y Z --json
   ```
   Purple means that the CT has no data there. It does not mean air.
3. **Edit** with the smallest tool that does it, in a box or selection. Try strengths with `--sweep` or
   `--preview`, look at the one picture, then `commit-preview ID`. For an edit made in a script:
   `export part.npy --box ...`, change the array (`[x, y, z]`), `import part.npy --box ... -m "why"`.
4. **Check** what you wanted and what you did not want:
   ```bash
   maskctl -b try diff OLD NEW --spots 24 --json      # every changed place, before and after
   maskctl -b try check run --against OLD --json      # exit 3 if a saved check fails
   maskctl -b try scan openings --labels skull --against OLD --max-radius-mm 1.6 --json
   maskctl -b try render --mode smooth --view orbit --compare OLD --json
   ```
5. **Look at the pictures yourself**, close up and from several sides. Numbers alone missed most mistakes.
6. **Take it over:** `maskctl merge try --into BRANCH`, or `import` the result as one revision. Then `export`,
   and commit the export together with `.maskwork/`.

Pass `--json` to every command and `-b` to every command that is not about `main`. Exit codes: 1 is an
operational error, 2 wrong usage, 3 refused with nothing written. Edits only change the target label and
background unless you pass `--overwrite-labels`. Boxes are voxel indices, both ends included, always six
values.

## Rules That Always Hold

- **The CT decides, not the labelmap.** Never open, close, add, or remove anatomy from the shape of the labels
  alone. If the scan does not show it clearly, leave it and say so.
- **No automatic repair of the whole head.** Hole filling, seam removal, and smoothing belong in small boxes
  around a defect that you have looked at.
- **Never copy regions back from the first segmentation.** It is evidence, not a source.
- **Structures that nature separates stay separate:** septum and turbinates, turbinates and side wall except at
  their root, jaw and skull, upper and lower teeth, neighbouring crowns.
- **Save a check for every opening or wall you repair**, so that the next edit cannot undo it.
- **Medical data stays on this machine.** Never upload scans, labelmaps, or pictures of them, never commit
  scans, and never print names or dates from DICOM headers.
- **A printed implant never goes into a body.** Models are for looking at.

## What Went Wrong Most Often

| Mistake                                                             | Do this instead                                                                 |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| A real canal was closed because it looked like a hole               | Compare with the other side and the CT, see [anatomy.md](references/anatomy.md) |
| A real gap was bridged, or a real asymmetry corrected               | Read the facts in `AGENTS.md`, then the CT                                      |
| Straight ridges and stray voxels stayed at the border of a work box | Leave a margin, blend at the border, look at the box faces afterwards           |
| Smoothing closed small canals or opened thin walls                  | Use `--keep-topology`, and run the checks again after every smoothing           |
| Clean-up of small islands removed real, thin bone                   | List them with `scan islands` and look before you drop anything                 |
| A check passed although the canal was closed                        | Force the way with `--via`, and test the check on a version that is wrong       |
| The numbers improved and the model looked worse                     | Judge teeth and surfaces by close-up renders. The owner prefers a crafted look  |
| An average said "level", and the owner saw a slant                  | Compare left and right place by place, and report what is left over             |
| A total looked normal and hid the one bad spot                      | Report the worst place too. When the owner doubts a number, measure again       |
| Every check passed, and a part stuck out where no check looked      | Look at each part from the inside too, and in a cross-section along its axis    |
| An implant looked right on the bone and odd on the face             | Judge it under the skin, see [face.md](references/face.md)                      |
| The report said "done", and the owner found the defect              | Look from front, back, both sides, below, and inside before you report          |

When the owner sends a screenshot with marked spots, find every one of them in voxel coordinates and answer
each by name. Check first which revision it shows and whether the image's left is the patient's right. In the
report, say what you changed, what you are unsure about, and which walls you rebuilt because the scan is too
coarse to show them.
