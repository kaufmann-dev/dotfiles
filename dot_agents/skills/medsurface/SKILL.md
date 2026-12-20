---
name: medsurface
description: Use the medsurface CLI to inspect medical image volumes, strictly convert volume storage formats, extract surface meshes from intensity volumes or labelmaps, remove stair-step ripples from extracted surfaces, fuse matching scans or masks into editable binary or label-preserving labelmaps, round-trip labelmaps through editable Minecraft Java worlds, and validate or repair meshes. Use when the user asks to process supported DICOM series or multi-frame DICOM files (such as CBCT exports), NIfTI, NRRD, or MetaImage data with medsurface.
---

# medsurface

Use the installed `medsurface` command. Run `medsurface COMMAND --help` before
using options not covered here.

Treat source images, logs, JSON reports, labelmaps, and meshes as potentially
identifying medical data. Never present an output as suitable for diagnosis,
treatment planning, or another clinical decision. Segmentation, registration,
resampling, smoothing, and field-of-view capping can change or omit anatomy; a
structurally valid mesh can still be anatomically wrong.

## Inspect and select volumes

`INPUT` may be a supported image file or a directory tree containing DICOM,
NIfTI (`.nii`, `.nii.gz`), NRRD (`.nrrd`, `.nhdr`), or MetaImage (`.mha`,
`.mhd`) volumes.

A multi-frame DICOM file that holds a whole volume, such as a CBCT export, is
one volume. Supported types are Enhanced and Legacy Converted Enhanced CT, MR,
and PET, plus X-Ray 3D Angiographic and Craniofacial objects. `list` marks other
multi-frame objects as unusable and gives the reason, such as secondary captures
or cine loops. It does the same for files whose frames lack plane geometry,
disagree in orientation, spacing, or rescale, are out of position order, or
drift sideways. Never work around such a rejection, for example by splitting
the frames into a classic series.

Inspect every directory or potentially multi-volume input immediately before
processing it:

```sh
medsurface list INPUT
```

Use only the positive integer ID displayed by `list`. Never use a DICOM UID,
series number, description, or filename as a selector. Omit the selector only
when `list` marks an automatic default or the input is one direct supported
file. If selection remains ambiguous, ask the user to choose an ID.

## Strictly convert a volume

Use `convert` only to change storage format:

```sh
medsurface convert INPUT --volume ID -o OUTPUT.nii.gz
medsurface convert INPUT -o OUTPUT.nrrd --strip-metadata \
  --json conversion.json
```

Atomic outputs are `.nii`, `.nii.gz`, `.nrrd`, and `.mha`. Detached `.nhdr`
and `.mhd` files are input-only. The suffix selects format and compression.

Conversion preserves the loaded voxel values, scalar pixel type, components,
dimensions, spacing, origin, and direction. It does not threshold, cast,
resample, normalize, or reorient. Metadata preservation is best effort;
`--strip-metadata` removes source metadata while retaining required format
headers. The command writes a temporary sibling, reads it back, verifies the
core image contract, and only then atomically replaces the destination.

Do not use `convert` to create a mesh. Use `extract` for that.

## Extract an intensity surface

Use `extract` to segment one intensity volume and publish STL, PLY, or OBJ:

```sh
medsurface presets
medsurface extract INPUT --volume ID --preset bone -o MODEL.stl
medsurface extract INPUT --threshold auto -o MODEL.ply --json extract.json
```

The default `bone` preset assumes calibrated CT-like values. Use `--preset
auto` for uncalibrated intensities unless the user provides an intentional
numeric `--threshold`. Do not treat stored values as Hounsfield units after a
calibration warning.

Use processing overrides only when requested or needed:

- Segment with `--threshold`, `--median-mm`, `--closing-mm`, `--opening-mm`,
  `--min-island-mm3`, and `--all-islands`. Morphology values are kernel extents,
  not radii.
- Select extracted shells with `--components all|largest`.
- Set the surface grid with `--resample-mm`; `0` retains the native grid.
- Finish with `--mask-smooth-mm`, `--mesh-smooth-iters`,
  `--simplify-error-mm`, and `--post-mesh-smooth-iters`.
- Remove broad slice-terrace ripples with `--destep auto|all|band`; see
  "Remove stair-step ripples".
- Use `--no-cap` only when an open field-of-view boundary is intentional.

Extraction validates both the in-memory mesh and the serialized temporary mesh
before atomic publication. Inspect every warning. Do not run redundant
validation unless the user requests a separate check.

## Extract an external labelmap

Use `labelmap extract` for a direct NIfTI, NRRD, or MetaImage segmentation:

```sh
medsurface labelmap extract MASK.nii.gz -o MODEL.stl
medsurface labelmap extract SEGM.nii.gz --labels 25-50 -o SPINE.stl
medsurface labelmap extract SEGM.nii.gz --labels 25-50,91 \
  --split PARTS/ -o PARTS/combined.stl --json parts.json
```

Every finite, discrete, non-negative, nonzero value becomes one foreground
class. Fractional probability maps and empty labelmaps are rejected. Use
`--labels` (for example `3,7,12` or `10-14`) to extract only selected IDs;
selecting every present label matches omitting the flag. `--split DIR` writes
one validated mesh per label as `NNN_name.stl`, named from `--label-names
names.json` (an object such as `{"91": "skull"}`) or from a label table
embedded in a NIfTI input; with `--split`, `-o` is optional and receives one
combined mesh of every selected label, and its extension sets the per-label
file format. Each per-label surface matches a separate `--labels ID`
extraction. Labels without voxels are skipped with a warning; a label that
fails is reported without stopping the others, and the command then exits `1`.
Labelmap extraction has its own surface defaults and accepts the surface-grid,
smoothing, simplification, `--destep`, component, capping, size, JSON, and quiet controls
shown by `medsurface labelmap extract --help`.

## Remove stair-step ripples

CT and MR slice terraces can survive extraction as broad, shallow ripples on
smooth anatomy such as a skull vault. Both `extract` and `labelmap extract`
accept an optional final fairing stage. It is off unless `--destep` is given:

```sh
medsurface labelmap extract MASK.nii.gz -o MODEL.stl --destep auto
medsurface extract INPUT --volume ID -o MODEL.stl --destep band \
  --destep-axis z --destep-full-mm -555 --destep-frozen-mm -600
```

Choose the region:

- `auto` is the default choice. It freezes tightly curved detail such as
  teeth, orbital and nasal rims, and bone edges, keeps about 10 mm around large
  detail such as the face frozen, and fairs broad surfaces such as the vault.
  Tiny isolated bumps are faired with their surroundings.
- `band` ramps from never moving at `--destep-frozen-mm` to fully faired at
  `--destep-full-mm` along `--destep-axis` (default `z`), in model millimetres.
  Their order selects the faired side. Read `bbox_min` and `bbox_max` from
  `medsurface validate MODEL.stl --json quality.json` to place the ramp
  between the ripples and detail that must stay unchanged. Use it when `auto`
  protects too much or too little.
- `all` fairs every vertex and also rounds teeth and edges. Use it only when
  the user explicitly accepts that.

`--destep-iters` (default 600) sets the fairing reach and `--destep-max-mm`
(default 1) caps each vertex's displacement. The band options require
`--destep band`, and every tuning option requires `--destep`. Reach is
measured in triangles, so finer meshes need more iterations; too many
iterations slowly inflate the surface and trigger a warning when over 10% of
vertices reach the cap. Lower the iterations when that warning appears.

Fairing deliberately changes the faired anatomy: it flattens shallow features
such as sutures along with the ripples. Report the logged faired and frozen
percentages, displacement, and volume change. The JSON report records them
under `provenance.surface_finishing.destep`. Folding or self-intersecting
fairing is reverted locally; if no clean result exists, the unfaired surface is
kept with a warning. Judge ripples with smooth shading and low-angle light;
soft lighting and decimated previews hide them.

## Fuse volumes into a binary labelmap

List both inputs, select the intended volumes, and confirm that they show the
same subject and overlapping non-deforming anatomy:

```sh
medsurface list FIXED
medsurface list MOVING
medsurface fuse FIXED MOVING \
  --fixed-volume FIXED_ID --moving-volume MOVING_ID \
  --preset bone --grid-mm 0.8 -o FUSED.nrrd --json fusion.json
medsurface labelmap extract FUSED.nrrd -o FUSED.stl
```

The fixed input defines the physical coordinate system. Intensity fusion
segments and cleans each input independently, rigidly registers moving
foreground to fixed foreground, resamples both masks onto an axis-aligned
isotropic grid, and publishes scalar `uint8` values `0` and `1`. Use
`--fixed-threshold` and `--moving-threshold` when the scans need different
thresholds. The grid spacing is `--grid-mm` (default `0.4 mm`); a finer grid
preserves more detail at cubic memory cost. Pass `--overlap first` instead of
the default `--overlap union` when the fixed scan should own every voxel inside
its acquired image box and the moving scan should only fill uncovered areas.

Fusion outputs are `.nii`, `.nii.gz`, `.nrrd`, or `.mha` only. Fusion never
writes a mesh and exposes no surface-smoothing, simplification, capping, or
component controls. Inspect or edit the binary result, then pass it explicitly
to `labelmap extract`.

## Fuse external labelmaps

Register and fuse two or more direct masks that represent matching rigid
structures. Each moving input is registered to the fixed input with the same
quality gates, using the union of its selected labels:

```sh
medsurface labelmap fuse FIXED_MASK.nii.gz MOVING_MASK.mha \
  --grid-mm 0.8 -o FUSED.mha --json fusion.json
medsurface labelmap fuse HEAD.nii.gz NECK.nii.gz CHEST.nii.gz \
  --preserve-labels -o BODY.nii.gz --json body.json
medsurface labelmap fuse FACE_2024.nii.gz WHOLE_HEAD_2023.nii.gz \
  --preserve-labels --overlap first -o SKULL.nii.gz
medsurface labelmap extract FUSED.mha -o FUSED.stl
```

Without `--preserve-labels`, every selected label is foreground `1` and the
output is a binary labelmap. With `--preserve-labels`, label IDs are kept: a
voxel is foreground where the selected-label occupancy exceeds `0.5`, so
touching labels never leave gaps between them, and each foreground voxel keeps
the label with the highest fused occupancy. The output is `uint8`, or
`uint16`/`uint32` when label IDs need it; NIfTI outputs carry the input label
table (and `--label-names`) so `--split` names its files. Use `--labels` to
fuse only selected IDs. The grid spacing is `--grid-mm` (default `0.4 mm`) in
both modes. Fusion output does not copy source metadata or intensity-preset
surface settings.

Both `fuse` and `labelmap fuse` accept `--overlap union|first` (default
`union`). `union` takes the maximum occupancy everywhere, so a coarser or
thicker moving mask can add voxels inside an earlier scan's field of view.
`first` applies command-line order precedence (`fixed`, then `moving 1`, ...):
each earlier input owns every voxel inside its acquired image box (including
background and all labels with `--preserve-labels`), so later inputs only fill
uncovered areas. Put the preferred or partial-field-of-view scan first;
registration still uses the full overlapping masks, and a moving input lying
entirely inside earlier inputs' fields of view warns because it contributes no
voxels. Because `first` uses each scan's rectangular acquired voxel box,
un-imaged corners outside a cylindrical CBCT field of view still count as
covered and suppress later scans there.

`medsurface` cannot establish subject identity. Never add `--force` unless the
user explicitly accepts bypassing registration-quality gates and the risk of a
plausible but incorrect fusion. `--force` does not bypass malformed
registration results, duplicate inputs, selection ambiguity, loading failures,
or voxel limits.

Do not invoke removed `merge`, `labelmap merge`, or `labelmap convert` commands.

## Edit a labelmap in Minecraft

Build a Minecraft Java 26.2 world from one direct labelmap file, let the user
edit it, then export the edited labels:

```sh
medsurface minecraft to-world MASK.nii.gz -o WORLD_DIR
medsurface minecraft inspect WORLD_DIR
medsurface minecraft validate WORLD_DIR
medsurface minecraft to-labelmap WORLD_DIR -o EDITED.nii.gz
```

One voxel is one block and label `0` is air by default. `--block-mm MM|auto`
resamples to cubic blocks by label coverage (`--fill-threshold`, `--crop`), and
`--orient anatomical` stands the anatomy upright without mirroring; the world
then records and exports that derived grid, so the export does not match the
source grid. Preview it with `medsurface minecraft resample`. At most 127
nonzero labels and 4,064 voxels along the vertical axis are supported.

`to-world` never overwrites an existing path. `--source-name` keeps the real
input name, which may identify a patient, out of the world. `--palette` takes
`{"5": "bone_block"}` or `{"5": {"block": ..., "name": ...}}` with blocks from
`medsurface minecraft blocks`. The user must close the world in Minecraft before
`validate` or `to-labelmap`. Unknown blocks inside the volume stop both commands
with counts and sample positions; never work around this by editing the
manifest. `to-labelmap` writes `.nii`, `.nii.gz`, `.nrrd`, or `.mha` with the
grid's geometry and pixel type and embeds label names in NIfTI outputs.

## Validate or repair a mesh

```sh
medsurface validate MODEL.stl
medsurface repair MODEL.stl -o REPAIRED.stl
```

Always write repairs to a separate file. Validation measures structural mesh
quality, not anatomical correctness, manufacturability, or clinical fitness.

Every command that reports results (`list`, `convert`, `extract`, `fuse`,
`validate`, `repair`, the labelmap commands, and the Minecraft commands) takes
`--json FILE` and
writes its report to that file. Pass `--progress json` to any command except
`presets` for JSON-lines progress on stderr (`status`, `stage_start`/
`stage_end`, `label_start`/`label_end`/`label_failed`, `combined_start`/
`combined_end`, `warning`, and `error` events); stdout stays empty and
the stream ends with one `result` event carrying the exit code and the same
report `--json FILE` writes. `--quiet` suppresses normal output but not
warnings or failures. Never let a primary output or JSON report alias another,
or overwrite an image header, DICOM instance, detached payload, or other
input.
