# maskctl Reference

What `maskctl COMMAND --help` does not tell. Contents: [Choose an operator](#choose-an-operator) ·
[Select](#select) · [Views](#views) · [Scans](#scans) · [Sweeps](#sweeps) · [sculpt](#sculpt) ·
[pipeline](#pipeline) · [warp](#warp) · [exec](#exec) · [import and export](#import-and-export) · [Locks and
branches](#locks-and-branches) · [Errors](#errors)

## Choose an Operator

| Task                                  | Command                                                                           |
| ------------------------------------- | --------------------------------------------------------------------------------- |
| Slice steps                           | `destep -s SEL --axis z` or `--normal NX NY NZ`                                   |
| Step where two scans meet             | `blend-seam --seam-box X0 Y0 Z0 X1 Y1 Z1 --band-mm 8`                             |
| Contour jumps of more than one voxel  | `scan jumps`, then `dejump -s scan.jumps.1 --mode strict-ramp --max-shift-mm 1.2` |
| Small holes in a thin plate           | `clean --box ... --heal-holes --hole-axis x --max-hole-mm 2`                      |
| Crumbs, cavities, pinches             | `clean --drop-islands --min-voxels N --fill-cavities --despeckle 1 --fix-pinches` |
| Smooth without shrinking              | `smooth -s SEL --method taubin --sigma-mm 0.8`                                    |
| Sharper ridges or grooves             | `sharpen -s SEL --sweep strength=0.8,1.5,2.2`, optional `--mode crevices`         |
| Straighten a wall bent by an artefact | `straighten -s SEL --symmetry-plane --mode shift`                                 |
| Grow, shrink, open, close             | `morph -s SEL --op dilate --radius-mm 0.8`                                        |
| Exact shapes or voxels                | `sculpt`                                                                          |
| Bend a region                         | `warp`                                                                            |
| Several operators, rounded only once  | `pipeline`                                                                        |
| Own script on a region                | `exec`, or `export` and `import`                                                  |
| Change, split, or merge labels        | `labels relabel`, `labels separate`, `labels merge`                               |

- Every edit takes `-s SELECTION` or `--box`, `-l LABEL`, `-m "why"`, `--preview`, `--keep-topology`, and
  `--guard-min-thickness-mm`. Without `-l`, the most frequent label in the selection is the target.
- A preview belongs to the revision it was made from. Any other commit on the branch makes it invalid.
- `destep` protects tips, rims, and small openings, and nothing thinner than `--min-thickness-mm` (1.4) gets
  thinner. Use `--no-protect-features` only on broad, smooth bone. `--band` counts in voxels.

## Select

`select NAME` with `--box`, `--sphere`, `--slab AXIS LO HI`, `--halfspace OX OY OZ NX NY NZ`, `--label`,
`--component X Y Z`, `--contact A B RADIUS`, `--from OTHER`. Filters: `--surface DEPTH`, `--thin MM`,
`--facing NX NY NZ DEG`, `--image NAME --intensity LO HI`, `--dilate N`, `--erode N`. Combine with
`--mode add|subtract|intersect`. Selections belong to a branch, unless `--shared`. After an edit, refresh one
with `--rerun`.

## Views

- `render --mode`: `smooth`, `raking` (steps and seams), `voxel`, `labels`, `selection`, `diff` with
  `--against REV`, `jumps`, `thickness`, `leak`, `claims`, `branches`.
- `render --view overview` shows six sides, `orbit` nine around `--target X Y Z`, `view` one with `--azimuth`
  and `--elevation`. Azimuth 0 looks at the face, 90 at the patient's right side, 180 at the back. `--radius`
  in mm sets the zoom.
- `--camera X Y Z --yaw D --pitch D --fov D` looks from an empty voxel and cannot be combined with `--view`.
  Yaw 0 looks to the front, 90 to the patient's right, pitch 90 up.
- Cut away with `--clip-box`, `--cut-plane AXIS POS +|-`, `--hide LABELS`, `--ghost LABELS`.
- `slice` has voxel rulers with `--grid`. `--range LO HI --count N` makes a film strip, `--ghost-adjacent`
  adds the neighbouring slices, `--against REV` colours changes, `--ascii` prints a small region as text.
- `pick META.json U V` turns pixels of any picture into voxels. `profile` prints the height of a contour
  without a picture.

## Scans

`scan` alone gives a summary. `scan KIND` ranks places, saves them as selections `scan.KIND.N`, and suggests a
`next` command. All kinds take `--box`, `--labels`, `--limit` (10), and `--rev`.

| Kind         | Finds                                                                                               |
| ------------ | --------------------------------------------------------------------------------------------------- |
| `openings`   | Holes and channels up to `--max-radius-mm`. `--against REV`: only those that closed or opened since |
| `unwalled`   | Two materials of `--image` that touch with no label between them. `--range-a`, `--range-b`          |
| `islands`    | Separate pieces                                                                                     |
| `necks`      | Pieces that hang on by less than `--max-area-mm2`                                                   |
| `cavities`   | Enclosed empty space                                                                                |
| `thin`       | Walls thinner than `--min-mm` (2)                                                                   |
| `spikes`     | Single voxels that stick out, and pinches where voxels only touch at an edge                        |
| `jumps`      | Contour jumps between slices                                                                        |
| `stairsteps` | Terraces along `--axis`                                                                             |
| `contacts`   | Labels that touch. With `--pose`: overlap and gap of moved parts                                    |
| `symmetry`   | The mirror plane. `asymmetry` lists the places that differ most                                     |

The selection of an opening is its narrowest cross-section, so filling exactly these voxels closes it. Give
`--box` on a whole head, or `openings` and `necks` take long.

## Sweeps

`--sweep NAME=V1,V2,...` tries up to 6 values and draws them in one picture.

| Command      | Accepted `param` names                                             | Notes                                |
| ------------ | ------------------------------------------------------------------ | ------------------------------------ |
| `destep`     | `sigma_axis`, `sigma_ortho`, `max_shift`, `iterations`             | Renders sweep sheet in `raking` mode |
| `blend-seam` | `band`, `sigma_normal`, `sigma_tangent`, `max_shift`               | Renders sweep sheet in `raking` mode |
| `dejump`     | `max_shift`, `passes`, `window`                                    |                                      |
| `smooth`     | `sigma` (`sigma_mm`), `iterations` (`iters`), `max_shift`          |                                      |
| `sharpen`    | `strength`, `radius`, `crevice`, `ridge`                           |                                      |
| `straighten` | `strength`, `feather` (`feather_mm`), `thickness` (`thickness_mm`) | Auto-uses coronal 2D slice preview   |
| `morph`      | Any label (e.g., `radius`); values set `radius_mm`                 |                                      |

## sculpt

JSON array through `--stdin` or `-f FILE`. Coordinates and lengths are in **voxels**. `action` is `paint`,
`erase`, or `relabel`, and an optional `label` overrides `-l`.

```json
[
  {"op": "sphere", "action": "paint", "center": [300, 200, 150], "radius": 4.5},
  {"op": "ellipsoid", "action": "erase", "center": [300, 200, 150], "radii": [5.0, 3.0, 2.0]},
  {"op": "box", "action": "erase", "min": [290, 190, 140], "max": [310, 210, 160]},
  {"op": "capsule", "action": "paint", "points": [[300, 130, 150], [300, 150, 155]], "radius": 2.0, "radii": [2.5, 1.2]},
  {"op": "chisel", "action": "erase", "points": [[305, 130, 150], [305, 148, 150]], "normal": [0, 0, 1], "depth": 4.5, "angle_deg": 45.0},
  {"op": "plane-cut", "action": "erase", "origin": [300, 140, 150], "normal": [1, 0, 0], "width": 2.0, "bbox": [[290, 125, 140], [310, 155, 160]]},
  {"op": "slab", "action": "paint", "origin": [307, 200, 240], "normal": [1, 0, 0], "thickness": 3.0, "bbox": [[295, 175, 205], [319, 235, 275]]},
  {"op": "flood-fill", "action": "relabel", "seed": [300, 200, 150], "max_voxels": 50000, "label": 7},
  {"op": "voxels", "action": "paint", "coords": [[300, 200, 150], [301, 200, 150]]}
]
```

- `chisel`: `normal` points into the material. `plane-cut` and `slab` need `bbox`, or a selection for
  `plane-cut`.
- `--paint-voxels P.npy --erase-voxels E.npy` take N×3 integer arrays and refuse everything if one voxel does
  not fit (`error.refused` tells why). The JSON form skips such voxels silently.

## pipeline

JSON array through `--steps`, `-f`, or `--stdin`. The steps run on distances and are rounded to voxels once at
the end.

```json
[
  {"op": "smooth", "method": "taubin", "sigma_mm": 0.6, "iterations": 2, "max_shift_mm": 1.0, "min_thickness_mm": 1.0},
  {"op": "destep", "axis": 2, "sigma_axis": 2.0, "sigma_ortho": 0.75, "iterations": 2, "max_shift_mm": 1.0, "protect_features": true, "min_thickness_mm": 1.4},
  {"op": "sharpen", "mode": "unsharp", "radius_mm": 1.2, "strength": 1.5, "crevice_boost": 1.8, "ridge_boost": 1.2, "max_shift_mm": 0.8},
  {"op": "straighten", "symmetry_plane": true, "mode": "shift", "strength": 0.9, "feather_mm": 3.0, "thickness_mm": 1.2},
  {"op": "warp", "handles": [{"from": [300, 200, 150], "to": [302, 200, 150], "radius": 12.0}]},
  {"op": "mirror", "copy_positive_to_negative": true, "blend_vox": 2.0},
  {"op": "offset", "delta_mm": -0.3},
  {"op": "subtract-sphere", "center": [300, 200, 150], "radius_mm": 3.0}
]
```

- **`offset` with a negative `delta_mm` grows** the label, a positive one shrinks it.
- `axis` is 0, 1, or 2. `center` is in voxels, `radius_mm` in mm.

## warp

`warp -s SEL --stdin` with `[{"from": [300, 200, 150], "to": [304, 200, 150], "radius": 15}]`, all in voxels.

## exec

`maskctl exec -s SEL --pad 8 --preview --json -- python3 script.py`. The script gets paths in environment
variables. All arrays are indexed `[x, y, z]`.

| Variable                            | Content                                                                                          |
| ----------------------------------- | ------------------------------------------------------------------------------------------------ |
| `MASKCTL_ROI_IN`, `MASKCTL_ROI_OUT` | Labels (`uint16`), read the first and write the second                                           |
| `MASKCTL_ACTIVE`                    | 1 where a change counts. **All other voxels stay as they are**                                   |
| `MASKCTL_META`                      | JSON with `origin_ijk`, `padded_box`, `spacing_mm`, `index_to_world`, `labels`                   |
| `MASKCTL_SDF_IN`, `MASKCTL_SDF_OUT` | With `--with-sdf`: distance to the target label in mm, negative inside. Write this or the labels |
| `MASKCTL_IMAGE_IN`                  | With `--image NAME`: grey values (`float32`), `NaN` where the scan has no data                   |

A selection by label contains no air, so a script cannot grow the label. Use `--box` or `select --dilate`.

## import and export

- `export part.npy --box ...` writes a raw array, `export part.nii.gz --box ...` a volume that keeps its world
  position.
- `import FILE --box ... -m "why"` commits all changes as one revision or nothing. New labels must exist
  (`labels create`).
- `resample` changes the grid. Do it in a workspace of its own, because branches with different grids cannot
  be merged.

## Locks and Branches

- `lock --max-deviation-mm 2 --protect-label teeth_upper` refuses edits that go too far. `lock --off` clears
  it.
- `merge` combines branches voxel by voxel. On a conflict it saves the selection `merge.conflicts`.
- `claim` and `patch` exist for several agents at once. For one skull this was slower and worse than one agent
  working through the regions, because neighbouring parts depend on each other.

## Errors

| Code                                         | Do                                                                                       |
| -------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `no_change`                                  | The strength was too low to move a voxel. Raise it, or use `--sweep`                     |
| `stale_selection`                            | `select NAME --rerun`                                                                    |
| `branch_head_moved`                          | Make the preview again on the current revision                                           |
| `connectivity_broken`, `thin_wall_violation` | The edit would split or thin a wall. Lower the strength or make the region smaller       |
| `protected_label`, `deviation_exceeded`      | A lock is set. Find out why before you clear it                                          |
| `other_labels_changed`, `unknown_labels`     | The imported file changes labels you did not name, or uses ones that do not exist        |
| `grid_mismatch`, `shape_mismatch`            | Another grid, or not the box it was exported with                                        |
| `crossing_faces`, `invalid_mesh`             | `clean --fix-pinches`, or `mesh --smooth light`                                          |
| `outside_volume`                             | A moved piece leaves the grid. Use `render` or `mesh` with `--pose`, or export a `--box` |
