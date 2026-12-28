# Finishing: Steps, Seams, Smoothing

The goal is a surface that looks crafted: nothing sticks out, no terraces, no voxel rings, nothing that looks
like a threshold. This matters more to the owner than the last voxel of accuracy. It never justifies closing a
canal, opening a wall, or changing teeth.

## Order

Each step makes the next one easier. Finish anatomy first, because smoothing cannot repair it.

1. **Seam** between merged scans: `blend-seam --seam-box X0 Y0 Z0 X1 Y1 Z1 --band-mm 8 --sweep band=6,8,10`.
   Give the box of the smaller scan. `--axis-plane` cuts through the whole head and leaves stripes beside the
   scan.
2. **Slice steps:** `destep --axis z --sweep sigma_axis=1.5,2.5,3.5` on broad bone. The axis is that of the
   scan slices. For a tilted scan use `--normal NX NY NZ`. Two scans need two regions.
3. **Loose parts:** `scan islands`, reattach what is real, then `clean --drop-islands`.
4. **Holes and canals:** [repair.md](repair.md). **Teeth:** [teeth.md](teeth.md).
5. **Smooth bone** region by region, see below.
6. **Single spots:** `scan spikes`, then `clean --despeckle 1 --fix-pinches`, then by hand.
7. **All checks**, then the pictures.

Remove false bone and lids inside the nose and the sinuses before step 5. Smoothing turns them into convincing
walls.

## Smooth Without Damage

```bash
maskctl -b try select vault --box X0 Y0 Z0 X1 Y1 Z1 --label skull --json
maskctl -b try smooth -s vault --method taubin --keep-topology --max-shift-mm 0.6 --feather-vox 6 \
  --sweep sigma=0.5,0.8,1.1 --json
maskctl -b try commit-preview PREVIEW_ID -m "smooth the vault" --json
maskctl -b try check run --against OLD --json
```

- **Measure canals first and save checks with `--min-radius-mm`.** `--keep-topology` keeps a canal open but
  not wide: in one test the foramen rotundum shrank from 5 voxels to 1. The outlets of the sinuses, the Vidian
  canal, and the sphenopalatine foramen close first.
- **One pass per place.** Repeated passes drift, and thin plates wear away.
- **Thin plates** (orbit, ethmoid, bone over roots, wings of the sphenoid): Taubin with a small sigma, or
  leave them. `dejump` makes pinholes there.
- **Select broad bone and thin bone separately.** `select --thin MM` finds the thin part, `--mode subtract`
  takes it out.
- **Borders:** smoothing up to a box face leaves a straight ridge. Feather it, and end the box in a flat, calm
  area. Then look along all six faces with raking light.
- **Outer edges** such as the rim of the nose opening, orbit rims, and the zygomatic arch need small steps
  with `--preview`.

## Judge It

- `render --mode raking` shows steps and seams. `--mode smooth` shows how a mesh will look. `--mode voxel`
  always shows rings of one voxel (0.4 mm). They are the grid, not a defect.
- Before a final decision, look at the surface that will be used:
  `maskctl mesh /tmp/skull.stl --labels skull,teeth_upper --json`.
- View front, back, both sides, above, below, and inside the skull and the nose. Compare with `--compare REV`.
- `scan jumps` and `scan stairsteps` rank places. A low count is not proof that it looks good.

## Traps of Single Operators

- `clean --fill-cavities` without a box fills sinuses and air cells. Give a box or `--max-cavity-voxels`.
- `clean --keep-largest 1` deletes detached turbinates, styloid tips, and wisdom teeth. Look at `scan islands`
  first.
- `clean --heal-holes` needs `--hole-axis` across the plate and a box with only this plate.
- `straighten` is for a wall that is bent by an artefact. A crooked septum is real. Do not combine it with
  `select --thin`: the thick bump would count as an attachment.
- `morph` close joins neighbours that nature separates. Use it only inside a tight selection.
