# Face

Contents: [Make it](#make-it) · [The plan](#the-plan) · [How it works](#how-it-works) · [Patients](#set-by-patients) ·
[Judge implants](#judge-implants-on-the-face) · [Show and say](#show-and-say)

Tried on one real skull, with both jaws moved far forwards and implants. The skin **before** comes from the CT. The skin
**after** is an estimate: keep the two words apart everywhere.

## Make It

It needs the head frame, see [Head Directions](moving-and-fitting.md#head-directions), and the bones as STL files.

```bash
S=PATH_OF_THIS_SKILL/scripts
segctl scan export a /tmp/ct.nii.gz --json
uv run $S/face.py look --ct /tmp/ct.nii.gz --out face --plan plan.json  # skin line with a grid, to write "profile"
uv run $S/face.py run --ct /tmp/ct.nii.gz --out face --plan plan.json   # 2 to 3 minutes
```

Add `--workspace` and `--branch` if they are not `.maskwork` and `main`. The scan has to show the skin of the whole
face. Where it ends, for example below the chin, the model adds a neck that holds nothing.

## The Plan

The same file as for the [airway](airway.md#the-plan) works. The face needs `middle`, `throat`, `pieces` and these two:

```json
{
  "profile": {"nose_tip": [-20, -5], "below_nose": [-30, -20], "upper_lip_fold": [-40, -30], "upper_lip": [-50, -40],
              "lower_lip": [-60, -50], "chin_fold": [-75, -60], "chin": [-95, -75]},
  "implants": ["implants/cheek_left.stl", "implants/cheek_right.stl"]
}
```

- **`profile`:** two heights in mm between which each landmark lies. The numbers above are made up. Read yours off
  `profile.png`; the orange dots have to sit on the right places. Leave out what the scan does not show.
- **`implants`:** in their final position, on the moved bones, in the same frame as the pieces.
- **`pieces`:** the bones in their **old** position, each with its `matrix`. Pieces that share a label count as cut
  apart.

The script stops if the pieces lie beside the bone of the scan. A second way to calculate the head frame can differ by 1
mm: nothing looks wrong, but the skin over the nasal bones came out much too thin. Use one frame for everything.

## How It Works

Fat, muscle and skin are an elastic block of 2 mm cubes with different stiffness. These parts were needed, each one
because the face looked wrong without it:

| Part                                                   | Without it                                       |
| ------------------------------------------------------ | ------------------------------------------------ |
| A weak spring that pulls tissue back (`SETTLE`)        | The tip of the nose rises by almost 7 mm         |
| Tissue slides over teeth and implants                  | Lumpy skin over the implants                     |
| Tissue is loose for 6 mm on both sides of a bone cut   | Creases at the jaw cuts                          |
| Tissue keeps 60 % of its distance to bone and implants | It is pressed flat, and the skin follows too far |
| Every node takes the average of the flesh around it    | The cubes show on the skin                       |

A stiff nasal septum made no difference.

**Move both jaws together, or do not trust the lips.** They are closed in the scan and stick together in the model. When
only the lower jaw went 6 mm forwards, the lower lip followed by 51 % instead of 68 to 89 %; the chin was right.

## Set by Patients

The script prints how far the skin follows the bone forwards, next to averages of patients, and fails if one lies more
than 12 points outside. **Never change `SETTLE` or the stiffness because another face looks better.**

| Landmark             | Share in patients |
| -------------------- | ----------------- |
| Tip of the nose      | 29 %              |
| Below the nose       | 51-57 %           |
| Fold above upper lip | 88-97 %           |
| Upper lip            | 82-96 %           |
| Lower lip            | 68-89 %           |
| Fold above the chin  | 103 %             |
| Chin                 | 92-96 %           |

Sources: PubMed 17577498 (31 patients, 9 to 11 mm), 3336648, 265348, and a study of 158 patients (Bral, Olate). The nose
gets 2 to 4 mm wider (PubMed 30188468). Compare without implants, `jaws` in `face.json`. For movements below 4 mm or
backwards, the shares are not checked, and the model was not tried.

Implants: skin follows a jaw angle implant by about 66 % (PubMed 34328575). For the orbital rim and the cheekbone, there
is only the estimate of a surgeon, 50 to 100 %. This is the least certain part of the picture.

## Judge Implants on the Face

An implant that looks right on bare bone can look odd on the face. Run the script after every change of the shape.

- **Draw several strengths next to each other,** with today's face as the first column, and let the owner choose. Same
  views for all: front, half turned from both sides, side, and once with light from above. Shadows show a ridge best.
- **Compare where and how far the skin moves,** not only the thickness. High on the cheekbone the soft tissue is thin,
  so 5 mm there moved the skin as far as 6 mm lower down.
- **Averages hide the difference.** The mean over the cheek was almost the same for 4 and 8 mm. Use the largest way, its
  place, and the steepest step below the eye.
- **Nobody knows how the skin will follow.** A middle strength still looks fine if it follows by half or fully. The
  strongest one does not.
- **What implants cannot do:** they fill a hollow below the eye and so take away its shadow, but not dark color in the
  skin. They do not lift the outer corner of the eye; it hangs on a ligament that needs an operation of its own.

## Show and Say

- Neutral clay color, never the texture of a photo. Never edit a photo of the person to show the result.
- `face.png` shows before and after, `ways.png` how far the skin moves, and `cuts.png` skin, bone and implants in
  cross-section.
- Always call it an estimate, and give the range `less` to `more` of `face.json`. Such calculations are usually 1 to 2
  mm off (PMC11122049), more at the lips.
- Do not read tenths of a millimetre: the same plan on a grid that lay 1 mm elsewhere differed by 0.3 mm, at most 0.6.
- Not included: swelling, scars, weight, age, and movement of the face. In a CT the person lies on the back, mostly with
  closed eyes.
