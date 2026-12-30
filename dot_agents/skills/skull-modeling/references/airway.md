# Airway

Contents: [Before](#before-measured-in-the-ct) · [Measure](#measure) · [Compare](#compare-with-standard-values) ·
[After](#after-a-jaw-surgery-estimated) · [Show](#show) · [Say](#say-what-it-is)

Tried on one real skull. The airway comes from the **CT**, never from the labelmap, which has no soft tissue. Before a
surgery it is a measurement, after a surgery an estimate: keep the two words apart everywhere. Work with a script in a
folder of its own that writes `before.stl`, `after.stl`, and the numbers.

## Before: Measured in the CT

1. **How far does the scan reach?** Look at a slice through the middle. A head scan may end at the palate or the hyoid
   bone. Below that nothing is known. Note from the DICOM field `PatientPosition` whether the person lay down.
2. **Resample** the CT into the head frame at 0.5 mm. Air is everything below -450 HU, halfway between air and soft
   tissue. Try -300 and -600 too: the area should change by less than about 10 percent.
3. **Close the nostrils:** drop the outside air that a ball of 5.5 mm radius can reach. The ball does not fit into a
   nostril.
4. **Take off the sinuses:** labels 5 and 6, then the ethmoid cells and the sphenoid sinus with a line (y, z) drawn by
   hand along the roof of the nose. No threshold separates them, because they are open to the nose.
5. **Keep the piece** that contains a point in the throat, and draw its outline over CT slices in all directions.

## Measure

The breath passes only one channel. Beside it lie pockets that are mostly dead ends: niches beside the soft palate, and
the hollows in front of and beside the epiglottis. Counted along, they almost doubled the narrowest place and hid it.

```python
# air: boolean grid [x, y, z], y to the back. Per column from the back wall forwards to the first tissue ...
behind = air[:, ::-1]
begun = maximum.accumulate(behind, 1)
behind = (behind & ~maximum.accumulate(begun & ~behind, 1))[:, ::-1]
# ... then on every level only the piece that is joined to the middle.
```

- **Area, depth, and width** at every level, from the hard palate to the hyoid bone. A throat can be wide but flat: the
  area is normal, and from the side it looks narrow. The area alone then contradicts what the owner sees.
- **Start below the floor of the nose,** or the top levels count part of it.
- **Name the narrowest level and where it lies.** It can be behind the epiglottis, not only behind the tongue.
- **Check the result on the raw voxels** of that slice, without the mesh, and once with cuts square to the channel.
- **Volume:** say whether it contains the pockets.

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

Soft tissue follows the bone only in part. This model runs in seconds:

- **Block** of 2 mm cubes around the face and throat, tissue as an elastic solid (Poisson's ratio 0.45), air at a
  thousandth of the stiffness. Cubes of 1.5 mm gave nearly the same result.
- **Held in place:** skull, neck spine, back of the neck. The back wall of the throat lies on the spine.
- **Moved:** every cut piece of bone, exactly as in the surgery script. Find the piece of a voxel by the nearest surface
  of the cut meshes, moved back.
- **Below the scan,** repeat the last slice for 40 mm, so that the cut edge does not hold the tongue.
- **Sinking back:** a weak spring at every point, `stiffness * (cube / L)²`. Without it the gain is about twice what
  patients have. `L` = 13 mm matched them, 9 and 25 mm serve as the range.
- **At the bone cut in the nose** the tissue shears by the whole movement and the surface folds. Smooth the
  displacement there by about 4 mm.
- Move the points of `before.stl` with the result. Then both cover the same stretch of the airway.

**Set the spring by patients, not by the wish for a wide airway.** 56 patients (PMC8529957) gained 7.7 cm³ in volume and
109 mm² at the narrowest place, with 3.3 mm of advancement in the upper and 9.4 mm in the lower jaw. The spread was as
large as the gain. In 20 others (PubMed 22695237), part of it was lost within 6 months.

**Check:** one closed piece without crossing faces, the back wall stays, and a looser spring gives a wider airway. Some
air may lie in bone already before the surgery, because labelmaps draw the thin bones of the nose too thick. So compare
this volume before and after instead of asking for zero.

## Show

- **Side view with the skull cut in half** at the middle of the face. Give the back faces one flat, darker color: the
  cut then looks like solid bone, without closing the mesh.
- **Bones neutral, only the channel colored** by its area. Nose grey, pockets pale. Build channel and pockets as separate
  surfaces; two that lie on each other flicker into a pattern.
- **Same scale for before and after,** with a color bar that names the limits, and a line to the narrowest place.
- **Curve of the area over the height,** with the range of the estimate as a pale band.
- **Cross-sections** at three levels, before and after on top of each other. Seen from below with the face at the top,
  the patient's left is on the right. This is easily mirrored.

## Say What It Is

- One scan shows one moment. In sleep the muscles relax and the airway gets narrower.
- It is no diagnosis. When the narrowest place is in the medium range or below, mention a sleep study.
- When the owner says that a number does not fit what they know, measure again on the raw scan before you explain it.
