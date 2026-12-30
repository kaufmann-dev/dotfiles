# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib", "meshlib==3.2.0.75", "nibabel", "numba", "numpy", "pyvista", "scikit-image", "scipy"]
# ///
"""Airway from the nostrils to the hyoid bone: measured in the CT, and estimated after a jaw surgery.

    uv run airway.py look --ct ct.nii.gz --workspace .maskwork --out airway                    # to write plan.json
    uv run airway.py run  --ct ct.nii.gz --workspace .maskwork --out airway --plan plan.json

look draws the CT in the head frame with a grid in mm, and also what is already in the plan. run writes before.stl,
overlay.png (the outline on the CT: look at it before you believe a number), airway.png, levels.png, heights.png and
airway.json. With moved pieces in the plan, it also writes after.stl. That one is an estimate: the soft tissue is an
elastic block that the bone pulls along, and SETTLE lets it sink back as in patients. airway.json then also holds the
result for tissue that sinks back more ("less") or less ("more"). What the plan holds is in references/airway.md.
Exits with an error if a check fails.
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import matplotlib
import meshlib.mrmeshnumpy as mn
import meshlib.mrmeshpy as mm
import nibabel as nib
import numpy as np
import pyvista as pv
from numba import njit, prange
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

from skull_mesh import crossing, head, labelmap, move, shells, step, to_mesh, write

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SINUSES = (5, 6)  # labels of segctl

FINE = 0.5  # mm, grid of the scan
COARSE = 4  # fine steps per step of the tissue model, so 2 mm
AIR = -450  # Hounsfield units; everything below is air
SIDE, FRONT, BACK, HIGH, DEEPEST = 76, -134, 16, 34, -130  # mm, the block of tissue, for an adult head
NECK = 40  # mm of neck added below the scan, so that its end does not hold the tongue
# Soft tissue further away than this many mm from the moved bone mostly stays where it is; the smaller, the less gain.
# Set on one skull, so that the volume gains about as much as the average of 56 patients, 7.7 cm3
# (pmc.ncbi.nlm.nih.gov/articles/PMC8529957). Without settling, the gain would be about twice as large.
SETTLE = {"after": 13.0, "less": 9.0, "more": 25.0}
SPRINGY = 0.45  # Poisson's ratio: soft tissue keeps its volume almost completely
NOSTRIL = 5.5  # radius in mm of a ball that does not fit into the nostrils; what it reaches is outside
STEP = 0.4  # mm between the measured levels
SOFT_ERROR = 0.04  # mm, surface error allowed when removing triangles

# Colors for the area in mm2, from published values for the narrowest place, never from the airway at hand. Severe sleep
# apnea is likely below 52, possible up to 110, and unlikely above (Lowe and others, in the review "Cone Beam Computed
# Tomography: Craniofacial and Airway Analysis" on tmjortho.ca). Healthy people have 147 +- 112 (pubmed 17178502): 259
# is one standard deviation above, 370 are two.
RISKY, SAFE, HEALTHY, WIDE, WIDEST = 52, 110, 147, 259, 370
SCALE = [(0, "#8c0d1c"), (RISKY, "#e02a2a"), (81, "#f28a1c"), (SAFE, "#f7d21f"), (HEALTHY, "#3bb143"), (203, "#1fa9bd"),
         (WIDE, "#2456cf"), (WIDEST, "#f1f4fc")]
FULL = 400  # mm2 at the end of the color bar
AREA = matplotlib.colors.LinearSegmentedColormap.from_list(
    "area", [(a / FULL, c) for a, c in [*SCALE, (FULL, SCALE[-1][1])]])
COLOURS = {"before": "#8d959f", "after": "#1d232b"}  # of the lines in the charts
BONE, NOSE, INK = "#e9e0ce", "#aab2bb", "#5f6670"
FOCUS, HALF = (-51, -26), 74  # y, z of the middle of the side view, and half its height in mm


# ---------------------------------------------------------------- plan and scan

def read_plan(path):
    """The plan with its pieces in the head frame; PARTS of the throat as (upper, lower) heights."""
    plan = SimpleNamespace(**json.loads(path.read_text()))
    if missing := {"middle", "throat", "palate_end", "roof", "heights"} - vars(plan).keys():
        raise SystemExit(f"the plan lacks {', '.join(sorted(missing))}")
    names = ("palate", "tongue", "epiglottis", "hyoid")
    heights = [plan.heights[n] for n in names]
    if sorted(heights, reverse=True) != heights:
        raise SystemExit("the heights in the plan have to fall from palate to hyoid")
    plan.parts = {n: (a, b) for n, a, b in zip(names, heights, heights[1:])}
    plan.top, plan.bottom = heights[0], heights[-1]
    plan.roof = sorted(plan.roof)
    plan.pieces = [SimpleNamespace(**piece) for piece in vars(plan).get("pieces", [])]
    plan.folder = path.parent
    return plan


def load_pieces(plan, to_head):
    """Points of every piece before and after the movement, and its faces."""
    scan = vars(plan).get("frame", "head") == "scan"
    for piece in plan.pieces:
        mesh = pv.read(plan.folder / piece.stl).clean()
        matrix = vars(piece).get("matrix", np.eye(4))
        if isinstance(matrix, str):  # a file from `maskctl pose show -o`
            matrix = json.loads((plan.folder / matrix).read_text())
        matrix = np.array(matrix, float)
        piece.points, piece.faces = np.asarray(mesh.points, float), mesh.faces.reshape(-1, 4)[:, 1:]
        if scan:
            piece.points, matrix = move(to_head, piece.points), to_head @ matrix @ np.linalg.inv(to_head)
        piece.moves = not np.allclose(matrix, np.eye(4))
        piece.goal = lambda points, matrix=matrix: move(matrix, points)
    return any(piece.moves for piece in plan.pieces)


def scan(args, middle, throat):
    """The CT and the labels on the fine grid of the head frame, the three axes, and the way into the head frame."""
    to_head = head(args.workspace, args.branch)
    image, (labels, affine) = nib.load(args.ct), labelmap(args.workspace, args.branch)
    values, from_head = np.asarray(image.dataobj, np.float32), np.linalg.inv(to_head)

    def at(points, matrix):
        return np.moveaxis(move(np.linalg.inv(matrix) @ from_head, points), -1, 0)

    z = np.arange(DEEPEST, 0, FINE)  # how far down does the scan cover the throat?
    corners = np.array([(middle + i, throat[1] + j) for i in (-30, 30) for j in (-30, 20)])
    column = np.concatenate([np.repeat(corners[:, None], len(z), 1), np.tile(z[None, :, None], (4, 1, 1))], -1)
    seen = np.isfinite(ndi.map_coordinates(values, at(column, image.affine), order=1, cval=np.nan)).all(0)
    if not seen.any():
        raise SystemExit("the scan does not show the throat. Is this the CT of this workspace?")
    low = z[seen.argmax()] + FINE
    axes = [np.arange(a, b + FINE / 2, FINE)
            for a, b in ((middle - SIDE, middle + SIDE), (FRONT, BACK), (low, HIGH))]
    points = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    ct = ndi.map_coordinates(values, at(points, image.affine), order=1, cval=np.nan)
    return ct, ndi.map_coordinates(labels, at(points, affine), order=0), axes, to_head


def find_airway(ct, labels, axes, plan):
    """Mask of the air from the nostrils to the lower end of the scan, without the sinuses."""
    x, y, z = axes
    air = ct < AIR
    wide, _ = ndi.label(ndi.distance_transform_edt(air | np.isnan(ct)) * FINE > NOSTRIL)
    outside = wide[len(x) // 2, 2, len(z) // 2]
    if not outside:
        raise SystemExit("no air in front of the face at the edge of the block: lower FRONT")
    air &= ndi.distance_transform_edt(wide != outside) * FINE > NOSTRIL + 0.7
    air &= ~np.isin(labels, SINUSES)
    air &= z < np.interp(y, *zip(*plan.roof))[None, :, None]
    found, _ = ndi.label(air)
    number = found[tuple(np.searchsorted(a, v) for a, v in zip(axes, plan.throat))]
    if not number:
        raise SystemExit("the point `throat` of the plan does not lie in air")
    return found == number


def surface(ct, airway, axes):
    """Smooth closed surface of the airway."""
    near = ndi.binary_dilation(airway, iterations=1)
    field = np.where(near, np.nan_to_num(ct, nan=0), 0).clip(-1000, 100) - AIR
    points, faces, _, _ = marching_cubes(np.pad(ndi.gaussian_filter(field, 0.8), 1, constant_values=-AIR), 0.0)
    points = (points - 1) * FINE + [a[0] for a in axes]
    shell, volumes = shells(points, faces)
    faces = faces[shell == np.abs(volumes).argmax()]
    used, faces = np.unique(faces, return_inverse=True)
    faces = faces.reshape(-1, 3)
    return points[used], faces if volumes[np.abs(volumes).argmax()] > 0 else faces[:, ::-1]


# ---------------------------------------------------------------- soft tissue

def stiffness(poisson):
    """24 x 24 matrix of a cube with stiffness 1; its change of volume counts at the middle only, or it would lock."""
    corner = 2.0 * np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]) - 1

    def gradient(at):
        parts = (1 + corner * at) / 2
        return np.stack([corner[:, c] * np.delete(parts, c, 1).prod(1) for c in range(3)], 1)

    shear, bulk = 1 / (2 * (1 + poisson)), poisson / ((1 + poisson) * (1 - 2 * poisson))
    matrix = np.zeros((8, 3, 8, 3))
    for at in corner / 3**0.5:
        g = gradient(at)
        matrix += shear / 8 * (np.einsum("ab,ij->aibj", g @ g.T, np.eye(3)) + np.einsum("aj,bi->aibj", g, g))
    g = gradient(np.zeros(3))
    return (matrix + bulk * np.einsum("ai,bj->aibj", g, g)).reshape(24, 24).astype(np.float32)


@njit(parallel=True, fastmath=True)
def forces(u, stiff, matrix, out):
    out[:] = 0
    nx, ny, nz = stiff.shape
    for odd in range(2):  # neighbouring slabs write to the same nodes
        for half in prange((nx - odd + 1) // 2):
            i = 2 * half + odd
            v, f = np.empty(24, np.float32), np.empty(24, np.float32)
            for j in range(ny):
                for k in range(nz):
                    for n in range(24):
                        v[n] = u[i + (n // 12), j + (n // 6) % 2, k + (n // 3) % 2, n % 3] * stiff[i, j, k]
                    f[:] = 0
                    for q in range(24):
                        for p in range(24):
                            f[p] += matrix[q, p] * v[q]
                    for n in range(24):
                        out[i + (n // 12), j + (n // 6) % 2, k + (n // 3) % 2, n % 3] += f[n]


def solve(stiff, held, target, settle):
    """Displacement of every node: target where held, elsewhere at rest. Conjugate gradients."""
    matrix = stiffness(SPRINGY)
    free = (~held)[..., None].astype(np.float32)
    share = np.zeros(held.shape, np.float32)  # stiffness of the cubes around each node
    for i, j, k in np.ndindex(2, 2, 2):
        share[i: i + stiff.shape[0], j: j + stiff.shape[1], k: k + stiff.shape[2]] += stiff / 8
    spring = share[..., None] * np.float32((COARSE * FINE / settle) ** 2)
    scale = free / (8 * matrix[0, 0] * share[..., None] + spring)
    u, a = np.where(held[..., None], target, 0).astype(np.float32), np.empty((*held.shape, 3), np.float32)
    forces(u, stiff, matrix, a)
    r = -a * free
    z = r * scale
    p, rz = z.copy(), float(np.vdot(r, z))
    first = rz
    for _ in range(2000):
        forces(p, stiff, matrix, a)
        a = (a + spring * p) * free
        step = np.float32(rz / float(np.vdot(p, a)))
        u += step * p
        r -= step * a
        z = r * scale
        rz, old = float(np.vdot(r, z)), rz
        if rz < 1e-7 * first:
            return u
        p = z + np.float32(rz / old) * p
    raise SystemExit("the tissue model did not settle")


def tissue(ct, labels, axes, plan):
    """Coarse grid with the stiffness of its cubes, the nodes held by bone, and where those go."""
    x, y, z = axes
    spine = (ct > 250) & (labels == 0)
    spine &= (np.abs(x - plan.middle)[:, None, None] < 38) & (y > plan.throat[1])[None, :, None] & (z < -18)
    spine = ndi.binary_opening(spine)
    bone = np.isin(labels, [n for piece in plan.pieces for n in piece.labels])
    some = (slice(None, None, COARSE),) * 3

    def touched(mask):
        return ndi.maximum_filter(mask.view(np.uint8), COARSE + 1)[some] > 0

    nodes = np.stack(np.meshgrid(*(a[::COARSE] for a in axes), indexing="ij"), -1)
    nearest = ndi.distance_transform_edt(~bone, return_distances=False, return_indices=True)
    label = labels[tuple(nearest)][some]
    held, target = touched(bone), np.zeros(nodes.shape)
    closest = np.full(held.shape, np.inf)
    for piece in plan.pieces:  # a node belongs to the closest piece that has its label
        here = held & np.isin(label, piece.labels)
        points = nodes[here]
        far = cKDTree(piece.points[::3]).query(points)[0]
        mine = far < closest[here]
        here[here] = mine
        closest[here], target[here] = far[mine], piece.goal(points[mine]) - points[mine]
    neck = touched(spine)
    target[neck] = 0
    held |= neck
    solid = np.nan_to_num(ct, nan=-1000) > AIR
    solid = solid[: (held.shape[0] - 1) * COARSE, : (held.shape[1] - 1) * COARSE, : (held.shape[2] - 1) * COARSE]
    blocks = solid.reshape(*(v for n in held.shape for v in (n - 1, COARSE))).mean((1, 3, 5))
    stiff = np.maximum(blocks**2, 1e-3)  # air gives way
    more = int(NECK / FINE / COARSE)
    stiff = np.concatenate([stiff[:, :, :1].repeat(more, 2), stiff], 2).astype(np.float32)
    held = np.concatenate([neck[:, :, :1].repeat(more, 2), held], 2)
    target = np.concatenate([np.zeros((*held.shape[:2], more, 3)), target], 2)
    for edge in (np.s_[:, -1], np.s_[:, :, 0], np.s_[:, :, -1]):  # back of the neck, lower end, brain
        held[edge], target[edge] = True, 0
    return stiff, held, target


def follow(points, u, axes, plan):
    """Points of the airway wall after the movement. In the nose, the step at the bone cut is spread over some mm."""
    at = ((points - [a[0] for a in axes] + (0, 0, NECK)) / (FINE * COARSE)).T
    even = ndi.gaussian_filter(u, (2, 2, 2, 0))
    way, calm = (np.stack([ndi.map_coordinates(v[..., i], at, order=1, mode="nearest") for i in range(3)], 1)
                 for v in (u, even))
    nose = 1 - step(-6, 6, points[:, 1:2] - plan.palate_end)
    return points + way + nose * (calm - way)


# ---------------------------------------------------------------- measuring

def inside(mesh, plan):
    """Air on a grid of STEP mm around the throat, and the three axes."""
    low = np.array((plan.middle - 43, plan.throat[1] - 32, plan.bottom - 2), float)
    size = np.round(np.array((86, 54, plan.top - plan.bottom + 4)) / STEP).astype(int)
    p = mm.MeshToDistanceVolumeParams()
    p.vol.origin, p.vol.voxelSize = mm.Vector3f(*map(float, low)), mm.Vector3f(STEP, STEP, STEP)
    p.vol.dimensions = mm.Vector3i(*map(int, size))
    air = np.asarray(mn.getNumpy3Darray(mm.meshToDistanceVolume(mm.MeshPart(mesh), p))) < 0
    return air, [a + STEP * (np.arange(n) + 0.5) for a, n in zip(low, size)]


def channel(air, x, middle):
    """The part that the breath passes: from the back wall forwards to the first tissue, joined to the middle.

    Leaves out the dead ends in front of the epiglottis, and the pockets beside it and beside the soft palate.
    """
    behind = air[:, ::-1]
    begun = np.maximum.accumulate(behind, 1)
    behind = (behind & ~np.maximum.accumulate(begun & ~behind, 1))[:, ::-1]
    main = np.zeros_like(air)
    for k in range(air.shape[2]):
        found, _ = ndi.label(behind[..., k])
        size = np.bincount(found[np.abs(x - middle) < 3].ravel(), minlength=2)
        main[..., k] = found == size[1:].argmax() + 1
    return main & air


def profile(mesh, plan):
    """For every level: height, area of the channel in mm2, its width and its depth in the middle in mm, and all air."""
    air, (x, _, z) = inside(mesh, plan)
    main = channel(air, x, plan.middle)
    middle = main[np.abs(x - plan.middle) < 2].sum(1).mean(0) * STEP
    wide = [np.ptp(np.flatnonzero(level)) * STEP + STEP for level in main.any(1).T]
    return np.stack([z, main.sum((0, 1)) * STEP**2, wide, middle, air.sum((0, 1)) * STEP**2], 1).round(2)


def numbers(rows, plan):
    """Volume of all air in cm3 from the hard palate to the hyoid bone, narrowest level, and size of each part."""
    rows = np.asarray(rows)
    z = rows[:, 0]
    whole = rows[(z < plan.top) & (z > plan.bottom)]
    narrow = whole[whole[:, 1].argmin()]
    found = {"volume": whole[:, 4].sum() * STEP / 1e3, "height": narrow[0], "area": narrow[1], "depth": narrow[3]}
    for name, (high, low) in plan.parts.items():
        part = rows[(z < high) & (z > low)]
        found |= {f"{name}_area": part[:, 1].min(), f"{name}_width": part[:, 2].mean(),
                  f"{name}_depth": part[:, 3].mean()}
    return found


def check(rows, meshes, plan):
    failures = 0

    def expect(ok, text):
        nonlocal failures
        failures += not ok
        print(("ok    " if ok else "FAIL  ") + text)

    for name, mesh in meshes.items():
        solids = len(shells(mn.getNumpyVerts(mesh), mn.getNumpyFaces(mesh.topology))[1])
        holes, crossed = mesh.topology.findHoleRepresentiveEdges().size(), int(crossing(mesh).sum())
        expect(solids == 1 and holes == 0 and crossed == 0,
               f"{name}: {solids} piece, {holes} holes, {crossed} crossing faces")
    size = {name: numbers(r, plan) for name, r in rows.items()}
    for name, n in size.items():
        print(f"      {name}: {n['volume']:.1f} cm3, narrowest {n['area']:.0f} mm2 at height {n['height']:.0f}, "
              f"{n['depth']:.1f} deep; "
              + ", ".join(f"{p} {n[p + '_area']:.0f} mm2, {n[p + '_width']:.0f} wide, {n[p + '_depth']:.1f} deep"
                          for p in plan.parts))
    if "after" not in rows:
        return failures

    def shared(job):
        name, piece = job
        points = piece.points if name == "before" else piece.goal(piece.points)
        both = mm.boolean(meshes[name], to_mesh(points, piece.faces), mm.BooleanOperation.Intersection)
        return both.mesh.volume() if both.valid() else np.inf

    jobs = [(name, piece) for name in COLOURS for piece in plan.pieces]
    with ThreadPoolExecutor(3) as pool:
        volumes = list(pool.map(shared, jobs))
    old, new = sum(volumes[: len(plan.pieces)]), sum(volumes[len(plan.pieces):])
    expect(new - old < 200, f"air inside bone: {old:.0f} mm3 before, {new:.0f} mm3 after")  # thin bones of the nose
    volumes = [size[n]["volume"] for n in ("before", "less", "after", "more")]
    expect(sorted(volumes) in (volumes, volumes[::-1]), "the change grows when the tissue settles back less")
    return failures


# ---------------------------------------------------------------- pictures

def side(plot, ct, axes, plan, x, mask=None):
    """CT from the side at x with a grid in mm, and what the plan holds."""
    _, y, z = axes
    i = np.abs(axes[0] - x).argmin()
    extent = (y[0], y[-1], z[0], z[-1])
    plot.imshow(ct[i].T, cmap="gray", vmin=-1000, vmax=1200, origin="lower", extent=extent)
    if mask is not None:
        plot.contour(y, z, mask[i].T, [0.5], colors="#27d3f5", linewidths=1)
    if plan:
        plot.plot(*zip(*plan.roof), color="#ff5a5a", linewidth=1)
        plot.plot(*plan.throat[1:], "+", color="#ffd21f", markersize=10)
        plot.axvline(plan.palate_end, color="#ffd21f", linewidth=0.6)
        for name, height in plan.heights.items():
            plot.axhline(height, color="#ffd21f", linewidth=0.6)
            plot.text(y[-1] - 1, height + 0.5, name, color="#ffd21f", fontsize=8, ha="right")
    plot.set(xticks=range(-130, 20, 10), yticks=range(-120, 35, 10), title=f"x = {x:g}")
    plot.set(xlim=extent[:2], ylim=extent[2:])
    plot.grid(color="white", alpha=0.18, linewidth=0.5)
    plot.tick_params(labelsize=7)


def look(ct, axes, plan, middle, path):
    """look.png: the CT at the middle of the face and 8 mm beside it, where the ethmoid cells lie."""
    figure, plots = plt.subplots(1, 3, figsize=(21, 7.2), dpi=100)
    for plot, x in zip(plots, (middle, middle - 8, middle + 8)):
        side(plot, ct, axes, plan, x)
    figure.tight_layout()
    figure.savefig(path)
    plt.close(figure)


def overlay(ct, axes, mask, plan, rows, mesh, path):
    """Outline of the airway on the CT from the side, and of channel and pockets on slices from below."""
    x, y, z = axes
    figure, plots = plt.subplots(1, 5, figsize=(25, 5.6), dpi=100, width_ratios=(1.35, 1, 1, 1, 1))
    side(plots[0], ct, axes, plan, plan.middle, mask)
    air, (gx, gy, gz) = inside(mesh, plan)
    main = channel(air, gx, plan.middle)
    middles = [(a + b) / 2 for a, b in plan.parts.values()]
    for plot, height in zip(plots[1:], (*middles, numbers(rows, plan)["height"])):
        plot.imshow(ct[..., np.abs(z - height).argmin()].T, cmap="gray", vmin=-1000, vmax=600, origin="lower",
                    extent=(x[0], x[-1], y[0], y[-1]))
        k = np.abs(gz - height).argmin()
        for part, colour in ((air, "#ff9f1c"), (main, "#27d3f5")):
            if part[..., k].any():
                plot.contour(gx, gy, part[..., k].T, [0.5], colors=colour, linewidths=1)
        plot.set(xlim=(gx[0], gx[-1]), ylim=(gy[-1] + 6, gy[0] - 6), title=f"height {height:.0f}")
    plots[-1].set_title(plots[-1].get_title() + ", narrowest")
    figure.tight_layout()
    figure.savefig(path)
    plt.close(figure)


def halved(mesh, rows, bones, plan):
    """View from the left into the skull, which is cut in half at the middle of the face, with the whole airway."""
    pv.OFF_SCREEN = True
    plot = pv.Plotter(window_size=(1500, 1500), border=False)
    plot.set_background("white")
    look = {"smooth_shading": True, "ambient": 0.25, "diffuse": 0.78}
    section = {"color": tuple(np.array(pv.Color(BONE).float_rgb) * 0.72), "ambient": 1.0, "diffuse": 0.0}

    def solid(points, faces):
        return pv.PolyData(np.asarray(points, np.float32), np.c_[np.full(len(faces), 3), faces])

    for bone in bones:  # the inside of the surface in one flat color looks like cut bone
        half = solid(*bone).clip("x", origin=(plan.middle, 0, 0))
        if half.n_cells:
            plot.add_mesh(half, color=BONE, backface_params=section, **look)
    air = solid(mn.getNumpyVerts(mesh), mn.getNumpyFaces(mesh.topology)).compute_normals(cell_normals=False)
    lower = air.clip("z", origin=(0, 0, plan.top))
    for nose in (air.clip("-z", origin=(0, 0, plan.top)), lower.clip("y", origin=(0, plan.palate_end - 20, 0))):
        if nose.n_cells:
            plot.add_mesh(nose, color=NOSE, **look)
    grid, (x, y, z) = inside(mesh, plan)
    grid &= z < plan.top

    def smooth(mask):
        points, faces, _, _ = marching_cubes(np.pad(ndi.gaussian_filter(mask.astype(float), 0.8), 1), 0.5)
        return solid((points - 1) * STEP + (x[0], y[0], z[0]), faces).smooth_taubin(n_iter=20, pass_band=0.1)

    main = channel(grid, x, plan.middle)
    pockets = grid & ~ndi.binary_dilation(main)
    if ndi.gaussian_filter(pockets.astype(float), 0.8).max() > 0.5:
        plot.add_mesh(smooth(pockets), color=NOSE, opacity=0.35, **look)
    throat, rows = smooth(main), np.asarray(rows)
    throat["area"] = np.interp(throat.points[:, 2], rows[:, 0], rows[:, 1])
    plot.add_mesh(throat, scalars="area", cmap=AREA, clim=(0, FULL), show_scalar_bar=False, smooth_shading=True,
                  ambient=0.45, diffuse=0.6)
    plot.camera.position, plot.camera.focal_point, plot.camera.up = (1000, *FOCUS), (0, *FOCUS), (0, 0, 1)
    plot.camera.parallel_projection, plot.camera.parallel_scale = True, HALF
    plot.enable_anti_aliasing("ssaa")
    image = plot.screenshot(return_img=True)
    plot.close()
    return image


def picture(rows, meshes, plan, path):
    """airway.png: the halved skull with the airway, the numbers, and the scale of the colors."""
    count = len(meshes)
    figure = plt.figure(figsize=(6 * count, 7.3), dpi=200)
    y, z = FOCUS
    beside = plan.throat[1] + 17
    for i, (name, mesh) in enumerate(meshes.items()):
        plot = figure.add_axes(((0.005 + i) / count, 0.165, 0.98 / count, 0.78))
        bones = [(p.points if name == "before" else p.goal(p.points), p.faces) for p in plan.pieces]
        plot.imshow(halved(mesh, rows[name], bones, plan), extent=(y - HALF, y + HALF, z - HALF, z + HALF))
        n = numbers(rows[name], plan)
        plot.set(xlim=(y - HALF, y + HALF), ylim=(z - HALF, z + HALF))
        if count > 1:
            plot.set_title("Before" if name == "before" else "After (estimate)", size=15)
        plot.axis("off")
        plot.text(beside, plan.heights["tongue"], f"Volume\n{n['volume']:.1f} cm³", fontsize=12.5, color="#222222",
                  va="center")
        plot.annotate(f"Narrowest\n{n['area']:.0f} mm²", (beside - 11, n["height"]), (beside, n["height"]), va="center",
                      fontsize=12.5, color="#222222", arrowprops={"arrowstyle": "-", "linewidth": 1.2})
    bar = figure.add_axes((0.14, 0.085, 0.72, 0.03) if count > 1 else (0.05, 0.085, 0.88, 0.03))
    bar.imshow(np.linspace(0, 1, 800)[None], cmap=AREA, extent=(0, FULL, 0, 1), aspect="auto")
    bar.set(yticks=[], xticks=[0, RISKY, SAFE, HEALTHY, WIDE, WIDEST],
            xticklabels=["0", RISKY, SAFE, f"{HEALTHY}\nhealthy average", WIDE, f"{WIDEST} mm²"])
    bar.tick_params(colors="#222222", length=4, labelsize=10)
    bar.spines[:].set_color("#b9bec5")
    for low, high, text in ((0, RISKY, "high"), (RISKY, SAFE, "medium"),
                            (SAFE, FULL, "low risk of severe sleep apnea")):
        bar.text((low + high) / 2, 1.25, text, ha="center", va="bottom", fontsize=10, color=INK)
        if low:
            bar.plot((low, low), (0, 1.9), color=INK, linewidth=1, clip_on=False)
    bar.set(xlim=(0, FULL), ylim=(0, 1))
    figure.savefig(path)
    plt.close(figure)


def levels(rows, meshes, plan, path):
    """Cross-sections in each part of the throat, seen from below with the face at the top, and the narrowest."""
    figure, plots = plt.subplots(1, 3, figsize=(9, 2.9), dpi=200)
    air = {name: inside(mesh, plan) for name, mesh in meshes.items()}
    (a, b), (c, d) = plan.parts["palate"], plan.parts["tongue"]
    front, back = plan.throat[1] - 24, plan.throat[1] + 11
    places = (((a + b) / 2, "Behind the soft palate"), ((c + d) / 2, "Behind the tongue"),
              (numbers(rows["before"], plan)["height"], "Narrowest place before"))
    for plot, (height, title) in zip(plots, places):
        for name, (grid, (x, y, z)) in reversed(air.items()):
            k = np.abs(z - height).argmin()
            main = channel(grid[..., k: k + 1], x, plan.middle)[..., 0]
            area = main.sum() * STEP**2
            for part, fill, line in ((grid[..., k] & ~main, "#e6e8eb", 0.8), (main, AREA(area / FULL), 1.8)):
                smooth = ndi.gaussian_filter(part.astype(float), 1).T
                if smooth.max() > 0.5:
                    plot.contourf(x, y, smooth, [0.5, 2], colors=[fill])
                    plot.contour(x, y, smooth, [0.5], colors=COLOURS[name], linewidths=line)
            plot.text(plan.middle, front - (2 if name == "after" else -1.5), f"{name.capitalize()} {area:.0f} mm²",
                      ha="center", color=COLOURS[name], fontsize=10)
        plot.set(xlim=(plan.middle - 30, plan.middle + 30), ylim=(back, front - 5), aspect="equal", title=title)
        plot.axis("off")  # the patient's left is on the right
        plot.plot(plan.middle + np.array((18, 28)), (back - 2, back - 2), color=INK, linewidth=1.5)
        plot.text(plan.middle + 23, back - 3, "10 mm", ha="center", va="bottom", color=INK, fontsize=9)
    figure.tight_layout(pad=0.3)
    figure.savefig(path)
    plt.close(figure)


def heights(rows, plan, path):
    """Area at every height, with the range of the estimate and the colors of the scale."""
    figure, plot = plt.subplots(figsize=(5.6, 5.2), dpi=200)
    rows = {name: np.array([v for v in r if plan.bottom < v[0] < plan.top]) for name, r in rows.items()}
    z, end = rows["before"][:, 0], 1.15 * max(r[:, 1].max() for r in rows.values())
    if "after" in rows:
        plot.fill_betweenx(z, rows["less"][:, 1], rows["more"][:, 1], color=COLOURS["after"], alpha=0.1, linewidth=0,
                           label="Range of the estimate")
    for name in [n for n in COLOURS if n in rows]:
        plot.plot(rows[name][:, 1], z, color=COLOURS[name], linewidth=2, label=name.capitalize())
        narrow = rows[name][rows[name][:, 1].argmin()]
        plot.plot(narrow[1], narrow[0], "o", color=COLOURS[name], markersize=8, markeredgecolor="white",
                  markeredgewidth=1.5)
    for name, (high, low) in plan.parts.items():
        plot.text(end, (high + low) / 2, name, rotation=90, ha="right", va="center", color=INK, fontsize=10)
        if low > plan.bottom:
            plot.axhline(low, color="#d5d8dc", linewidth=0.8, zorder=0)
    for value, text in ((RISKY, "high risk below"), (SAFE, "low risk above")):
        plot.axvline(value, color=INK, linewidth=1.2, linestyle=(0, (5, 3)), zorder=1)
        plot.text(value - 5, plan.top - 1, f"{value}: {text}", rotation=90, ha="right", va="top", color=INK, fontsize=8)
    plot.imshow(np.linspace(0, end / FULL, 800)[None], cmap=AREA, vmin=0, vmax=1, aspect="auto", zorder=3,
                extent=(0, end, plan.bottom - 2.4, plan.bottom - 0.6))
    plot.set(xlim=(0, end), ylim=(plan.bottom - 2.4, plan.top), yticks=[],
             xlabel="Area of the breathing channel in mm²")
    if len(rows) > 1:
        figure.legend(loc="upper center", ncols=3, frameon=False, fontsize=9)
    plot.spines[:].set_visible(False)
    plot.tick_params(colors=INK, length=0)
    figure.tight_layout(pad=0.4, rect=(0, 0, 1, 0.94))
    figure.savefig(path)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("job", choices=("look", "run"))
    parser.add_argument("--ct", required=True, help="NIfTI from `segctl scan export`")
    parser.add_argument("--workspace", default=".maskwork")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="folder for the files")
    args = parser.parse_args()
    if args.job == "run" and not args.plan:
        parser.error("run needs --plan")
    plan = read_plan(args.plan) if args.plan else None
    args.out.mkdir(parents=True, exist_ok=True)
    middle = plan.middle if plan else 0
    ct, labels, axes, to_head = scan(args, middle, plan.throat if plan else (0, -18, -55))
    print(f"the scan shows the throat down to height {axes[2][0]:.0f}")
    if args.job == "look":
        look(ct, axes, plan, middle, args.out / "look.png")
        return
    if axes[2][0] > plan.bottom:
        sys.exit(f"the scan ends above the lowest height of the plan, {plan.bottom}")
    moves = load_pieces(plan, to_head)
    mask = find_airway(ct, labels, axes, plan)
    points, faces = surface(ct, mask, axes)
    write(args.out / "before.stl", points, faces, SOFT_ERROR)
    meshes = {"before": mm.loadMesh(str(args.out / "before.stl"))}
    rows = {"before": profile(meshes["before"], plan).tolist()}
    overlay(ct, axes, mask, plan, rows["before"], meshes["before"], args.out / "overlay.png")
    if moves:
        block = tissue(ct, labels, axes, plan)
        for name, settle in SETTLE.items():
            goal = follow(points, solve(*block, settle), axes, plan)
            if name == "after":
                write(args.out / "after.stl", goal, faces, SOFT_ERROR)
                meshes[name] = mm.loadMesh(str(args.out / "after.stl"))
            rows[name] = profile(meshes.get(name, to_mesh(goal, faces)), plan).tolist()
    found = {name: {"sizes": numbers(r, plan), "levels": r} for name, r in rows.items()}
    (args.out / "airway.json").write_text(json.dumps(found))
    picture(rows, meshes, plan, args.out / "airway.png")
    levels(rows, meshes, plan, args.out / "levels.png")
    heights(rows, plan, args.out / "heights.png")
    if failures := check(rows, meshes, plan):
        sys.exit(f"{failures} checks failed")


if __name__ == "__main__":
    main()
