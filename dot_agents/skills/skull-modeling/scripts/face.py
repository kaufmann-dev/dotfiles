# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib", "meshlib==3.2.0.75", "nibabel", "numba", "numpy", "pyvista", "scikit-image", "scipy"]
# ///
"""Face from a CT, and an estimate of it after a jaw surgery with implants.

    uv run face.py look --ct ct.nii.gz --workspace .maskwork --out face --plan plan.json   # to write "profile"
    uv run face.py run  --ct ct.nii.gz --workspace .maskwork --out face --plan plan.json

look writes profile.png: the skin line in the middle of the face with a grid in mm, and the landmarks of the plan. run
writes before.stl, after.stl, face.png (before and after), ways.png (how far the skin moves), cuts.png and face.json.
Skin, fat and muscle are an elastic block around the bones. Moved bones pull it along; it slides over teeth and implants
and is loose along the cuts. SETTLE is set by what happened to real patients, see PATIENTS. face.json holds the way of
each landmark forwards, to the patient's right, and up, also for tissue that follows less ("less") or more ("more"), and
without the implants ("jaws"). What the plan holds is in references/face.md. Exits with an error if a check fails.
"""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from itertools import permutations
from multiprocessing import get_context
from pathlib import Path
from types import SimpleNamespace

import matplotlib
import meshlib.mrmeshnumpy as mn
import meshlib.mrmeshpy as mm
import numba
import numpy as np
import pyvista as pv
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

from skull_mesh import crossing, head, move, shells, to_mesh, write
from tissue import COARSE, FINE, Scan, carried, check_place, load_pieces, solve, spine, touched

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

LOWER_TEETH, UPPER_TEETH = TEETH = (2, 7)  # labels of segctl
LOW, HIGH = (-98, -138, -98), (98, 34, 74)  # corners of the block in mm, for an adult head; multiples of 2
END = 1.5  # mm above the slanted lower end of the scan where the model of the face ends
AIR = -300  # Hounsfield units; everything below is air
OPENING = 4  # radius in mm of a ball that does not fit into nostrils and ears; they are closed 3 mm behind it
NECK = 40  # mm of neck added below the scan, so that its end does not hold the chin
NODE = COARSE * FINE

# How far from the bone in mm the tissue still follows it. "after" matches PATIENTS on one skull after a large
# advancement, "less" and "more" are about one standard deviation of the chin and the lips away.
SETTLE = {"after": 32.0, "less": 15.0, "more": 1000.0}
FAT, MUSCLE, SKIN = 1, 5, 30  # stiffness; only the ratio counts
SPRINGY = 0.45  # Poisson's ratio: soft tissue keeps its volume almost completely
LOOSE = 6  # mm on both sides of a bone cut where the tissue is lifted off the bone
KEEP = 0.6  # share of its distance to the bone that tissue keeps at least; an elastic block could be pressed flat
ROUNDS = 6  # how often tissue that ended up too close to a bone or an implant is pushed out again

# Landmarks in the middle of the face: is it the foremost point between its two heights in the plan?
LANDMARKS = {"nose_tip": True, "below_nose": None, "upper_lip_fold": False, "upper_lip": True, "lower_lip": True,
             "chin_fold": False, "chin": True}
ON_UPPER_JAW = ("nose_tip", "below_nose", "upper_lip_fold", "upper_lip")  # the others follow the lower jaw
# Share of the way of the bone that the skin moved forwards in patients: lowest and highest average of the studies.
# pubmed 17577498: 31 patients, upper jaw 8.8 and lower jaw 11.2 mm forwards; pubmed 3336648; pubmed 265348;
# Bral, Olate and others, "Soft-to-Hard Tissue Ratios in Profile View", 158 patients
PATIENTS = {"nose_tip": (0.29, 0.29), "below_nose": (0.51, 0.57), "upper_lip_fold": (0.88, 0.97),
            "upper_lip": (0.82, 0.96), "lower_lip": (0.68, 0.89), "chin_fold": (1.03, 1.03), "chin": (0.92, 0.96)}
NEAR = 0.12  # how far the model may lie outside of that
COMPARED = 4  # mm; for smaller ways forwards, or backwards, the shares mean little and are not checked
SOFT_ERROR = 0.04  # mm, surface error allowed when removing triangles

CLAY, INK, OLD, NEW, HARD, IMPLANT = "#d8c7b8", "#5f6670", "#8d959f", "#1d232b", "#e3d8c3", "#17877a"
WAY = matplotlib.colors.LinearSegmentedColormap.from_list(
    "way", ["#ece4da", "#9cc3dc", "#3b82b8", "#1c4a80", "#0c1f42"])
VIEWS = {"From the front": (0, 0), "Half turned": (45, 4), "Other side": (-45, 4), "From the side": (90, 0)}
CENTRE, HALF = (0, -50, -12), 91  # of the pictures, mm


# ---------------------------------------------------------------- plan and scan

def read_plan(path):
    plan = SimpleNamespace(**json.loads(path.read_text()))
    if missing := {"middle", "throat", "pieces"} - vars(plan).keys():
        raise SystemExit(f"the plan lacks {', '.join(sorted(missing))}")
    plan.pieces = [SimpleNamespace(**piece) for piece in plan.pieces]
    plan.implants, plan.profile = vars(plan).get("implants", []), vars(plan).get("profile", {})
    if unknown := set(plan.profile) - set(LANDMARKS):
        raise SystemExit(f"unknown landmarks in the plan: {', '.join(sorted(unknown))}")
    return plan


def load(args, plan, to_head):
    """CT and labels on the fine grid, the axes, and for every column the index where the shown part begins."""
    both = Scan(args.ct, args.workspace, args.branch, to_head)
    height = np.arange(0, HIGH[2] + FINE / 2, FINE)
    column = np.stack([np.full(len(height), plan.middle), np.full(len(height), -60.0), height], 1)
    seen = np.isfinite(both.ct(column))
    if not seen[0]:
        raise SystemExit("the scan does not show the face. Is this the CT of this workspace?")
    top = height[-1] if seen.all() else height[seen.argmin() - 1]
    axes = [np.arange(a, b + FINE / 2, FINE) for a, b in zip(LOW, (*HIGH[:2], top // 2 * 2))]
    ct, labels = both.block(axes)
    unseen = np.isnan(ct)
    first = np.where(unseen.all(2), 0, (~unseen).argmax(2))
    x, y = np.meshgrid(*axes[:2], indexing="ij")
    middle = (np.abs(x) < 60) & (np.abs(y + 50) < 60)
    plane = np.linalg.lstsq(np.stack([x, y, np.ones_like(x)], -1)[middle], first[middle], rcond=None)[0]
    end = np.stack([x, y, np.ones_like(x)], -1) @ plane + END / FINE
    ct = np.where(unseen, np.take_along_axis(ct, np.maximum(first[..., None], np.arange(ct.shape[2])), 2), ct)
    return np.nan_to_num(ct, nan=-1000), labels, axes, end


# ---------------------------------------------------------------- the face in the CT

def find_skin(ct):
    """Mask of the head, and of the air outside of it without the inside of nose and ears."""
    solid, _ = ndi.label(ct > AIR)
    solid = solid == np.bincount(solid[solid > 0]).argmax()
    rough = solid[::2, ::2, ::2]
    wide, _ = ndi.label(ndi.distance_transform_edt(~rough) * 2 * FINE > OPENING)
    outside = ndi.distance_transform_edt(wide != wide[rough.shape[0] // 2, 2, rough.shape[2] // 2]) * 2 * FINE
    outside = outside < OPENING + 3
    for axis in range(3):
        outside = outside.repeat(2, axis)
    return solid, outside[tuple(slice(n) for n in ct.shape)] & ~solid


def surface(ct, solid, outside, end):
    """Closed smooth surface of the head, cut flat where the scan ends."""
    field = np.where(outside & ~ndi.binary_dilation(solid, iterations=2), -1000, ct.clip(-1000, 200))
    field[~outside & ~solid] = 200
    field[np.arange(ct.shape[2])[None, None] < end[..., None]] = -1000
    field = np.pad(ndi.gaussian_filter(field.astype(np.float32), 1.3), 1, constant_values=-1000)
    points, faces, _, _ = marching_cubes(field, AIR)
    points = (points - 1) * FINE + LOW
    shell, volumes = shells(points, faces)
    largest = np.abs(volumes).argmax()
    used, faces = np.unique(faces[shell == largest], return_inverse=True)
    faces = faces.reshape(-1, 3)
    return points[used], faces if volumes[largest] > 0 else faces[:, ::-1]


# ---------------------------------------------------------------- the model

def solids(meshes, axes):
    """Distance in mm to the next of these bodies on a grid of 1 mm that starts at LOW; negative inside."""
    size = np.array([len(a) // 2 + 1 for a in axes])
    field = np.full(size, 50.0, np.float32)
    for mesh in meshes:
        points = mn.getNumpyVerts(mesh)
        first = np.clip(np.floor(points.min(0) - LOW).astype(int) - 12, 0, size - 1)
        last = np.clip(np.ceil(points.max(0) - LOW).astype(int) + 12, first + 1, size)
        p = mm.MeshToDistanceVolumeParams()
        p.vol.origin, p.vol.voxelSize = mm.Vector3f(*map(float, first + LOW - 0.5)), mm.Vector3f(1, 1, 1)
        p.vol.dimensions = mm.Vector3i(*map(int, last - first))
        found = np.asarray(mn.getNumpy3Darray(mm.meshToDistanceVolume(mm.MeshPart(mesh), p)), np.float32)
        place = tuple(slice(a, b) for a, b in zip(first, last))
        field[place] = np.minimum(field[place], found)
    return field


def read(field, points):
    """Value of a 1 mm grid at any points."""
    at = (points - LOW).reshape(-1, 3).T
    return ndi.map_coordinates(field, at, order=1, mode="nearest").reshape(points.shape[:-1])


def unit(vectors):
    return vectors / (np.linalg.norm(vectors, axis=-1, keepdims=True) + 1e-6)


def cubes(values):
    """Mean of a fine grid in every cube of the coarse one."""
    n = [(s - 1) // COARSE for s in values.shape]
    values = values[tuple(slice(k * COARSE) for k in n)]
    return values.reshape(*(v for k in n for v in (k, COARSE))).mean((1, 3, 5), dtype=np.float32)


def prepare(ct, labels, axes, solid, outside, plan):
    """Everything about the tissue model that does not depend on the implants."""
    half = (slice(None, None, 2),) * 3
    bone, neck = np.isin(labels, [n for piece in plan.pieces for n in piece.labels]), spine(ct, labels, axes, plan)
    nodes = np.stack(np.meshgrid(*(a[::COARSE] for a in axes), indexing="ij"), -1)
    away, nearest = ndi.distance_transform_edt(~bone[half], return_indices=True)
    inside = ndi.distance_transform_edt(bone[half])
    even = ndi.gaussian_filter((away - inside).astype(np.float32), 2)
    normal = unit(np.stack(np.gradient(even), -1)[half])
    label = labels[half][tuple(nearest)][half]
    to_teeth = ndi.distance_transform_edt(~np.isin(labels[half], TEETH))[half]
    held, stays = touched(bone), touched(neck)
    target, owner = carried(nodes, held, label, plan.pieces)
    target[stays], owner[stays] = 0, -1
    top = held & ~stays & (inside[half] < 3.1)  # nodes at the surface of the bone
    teeth = top & (to_teeth < 5)
    loose = np.zeros(held.shape, bool)
    for i, j in permutations(range(len(plan.pieces)), 2):  # pieces that share a label were cut apart
        here, there = top & (owner == i), top & (owner == j)
        if set(plan.pieces[i].labels) & set(plan.pieces[j].labels) and here.any() and there.any():
            loose[here] |= cKDTree(nodes[there]).query(nodes[here], workers=4)[0] < LOOSE
    flesh = solid & ~bone & ~ndi.binary_dilation(neck)
    part = cubes(flesh)
    density = cubes(np.where(flesh, ndi.gaussian_filter(ct.clip(-200, 200), 1), 0)) / np.maximum(part, 0.01)
    under = ndi.distance_transform_edt(~outside[half]).astype(np.float32)  # depth below the skin
    under = under[tuple(slice(2 * n) for n in part.shape)].reshape(
        *(v for n in part.shape for v in (n, 2))).mean((1, 3, 5))
    soft = part**2 * np.interp(density, (-90, -60, 0, 30), (FAT, FAT, 0.8 * MUSCLE, MUSCLE))
    skin = part**2 * np.clip((3.2 - under) / 1.5, 0, 1)
    x, y, z = (a[: COARSE * n: COARSE] for a, n in zip(axes, part.shape))
    brain = (under > 15) & (y > -45)[None, :, None] & (z > 10)
    soft[(part < 0.05) | brain] = 0
    skin[(part < 0.05) | brain] = 0
    return {"nodes": nodes, "normal": normal, "held": (held | stays), "neck": stays, "target": target, "top": top,
            "teeth": teeth, "loose": loose & ~teeth, "rest": away[half] * 2 * FINE, "soft": soft.astype(np.float32),
            "stiff": (soft * (1 - skin) + skin * SKIN).astype(np.float32)}


def settled(model, bones, implants, settle, threads=2):
    """Displacement of all nodes of the model."""
    numba.set_num_threads(threads)
    nodes, normal, target = model["nodes"], model["normal"], model["target"].copy()
    slide, loose, top = model["teeth"].copy(), model["loose"], model["top"]
    push = np.zeros(top.shape)
    hard = bones if implants is None else np.minimum(bones, implants)
    if implants is not None:
        at, way, furthest = (nodes + target)[top], normal[top], np.zeros(top.sum())
        for t in np.arange(-3, 16, 0.25):
            furthest[read(implants, at + way * t) < 0] = t + 0.25
        push[top] = np.maximum(furthest, 0)
        weight = ndi.gaussian_filter(top.astype(float), 1.2)
        push = np.where(top, ndi.gaussian_filter(push, 1.2) / np.maximum(weight, 1e-3), 0)
        target += push[..., None] * normal
        slide |= push > 0.3
        loose = loose & (push <= 0.3)
    held = model["held"] & ~slide & ~loose
    more = int(NECK / NODE)

    def longer(values, neck=False):
        """The same with the neck below the scan."""
        first = values[:, :, :1] if neck else np.zeros_like(values[:, :, :1])
        return np.concatenate([first.repeat(more, 2), values], 2)

    stiff, soft = longer(model["stiff"], True), longer(model["soft"], True)
    held, slide, target, normal = longer(held), longer(slide), longer(target), longer(normal)
    held[:, :, :more] |= model["neck"][:, :, :1]
    for edge in (np.s_[:, -1], np.s_[:, :, 0], np.s_[:, :, -1]):  # back, lower end of the neck, forehead
        held[edge], target[edge], slide[edge] = True, 0, False
    below = nodes[:, :, :1] + np.arange(-more, 0)[None, None, :, None] * np.array((0, 0, NODE))
    nodes = np.concatenate([below, nodes], 2)
    flesh = ndi.maximum_filter(np.pad(stiff > 0.3, ((0, 1),) * 3).view(np.uint8), 2) > 0
    open_ = flesh & ~held & ~slide & (nodes[..., 2] >= LOW[2])
    least = KEEP * longer(model["rest"])
    even = ndi.gaussian_filter(hard, 1.5)
    out = [np.gradient(even, axis=i) for i in range(3)]
    u = np.zeros((*held.shape, 3), np.float32)
    for _ in range(ROUNDS):
        u = solve(stiff, held, target, settle, SPRINGY, soft, slide, normal, u, 1e-4)
        depth = read(hard, nodes + u) - least
        hit = open_ & (depth < -0.25)
        if not hit.any():
            break
        way = unit(np.stack([read(g, (nodes + u)[hit]) for g in out], -1))
        normal[hit], target[hit] = way, u[hit] - way * depth[hit][:, None]
        slide |= hit
    u = solve(stiff, held, target, settle, SPRINGY, soft, slide, normal, u, 1e-6)
    # every node takes the average of the flesh around it, so that the grid does not show
    weight = ndi.gaussian_filter(flesh.astype(np.float32), 1)
    u = np.stack([ndi.gaussian_filter(u[..., i] * flesh, 1) / np.maximum(weight, 1e-3) for i in range(3)], -1)
    return u


def follow(points, u):
    """The same points after the surgery."""
    at = ((points - LOW + (0, 0, NECK)) / NODE).T
    return points + np.stack([ndi.map_coordinates(u[..., i], at, order=3, mode="nearest") for i in range(3)], 1)


# ---------------------------------------------------------------- measuring

def landmarks(points, plan):
    """Number of the skin point at each landmark, found on the middle line of the face before the surgery."""
    line = np.flatnonzero((np.abs(points[:, 0] - plan.middle) < 0.6) & (points[:, 1] < -60))
    y, z = points[line, 1], points[line, 2]
    found = {}
    for name, (low, high) in plan.profile.items():
        heights = np.arange(min(low, high) - 3, max(low, high) + 3.1, 0.5)
        if not all((np.abs(z - h) < 0.5).any() for h in heights):
            raise SystemExit(f"{name}: no skin at these heights in the middle of the face")
        front = ndi.gaussian_filter1d(np.array([y[np.abs(z - h) < 0.5].min() for h in heights]), 1)[6:-6]
        heights = heights[6:-6]
        if LANDMARKS[name] is None:  # the corner between nose and lip: furthest from the straight line between both
            a, b = np.array((front[-1], heights[-1])), np.array((front[0], heights[0]))
            p = np.stack([front, heights], 1) - a
            i = np.abs(p[:, 0] * (b - a)[1] - p[:, 1] * (b - a)[0]).argmax()
        else:
            i = (front.argmin if LANDMARKS[name] else front.argmax)()
        goal = np.array((plan.middle, front[i], heights[i]))
        found[name] = int(line[np.linalg.norm(points[line] - goal, axis=1).argmin()])
    if {"nose_tip", "below_nose"} <= found.keys():
        tip, base = points[found["nose_tip"]], points[found["below_nose"]]
        nose = (points[:, 2] > base[2]) & (points[:, 2] < tip[2]) & (np.abs(points[:, 0] - plan.middle) < 24)
        nose = np.flatnonzero(nose & (points[:, 1] < base[1] + 6))
        found |= {"wing_left": int(nose[points[nose, 0].argmax()]), "wing_right": int(nose[points[nose, 0].argmin()])}
    return found


def numbers(points, after, marks):
    """Way of every landmark in mm: forwards, to the patient's right, and up; and how much wider the nose gets."""
    way = {n: after[i] - points[i] for n, i in marks.items()}
    found = {n: [round(float(v), 2) for v in (-w[1], -w[0], w[2])] for n, w in way.items()}
    if "wing_left" in way:
        found["nose_width"] = round(float(way["wing_left"][0] - way["wing_right"][0]), 2)
    return found


def pulled(points, marks, plan):
    """How far forwards the closest moved piece of its jaw goes at every landmark; 0 if that jaw stays."""
    found = {}
    for name in marks.keys() & PATIENTS.keys():
        teeth = UPPER_TEETH if name in ON_UPPER_JAW else LOWER_TEETH
        pieces = [piece for piece in plan.pieces if piece.moves and teeth in piece.labels]
        near = [cKDTree(piece.points).query(points[marks[name]]) for piece in pieces]
        piece, (_, i) = min(zip(pieces, near), key=lambda pair: pair[1][0], default=(None, (0, 0)))
        found[name] = float((piece.points[i] - piece.goal(piece.points[i: i + 1])[0])[1]) if piece else 0.0
    return found


def check(points, results, marks, bone, old, hard, thick, out):
    failures = 0

    def expect(ok, text):
        nonlocal failures
        failures += not ok
        print(("ok    " if ok else "FAIL  ") + text)

    for name in ("before", "after"):
        mesh = mm.loadMesh(str(out / f"{name}.stl"))
        count = len(shells(mn.getNumpyVerts(mesh), mn.getNumpyFaces(mesh.topology))[1])
        holes, crossed = mesh.topology.findHoleRepresentiveEdges().size(), int(crossing(mesh).sum())
        expect(count == 1 and holes == 0 and crossed == 0,
               f"{name}: {count} piece, {holes} holes, {crossed} crossing faces")
    way = {n: numbers(points, p, marks) for n, p in results.items()}
    alone = way.get("jaws", way["after"])  # without implants, like the patients
    apart = max(bone.values(), default=0) - min(bone.values(), default=0) > 2
    for name in (n for n in LANDMARKS if n in marks):
        after, less, more = (way[n][name][0] for n in ("after", "less", "more"))
        text = f"{name}: {after:.1f} mm forwards ({less:.1f} to {more:.1f})"
        if apart and name.endswith("lip"):
            print(f"      {text}; too little, because the lips stick together in this model")
            continue
        if bone[name] < COMPARED:
            print("      " + text)
            continue
        (low, high), share = PATIENTS[name], alone[name][0] / bone[name]
        expect(low - NEAR < share < high + NEAR,
               f"{text}, follows the bone by {share:.0%}, in patients {low:.0%} to {high:.0%}")
    if "nose_width" in way["after"]:
        print(f"      nose {way['after']['nose_width']:.1f} mm wider; in patients 2 to 4 after a large advancement")
    top = points[:, 2].max()
    face = (points[:, 1] < 0) & (points[:, 2] > LOW[2] + 12) & (points[:, 2] < top - 2)  # not the cut ends
    cover, natural = read(hard, results["after"][face]), read(old, points[face])
    pressed = cover[cover < 0.7 * natural]
    left = f"; where it gets much thinner, at least {pressed.min():.1f} mm are left" if len(pressed) else ""
    expect(not (pressed <= 1.5).any(),
           f"soft tissue: thinnest {natural.min():.1f} mm before, {cover.min():.1f} mm after{left}")
    if thick:
        rest = results.get("jaws", points)
        added = np.linalg.norm(results["after"] - rest, axis=1).max()
        expect(0.3 < added / thick < 1, f"implants up to {thick:.1f} mm thick move the skin by up to {added:.1f} mm")
    return failures


# ---------------------------------------------------------------- pictures

def shot(mesh, azimuth, elevation, **look):
    """Picture without perspective; azimuth 0 is the front, 90 the left side of the patient."""
    pv.OFF_SCREEN = True
    plot = pv.Plotter(window_size=(1200, 1200), border=False)
    plot.set_background("white")
    plot.add_mesh(mesh, **({"smooth_shading": True, "ambient": 0.22, "diffuse": 0.8, "specular": 0.05} | look))
    a, e = np.radians((azimuth, elevation))
    away = np.array((np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)))
    plot.camera.position, plot.camera.focal_point = np.array(CENTRE) + away * 1000, CENTRE
    plot.camera.up, plot.camera.parallel_projection, plot.camera.parallel_scale = (0, 0, 1), True, HALF
    plot.enable_anti_aliasing("ssaa")
    image = plot.screenshot(return_img=True)
    plot.close()
    return image


def skin_mesh(points, faces):
    return pv.PolyData(points.astype(np.float32), np.c_[np.full(len(faces), 3), faces])


def picture(points, results, faces, path):
    """Before above, after below."""
    rows = [("Before", points), ("After, estimated", results["after"])]
    figure, plots = plt.subplots(2, len(VIEWS), figsize=(4 * len(VIEWS), 8.3), dpi=150)
    for row, (name, skin) in zip(plots, rows):
        for plot, (title, view) in zip(row, VIEWS.items()):
            plot.imshow(shot(skin_mesh(skin, faces), *view, color=CLAY)[60:1140])
            plot.axis("off")
            if name == "Before":
                plot.set_title(title, fontsize=12, color=INK)
        row[0].text(-0.02, 0.5, name, transform=row[0].transAxes, rotation=90, va="center", ha="right", fontsize=15,
                    color="#222222")
    figure.subplots_adjust(left=0.03, right=1, top=0.96, bottom=0, wspace=0.04, hspace=0.01)
    figure.savefig(path)
    plt.close(figure)


def ways(points, after, faces, path):
    """The face after the surgery, colored by how many mm the skin moved."""
    mesh = skin_mesh(after, faces)
    mesh["mm"] = np.linalg.norm(after - points, axis=1)
    front = points[:, 1] < 0
    furthest = max(2, int(np.ceil(mesh["mm"][front].max() / 2) * 2))
    figure = plt.figure(figsize=(9, 5.1), dpi=200)
    for i, view in enumerate((VIEWS["From the front"], VIEWS["Half turned"])):
        plot = figure.add_axes((0.5 * i, 0.13, 0.5, 0.87))
        plot.imshow(shot(mesh, *view, scalars="mm", cmap=WAY, clim=(0, furthest), show_scalar_bar=False, ambient=0.4,
                         diffuse=0.65)[40:1150])
        plot.axis("off")
    bar = figure.add_axes((0.2, 0.085, 0.6, 0.03))
    bar.imshow(np.linspace(0, 1, 600)[None], cmap=WAY, extent=(0, furthest, 0, 1), aspect="auto")
    bar.set(yticks=[], xticks=range(0, furthest + 1, 2), xticklabels=[*range(0, furthest, 2), f"{furthest} mm"])
    bar.tick_params(colors="#222222", length=3, labelsize=11)
    bar.spines[:].set_visible(False)
    figure.savefig(path)
    plt.close(figure)


def filled(section):
    """The closed lines of an upright cut as one area in which hollows stay open."""
    loops, i = [], 0
    while i < len(section.lines):
        count = section.lines[i]
        loops.append(section.points[section.lines[i + 1:i + 1 + count]][:, 1:])
        i += count + 1
    loops = [loop for loop in loops if len(loop) > 3]
    paths = [matplotlib.path.Path(loop) for loop in loops]
    parts = []
    for i, loop in enumerate(loops):
        around = sum(p.contains_point(loop[0]) for j, p in enumerate(paths) if j != i)
        x, y = (loop - loop[0]).T
        turn = (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() > 0
        parts.append(matplotlib.path.Path(loop if turn == (around % 2 == 0) else loop[::-1], closed=True))
    return matplotlib.path.Path.make_compound_path(*parts) if parts else None


def lines(plot, mesh, colour, width, **cut):
    section = mesh.slice(**cut).connectivity("largest")
    pairs = section.lines.reshape(-1, 3)[:, 1:]
    plot.add_collection(matplotlib.collections.LineCollection(section.points[pairs][:, :, 1:], colors=colour,
                                                              linewidths=width, capstyle="round"))


def outline(points, after, faces, pieces, implants, middle, path):
    """Upright cuts, seen from the left: skin before (grey) and after (dark), bone and implants after."""
    places = {f"{abs(x)} mm to the {'left' if x > 0 else 'right'} of the middle": x for x in (4, 42, -42)}
    figure, plots = plt.subplots(1, len(places), figsize=(3.3 * len(places), 5.2), dpi=200)
    for plot, (title, x) in zip(plots, places.items()):
        cut = {"normal": "x", "origin": (middle + x, 0, 0)}
        for meshes, colour in ((pieces, HARD), (implants, IMPLANT)):
            for mesh in meshes:
                if area := filled(mesh.slice(**cut).strip(join=True, max_length=10**6)):
                    plot.add_patch(matplotlib.patches.PathPatch(area, color=colour, linewidth=0))
        lines(plot, skin_mesh(points, faces), OLD, 1.5, **cut)
        lines(plot, skin_mesh(after, faces), NEW, 2, **cut)
        plot.set(xlim=(LOW[1] + 2, -46), ylim=(-93, 45), aspect="equal")
        plot.set_title(title, fontsize=9, color=INK)
        plot.axis("off")
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)


def profile(points, faces, marks, plan, path):
    """The skin line in the middle of the face with a grid in mm and the landmarks, to write or check the plan."""
    figure, plot = plt.subplots(figsize=(7, 12), dpi=130)
    lines(plot, skin_mesh(points, faces), NEW, 2, normal="x", origin=(plan.middle, 0, 0))
    for name, i in marks.items():
        if name in plan.profile:
            plot.axhspan(*plan.profile[name], color="#9cc3dc", alpha=0.25, linewidth=0)
            plot.plot(*points[i, 1:], "o", color="#ff8c1a")
            plot.annotate(name, points[i, 1:], (8, 0), textcoords="offset points", va="center", fontsize=11)
    plot.set(xlim=(LOW[1], -70), ylim=(-98, 30), aspect="equal", xlabel="y in mm, to the back", ylabel="z in mm, up")
    plot.set(xticks=range(LOW[1] + 8, -69, 10), yticks=range(-95, 31, 5))
    plot.grid(alpha=0.35)
    figure.savefig(path, bbox_inches="tight")
    plt.close(figure)


# ---------------------------------------------------------------- all together

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("job", choices=("look", "run"))
    parser.add_argument("--ct", required=True, help="NIfTI from `segctl scan export`")
    parser.add_argument("--workspace", default=".maskwork")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="folder for the files")
    args = parser.parse_args()
    plan, to_head = read_plan(args.plan), head(args.workspace, args.branch)
    args.out.mkdir(parents=True, exist_ok=True)
    ct, labels, axes, end = load(args, plan, to_head)
    solid, outside = find_skin(ct)
    if args.job == "look":
        points, faces = surface(ct, solid, outside, end)
        profile(points, faces, landmarks(points, plan), plan, args.out / "profile.png")
        return
    folder = args.plan.parent
    moves = load_pieces(plan, folder, to_head)
    if not moves and not plan.implants:
        write(args.out / "before.stl", *surface(ct, solid, outside, end), SOFT_ERROR)
        return
    check_place(labels, axes, plan.pieces)
    before, after = ([to_mesh(way(piece), piece.faces) for piece in plan.pieces]
                     for way in (lambda piece: piece.points, lambda piece: piece.goal(piece.points)))
    implants = [mm.loadMesh(str(folder / name)) for name in plan.implants]
    if vars(plan).get("frame", "head") == "scan":
        implants = [to_mesh(move(to_head, mn.getNumpyVerts(m)), mn.getNumpyFaces(m.topology)) for m in implants]
    with ThreadPoolExecutor(3) as pool:
        skin = pool.submit(surface, ct, solid, outside, end)
        model = pool.submit(prepare, ct, labels, axes, solid, outside, plan)
        bones, extra = pool.submit(solids, after, axes), pool.submit(solids, implants, axes)
        (points, faces), model, bones, extra = (job.result() for job in (skin, model, bones, extra))
    marks = landmarks(points, plan)
    extra = extra if implants else None
    jobs = {n: (model, bones, extra, s) for n, s in SETTLE.items()}
    if implants and moves:
        jobs["jaws"] = (model, bones, None, SETTLE["after"])
    with ProcessPoolExecutor(2, get_context("spawn")) as pool:
        running = {n: pool.submit(settled, *job) for n, job in jobs.items()}
        write(args.out / "before.stl", points, faces, SOFT_ERROR)
        results = {n: follow(points, job.result()) for n, job in running.items()}
    write(args.out / "after.stl", results["after"], faces, SOFT_ERROR)
    bone = pulled(points, marks, plan)
    (args.out / "face.json").write_text(json.dumps({
        "bone": bone, "ways": {n: numbers(points, p, marks) for n, p in results.items()}}))
    picture(points, results, faces, args.out / "face.png")
    ways(points, results["after"], faces, args.out / "ways.png")
    shown = [[skin_mesh(mn.getNumpyVerts(m), mn.getNumpyFaces(m.topology)) for m in part] for part in (after, implants)]
    outline(points, results["after"], faces, *shown, plan.middle, args.out / "cuts.png")
    profile(points, faces, marks, plan, args.out / "profile.png")
    thick = max((read(bones, mn.getNumpyVerts(m)).max() for m in implants), default=0)
    hard = np.minimum(bones, extra) if implants else bones
    if failures := check(points, results, marks, bone, solids(before, axes), hard, thick, args.out):
        sys.exit(f"{failures} checks failed")


if __name__ == "__main__":
    main()
