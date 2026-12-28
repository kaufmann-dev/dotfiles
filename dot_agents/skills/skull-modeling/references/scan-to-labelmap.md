# From CT Scans to a Labelmap

`segctl` keeps scans, alignment, and model results in `.segwork/` and writes labels into a normal `maskctl`
workspace. The result is a good start, not a finished skull: walls thinner than the scan resolves are missing
in places, most small canals are closed, and teeth are too thick.

## Make It

```bash
segctl scan add ct_a.zip --name a --json     # folder, ZIP, NIfTI, NRRD, or MetaImage; no personal names
segctl scan add ct_b.zip --name b --json
segctl model run --json                      # minutes per scan without a graphics card: run in the background
segctl align --primary a --json              # only with several scans
segctl build --json
```

- **Scan series:** take the thinnest slices with a sharp bone kernel. Slices of 1 mm or less are needed for
  the nose and the skull base. A tilted scanner ring is handled on import.
- **Voxel size:** `build` takes that of the finest scan. 0.4 mm was enough for a head CT. Finer grids cost
  time, and the scan has no more detail. Use `--like FILE` for the grid of an existing labelmap.
- **TotalSegmentator:** `model run` uses the installed `TotalSegmentator` command and downloads missing
  weights. If it is missing or does not fit, tell the owner. Do not install or update it, because other
  programs use it too.
- **`build --force`** deletes the existing `.maskwork/` and its history. Ask first if it holds edits.

## Merge Two Scans

Merging makes one complete labelmap from partial scans of one person, for example when one scan lacks the top
of the head.

- **`--primary`** sets the position of everything, also of the jaw, which sits differently in every scan. Take
  the sharper scan. The other one adds what the main scan does not show, and thin bone that it shows better.
  It never removes bone inside the main scan. Equal weights blurred the ear bone.
- **After `align`,** open the overlay picture and read `movement_mm`. The skull should fit to about half a
  voxel. The jaw may have moved several millimetres. A refusal means that the scans share too little.
- **After `build`,** look for a step where the scans meet: raking light from outside, slices from inside. If
  there is one, use `blend-seam --seam-box`, see [finishing.md](finishing.md). Check that long thin parts such
  as the styloid processes are complete. A box that cut off the spine once took one of them along.

## Correct Doubtful Places

1. `segctl survey --json` lists places, worst first, with box, reason, picture, and a sweep to try. Yellow is
   the outline now, red is the find.
2. Work by region: one box around a whole ear bone or the whole nose, with a margin. Labels at the border of
   the box stay as they are.
3. Compare several strengths in one picture, and with the scan at the same slice:
   ```bash
   segctl refine --box X0 Y0 Z0 X1 Y1 Z1 --slice y --sweep air=0.5,1,1.5 --json
   maskctl slice --image fused --window -1000 1200 --axis y --at Y --box X0 Y0 Z0 X1 Y1 Z1 --json
   maskctl commit-preview PREVIEW_ID -m "why" --json
   ```
   Take the strongest one that adds no specks and cuts no wall. Commit it before you sweep the next region,
   because a preview only fits the revision it was made from.
4. Run `survey` again. Stop when the rest are not real errors.

| Region or reason                                    | Start with                                |
| --------------------------------------------------- | ----------------------------------------- |
| Air cells filled with bone (`bone_in_air`)          | `--sweep air=0.5,1,1.5`                   |
| Thin walls of nose and orbits (`wall_not_labelled`) | `--sweep wall=0.5,0.75,1,1.25 --air 0.25` |
| Faint wall that no weight closes                    | `--bone` lines along the wall             |
| Canal or opening filled with bone                   | `--empty` lines along its middle          |

- **Lines** look like `--bone 300,303,280:300,314,276:300,320,277`. Draw one per slice, at most two slices
  apart, and repeat the option. Later `refine` calls and `maskctl` edits keep these voxels.
- **Do not raise `wall` until everything is closed.** The lining of the nose looks almost like thin bone and
  turns into false walls.
- **Leave alone:** finds between biting teeth, and walls that only one noisy slice shows.
- **Limits:** 8 million voxels per box, 6 values per sweep.

## Before You Go On

```bash
maskctl scan islands --labels skull --json   # look first: a loose turbinate or styloid is real
maskctl clean -l skull --drop-islands --min-voxels 100 -m "remove crumbs" --json
maskctl render --mode raking --view overview --json
```

Then follow [repair.md](repair.md) for canals and walls. `survey` does not find gaps of a single voxel. With a
finished labelmap of the same scan, `segctl compare REFERENCE --json` measures overlap, missing and extra
bone, and how many thin walls were found. The default weights were tuned on one skull only.
