# Real Opening or Defect?

Contents: [Test](#test) · [Openings that are real](#openings-that-are-real) ·
[Places where holes are usually false](#places-where-holes-are-usually-false) · [Nose](#nose) ·
[Sinuses](#sinuses) · [Ear bone](#ear-bone)

## Test

1. Is there an opening at the mirrored place? If yes, it is probably real, even if it looks like damage.
2. Is it in the list below? If yes, keep it open and compare its width with the CT.
3. Follow it in the CT, slice by slice. A canal continues as a tube with a bright rim and has two ends. A
   defect ends in a sinus or in the middle of a wall.
4. If only one side has it, the CT alone decides. Sides differ in healthy people.

## Openings That Are Real

Models and agents have filled, plated over, or pinched most of these.

| Opening                                   | Connects                                                | Trap                                                            |
| ----------------------------------------- | ------------------------------------------------------- | --------------------------------------------------------------- |
| Optic canal                               | Orbit and skull, above the superior orbital fissure     | A check without `--via` goes through the fissure                |
| Superior and inferior orbital fissure     | Orbit and skull, orbit and the space behind the cheek   | Hole filling with a wide box closes them                        |
| Foramen rotundum                          | Middle fossa and pterygopalatine fossa                  | Looks like a window into the sphenoid sinus if its wall is lost |
| Foramen ovale, foramen spinosum           | Middle fossa and the space under the skull              | Spinosum is only a few voxels wide and closes first             |
| Foramen lacerum                           | Under the tip of the ear bone, beside the clivus        | Ragged edge, looks like damage                                  |
| Pterygoid (Vidian) canal                  | Front of foramen lacerum and pterygopalatine fossa      | Ends at the lacerum, not in the sphenoid sinus                  |
| Sphenopalatine foramen                    | Pterygopalatine fossa and rear nose                     | Low contrast, easily called closed                              |
| Carotid canal                             | Enters under the ear bone, bends forward to the lacerum | Gets filled. Its wall to the ear cells is often invisible       |
| Jugular foramen, hypoglossal canal        | Beside and in front of the base opening                 | Jugular foramina differ in size between the sides               |
| Condylar canal                            | Behind the joint surfaces of the base                   | Often exists on one side only, or ends blind                    |
| Internal ear canal, stylomastoid foramen  | Back of the ear bone, behind the styloid process        | The facial canal between them is 2 to 3 voxels wide             |
| Incisive canal, palatine foramina         | Hard palate, front midline and rear corners             | The lesser palatine canals are close to the voxel size          |
| Infraorbital and zygomaticofacial foramen | Front of the cheek                                      | Smoothing closes them                                           |
| Mandibular foramen, mental foramen        | Inner side of the ramus, outer side near the premolars  | The canal between them may stay solid                           |
| Tear duct (nasolacrimal)                  | Inner corner of the orbit and lower nose                | Looks like a broken orbit wall                                  |

Large soft areas inside the condyles, the clivus, and thick skull bone are marrow. They are not holes and not
false bone: the labels are solid there.

## Places Where Holes Are Usually False

Orbit roof and floor, inner orbit wall, ethmoid roof beside the cribriform plate, sella floor, walls of the
sphenoid, frontal, and maxillary sinuses, roots of the turbinates, and the bony septum. These walls are
thinner than a voxel in places. The fine holes of the cribriform plate are too small for the grid, so it is
closed.

## Nose

- **Turbinates** hang from the side wall, the middle one also from the skull base. They never touch the septum
  or the floor. A turbinate that floats free has lost its root: reattach it where the CT shows it. Do not
  delete it as an island.
- **Septum:** only the rear part is bone (vomer and the plate of the ethmoid). The front part is cartilage, so
  it is missing in a bone model. Do not fill it in and do not straighten it.
- **Lining** looks like thin bone. Real bone is a thin brighter line inside the soft layer.
- **Bridge and tip of the nasal bones** can be uneven or have a gap after surgery or an old fracture. Ask, or
  look in `AGENTS.md`, before you repair them.

## Sinuses

- Every sinus has a real outlet into the nose. Keep it open: maxillary under the middle turbinate, frontal
  through a narrow channel down to the same place, sphenoid in its front wall.
- All other walls are closed. The septum between the two frontal or sphenoid sinuses can be crooked or have a
  gap.
- Air can reach into the anterior clinoid processes and the pterygoid roots, often on one side only. A narrow
  passage into such a cell is real.
- Test a sinus with labels 5 and 6 taken as empty (`--through 0,5,6`). Lids and lost bone hide under them.

## Ear Bone

Mastoid cells, middle ear, and the tube to the throat are air and open. Models fill many of the cells with
bone. Use `segctl refine` with `air`, see [scan-to-labelmap.md](scan-to-labelmap.md), instead of carving them
by hand.
