# Airway

Contents: [Make it](#make-it) · [The plan](#the-plan) · [Check](#check-it) · [Compare](#compare-with-standard-values) ·
[After](#after-a-jaw-surgery-estimated) · [Show](#show) · [Say](#say-what-it-is)

Tried on one real skull. The airway comes from the **CT**, because a labelmap has no soft tissue. Before a surgery it is
a measurement, after a surgery an estimate: keep the two words apart everywhere.

## Make It

A labelmap straight from `segctl` is good enough. The script needs its sinus labels 5 and 6, and the head frame: set the
three landmarks and `frame set` first, see [Head Directions](moving-and-fitting.md#head-directions).

```bash
S=PATH_OF_THIS_SKILL/scripts
segctl scan export a /tmp/ct.nii.gz --json
uv run $S/skull_mesh.py --workspace .maskwork --out meshes                # bones for the picture
uv run $S/airway.py look --ct /tmp/ct.nii.gz --out airway                  # to write the plan
uv run $S/airway.py look --ct /tmp/ct.nii.gz --out airway --plan plan.json # draws the plan: is it right?
uv run $S/airway.py run --ct /tmp/ct.nii.gz --out airway --plan plan.json  # about a minute
```

Add `--workspace` and `--branch` if they are not `.maskwork` and `main`. The labels have to lie on this CT. After a merge of two scans, that is the `--primary` one. Many head
scans end at the palate or the hyoid bone, and below that nothing is known; the script says how far the scan reaches.

## The Plan

Read the numbers off `look.png`. It shows the CT from the side in mm: y grows to the back, z up, 0 between the ear canals.

```json
{
  "middle": 0,
  "throat": [0, -20, -50],
  "palate_end": -45,
  "heights": {"palate": -28, "tongue": -50, "epiglottis": -70, "hyoid": -90},
  "roof": [[-100, 30], [-80, 15], [-60, 10], [-40, 5], [-25, -5], [16, -5]],
  "pieces": [{"stl": "meshes/skull.stl", "labels": [3, 7]}, {"stl": "meshes/mandible.stl", "labels": [1, 2]}]
}
```

- **`middle`:** x of the middle of the face, usually within 2 mm of 0. **`throat`:** a point (x, y, z) in the air behind the tongue.
- **`palate_end`:** y of the back edge of the hard palate.
- **`heights`:** where each part begins: just below the floor of the nose (or the top levels count part of it), the lower
  end of the soft palate, the tip of the epiglottis, and the hyoid bone.
- **`roof`:** a line of (y, z) points below the ethmoid cells and the sphenoid sinus. No threshold separates them, because
  they are open to the nose. Look at the two pictures beside the middle.
- **`pieces`:** the bones in their old position, with paths from the plan file. A piece that moves also gets `"matrix"`:
  4 x 4 numbers, or a file from `maskctl pose show PLAN --piece NAME -o FILE`. STL files from `maskctl mesh` lie in the
  frame of the scan: then add `"frame": "scan"` to the plan. The script stops if the pieces lie beside the bone.

## Check It

The breath passes only one channel. Beside it lie pockets that are mostly dead ends: niches beside the soft palate, and
the hollows in front of and beside the epiglottis. Counted along, they can almost double the narrowest place and hide it.
The script leaves them out of the area, but not out of the volume: say so.

- **`overlay.png` first:** blue is the channel, orange the pockets. Both have to follow the air in the CT, and blue has to
  be the way that the breath takes. An open mouth would join the mouth to the airway; this was not tried.
- **Threshold:** change `AIR` from -450 to -300 and -600. The area should change by less than about 10 percent.
- **Area, depth, and width belong together.** A throat can be wide but flat: the area is normal, and from the side it looks
  narrow. The area alone then contradicts what the owner sees.
- **Name the narrowest level and where it lies.** It can be behind the epiglottis, not only behind the tongue.

## Compare with Standard Values

Never fit a scale to the one airway at hand: then its widest place is always "good". These values are for the
**narrowest place**:

| Group                                  | Area in mm² | Depth in mm |
| -------------------------------------- | ----------- | ----------- |
| High probability of severe sleep apnea | below 52    | -           |
| Medium                                 | 52-110      | -           |
| Low                                    | above 110   | -           |
| Average of 10 healthy people           | 147 ± 112   | 7.8 ± 3.3   |
| Average of 10 people with sleep apnea  | 46 ± 18     | 4.6 ± 1.2   |

The limits go back to Lowe et al. and are quoted in many papers; the averages are from PubMed 17178502. Both are rough.
Colors as in airway software: red up to 52, orange, yellow at 110, green at 147, blue at 259, white from 370. The last
two are one and two standard deviations above the healthy average.

## After a Jaw Surgery: Estimated

As soon as a piece in the plan has a matrix, `run` also writes `after.stl`. Soft tissue follows the bone only in part. The
model is an elastic block of 2 mm cubes with the airway as a hollow in it. Skull, neck spine, and the back of the neck
hold it, the moved bone pulls it along, and a weak spring lets it sink back.

**`SETTLE` decides the result. Set it by patients, not by the wish for a wide airway.** 56 patients (PMC8529957) gained
7.7 cm³ in volume and 109 mm² at the narrowest place, with 3.3 mm of advancement in the upper and 9.4 mm in the lower jaw.
The spread was as large as the gain. In 20 others (PubMed 22695237), part of it was lost within 6 months. 13 mm matched
the volume on one skull; without the spring, the gain was about twice as large. Always give the range, `less` to `more` in
`airway.json`.

The labelmap draws the thin bones of the nose too thick, so some air lies in bone already before the surgery. The script
therefore compares this volume before and after.

## Show

`airway.png` shows the halved skull with the channel in color, `levels.png` cross-sections, and `heights.png` the area over
the height. For pictures of your own:

- **Bones neutral, only the channel colored** by its area. Nose grey, pockets pale.
- **Same scale for before and after,** with a color bar that names the limits, and a line to the narrowest place.
- **Cut bone:** give the back faces one flat, darker color. The cut then looks solid without closing the mesh.
- **Two surfaces that lie on each other flicker** into a pattern. Build channel and pockets separately.
- **Cross-sections seen from below,** face at the top: the patient's left is on the right. This is easily mirrored.

## Say What It Is

- One scan shows one moment. In sleep the muscles relax and the airway gets narrower.
- It is no diagnosis. When the narrowest place is in the medium range or below, mention a sleep study.
- When the owner says that a number does not fit what they know, measure again on the raw scan before you explain it.
