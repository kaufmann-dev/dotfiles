# Print Version, STL Files, Stand

## Two Models, Two Folders

The finished labelmap stays accurate. A print version is a simplified copy in a folder of its own, with its own
history (`maskctl init copy.nii.gz` there), and its simplifications never go back. Ask what the owner
wants: an exact copy with open sinuses and canals, or a sturdy print. For a sturdy print this was accepted:

- **Outside: exactly the finished model.** Styloid processes, thin plates under the skull, and all edges stay.
  Trimming them for strength was rejected.
- **Inside: solid.** Brain cavity, sinuses, air cells, and canals are filled. The infill of the slicer saves
  the material. Canal openings and orbit fissures remain as shallow hollows.
- **Nose:** one clean cavity without septum and turbinates, cut to the real shape of the opening. Leftover
  plates look broken.
- **Rear nose openings and base opening:** keep the full real edge and end in a dome, about 13 and 18 mm deep.
- **Every hollow ends in a rounded, organic shape.** A flat wall or a straight edge is the first thing the
  owner sees.
- **Orbits have no holes.**
- **Gaps between teeth stay open**, exactly as in the finished model. Filling steps like to close them.
- **Two pieces:** skull with upper teeth, jaw with lower teeth, at least 0.5 mm apart. Remove labels 5 and 6.

Traps: a step that dropped tiny spikes also removed a paper-thin piece of the orbit roof, so rebuild from
before such a step instead of patching. Filling left bone-labelled crumbs between teeth: run `scan contacts`
and look at slices. Saved checks for canals fail on this copy on purpose.

## STL Files

```bash
maskctl -b print mesh skull.stl --labels skull,teeth_upper --close-slits --json
maskctl -b print mesh mandible.stl --labels mandible,teeth_lower --close-slits --json
```

- **For the cleanest surface,** use `scripts/skull_mesh.py` of this skill. Its rims are smoother than those of `mesh`, and
  the files already lie in the head frame, see [Head Directions](moving-and-fitting.md#head-directions). It takes about
  4 minutes for a skull. The amounts of smoothing were tuned for voxels of 0.4 mm. `--printable` closes the slits between
  teeth.
  ```bash
  uv run PATH_OF_THIS_SKILL/scripts/skull_mesh.py --workspace .maskwork --branch BRANCH --out meshes \
    --part skull=3,7 --part mandible=1,2
  ```
- Compare `pieces`, `cavities`, and `through_holes` with what you expect. A solid skull has one piece, no
  cavities, and only two large through-holes, under the cheekbones, plus small gaps between teeth.
- `--smooth auto` smooths broad bone more than teeth and thin parts. Thin rims can show slight steps. Look at
  teeth, temples, and the back of the head up close. `light` moves the surface least. `strong` wears down
  detail.
- The surface error from fewer triangles is 0.05 voxels by default. More triangles are not visible in a print.
- To set the model upright, turn only the mesh: `--transform M.json`, a 4x4 matrix in RAS mm. Never turn the
  labelmap, because that resamples it. Level the Frankfort plane, see
  [moving-and-fitting.md](moving-and-fitting.md).
- Never repair an STL by hand. Change the labelmap or the script and build all parts again.

## Stand

If the model's repository has a build script for the stand, use it. For a new one, this design worked:

- All parts share one frame, table at z = 0. The set goes together straight down: jaw onto the stand, then the
  skull.
- Contact faces are the undersides of the parts themselves, moved down by the play (about 0.9 to 1.2 mm
  sideways, 0.15 mm in height). So they fit without undercuts.
- A rear post carries the skull like the first neck vertebra: a collar under the joint surfaces around the
  base opening, and a plug in the opening. A front post supports the hard palate from inside the jaw arch. The
  jaw rests at the chin and on two slim posts under the inner half of its lower edge, close to the jaw angles,
  which keeps the outer side free. The chin alone is not enough: the centre of gravity of the jaw lies behind it.
  Posts just behind that point hold, but the jaw sits loosely. Leave 20 mm or more. With implants at the jaw angles,
  the posts have to move forward again, against the inner sides.
- Set the jaw about 1.2 mm lower than scanned, because teeth in contact would carry the weight.
- No overhang steeper than 45 degrees, so that it prints without supports. A small chamfer at the bottom edge.

Check: every file is one closed shell, no crossing faces, skull and jaw at least 0.6 mm apart, each part can
be lowered past the others, and the centre of mass lies well inside the foot.

Print skull and jaw separately, life-size at 100 %. Scale all parts by the same factor or they no longer fit.
