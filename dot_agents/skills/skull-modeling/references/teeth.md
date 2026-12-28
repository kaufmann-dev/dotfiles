# Teeth from a 3D Tooth Scan

A CT shows teeth blurred, too thick, and grown together at their contacts. An intraoral scan (one STL per
arch) shows the crowns exactly, but no roots and no bone. The accepted method takes **crowns from the tooth
scan, and position, roots, and bone from the CT**, and writes teeth and the bone around them in one step.

Without a tooth scan, leave the teeth as the CT shows them and only repair single spots. Sharpening CT teeth
and building teeth from formulas were both tried and rejected.

If the owner has already accepted the teeth, do not run this again. Fix single spots only.

## Make Them

The scripts are in `scripts/` of this skill. They need `uv`, `gcc`, the `.segwork/` folder with the `head`
models of the CT, and the labels of `segctl`. Both STL files are in mm, and gum on them is fine.

```bash
S=PATH_OF_THIS_SKILL/scripts; T=/tmp/teeth
maskctl -b BRANCH export /tmp/grid.nii.gz --json
uv run $S/prepare_teeth.py --segwork .segwork --scan a --grid /tmp/grid.nii.gz \
  --upper upper.stl --lower lower.stl --out $T
gcc -O3 -march=native -fopenmp $S/fuse_teeth.c -o $T/fuse_teeth -lm

maskctl branch create teeth --from BRANCH --json
maskctl -b teeth exec --box X0 Y0 Z0 X1 Y1 Z1 -l teeth_upper --overwrite-labels teeth_lower,skull,mandible \
  -m "teeth from the tooth scan" --json -- \
  $T/fuse_teeth $T/teeth.txt upper.stl $T/xf_upper.txt lower.stl $T/xf_lower.txt
```

The box is that of both tooth labels plus 10 voxels on every side. Both steps take seconds.

**Before the second step,** read what `prepare_teeth.py` printed:

- `fit_mm` should be below about 0.2 for both arches and for every scanned tooth. `determinant` must be 1.
  With -1, the scan would be a mirror image.
- `best_starts`: the first value should be clearly lower than the second. If not, the arch may sit one tooth
  off.
- `teeth.txt` holds one line per tooth, with column names in its first line. `scanned` 0 means that the tooth
  scan does not show the tooth, such as a wisdom tooth. It gets a calculated crown: tell the owner.
- Necks of lower incisors came out about 2 mm too far towards the biting edge compared with a table measured
  by hand. If the bone edge there looks wrong, correct `neck_x neck_y neck_z` or the number of roots in the
  table.

If a table value or the program changes, **start again from the revision before the teeth**. Never run it on
its own result, because old bone and roots would add up.

## Clean Up

Clean first, then smooth the **bone only**. Use the box of the step before:

```bash
for L in skull mandible; do
  maskctl -b teeth clean --box ... -l $L --fill-cavities --max-cavity-voxels 4000 --despeckle 1 --fix-pinches --json
  maskctl -b teeth clean --box ... -l $L --drop-islands --min-voxels 200 --json
  maskctl -b teeth smooth --box ... -l $L --method taubin --sigma-mm 0.8 --iterations 4 --max-shift-mm 0.65 \
    --min-thickness-mm 1.0 --feather-vox 5 --json
done
for L in teeth_upper teeth_lower; do
  maskctl -b teeth clean -l $L --fill-cavities --despeckle 1 --fix-pinches --drop-islands --min-voxels 200 --json
done
```

Do not use `smooth` or `dejump` on teeth. They fill the grooves between front teeth and flatten the chewing
surfaces. On the thin bone over the roots, `dejump` makes pinholes.

Then go tooth by tooth. This pass makes the difference between good and accepted, and no operator replaces it.
Render `--mode smooth --view view --radius 25` from the front, obliquely, from both sides, from behind, and
from the biting side, and remove with `sculpt`, one or two voxels at a time:

- bumps and short trenches on the front faces
- threads of one to three voxels between back teeth, and peep-holes of one voxel
- chipped edges, bone hooks and grooves behind the front teeth
- spurs behind the last molars

## What Decides the Quality

For changes to the program, or when a result looks wrong:

| Symptom                                | Cause and value that worked                                                                         |
| -------------------------------------- | --------------------------------------------------------------------------------------------------- |
| Arch tilted although the score is good | Bone or wisdom teeth were part of the target. Align only to enamel of scanned teeth in the CT image |
| Fit no better than 0.5 mm              | Aligned to labelmap voxels. Use the enamel surface in the grey values, about 0.1 to 0.2 mm          |
| Molars are hollow                      | Search distance shorter than half a molar. 9 mm                                                     |
| Pointed cones instead of incisors      | Gum was cut away across the whole crown. Cut only in the wedge between neighbours                   |
| Gum turned into bone or tooth          | Gum edge set too low. Measure it for every tooth and both sides, where the surface rolls outward    |
| Bone rim breaks into pieces            | Bone edge too far below the gum. 1.25 mm holds, 1.55 mm did not                                     |
| Bone looks like corduroy               | Bone put around each root alone. Blend neighbours over about 3 mm                                   |
| Roots open into the sinus              | One voxel of bone has to stay between root and sinus                                                |
| Upper and lower teeth fused            | Both arches claimed a voxel. The deeper one wins                                                    |

**Judge by looking.** A later version was closer to the tooth scan in every number, but the lower incisors had
merged, the chewing surfaces were flat, and the bone rim was gone. The owner rejected it.
