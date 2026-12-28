# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy", "scikit-image"]
# ///
"""Prepare fuse_teeth.c: align intraoral scans to a CT and measure every tooth.

Reads the CT and the single-tooth model result from a segctl workspace (.segwork, head preset) and
the grid of a labelmap that maskctl exported. Writes to --out:
  xf_upper.txt, xf_lower.txt  rotation and shift from each STL (mm) to the grid (voxel index * spacing)
  teeth.txt                   one line per tooth, correct it by hand where needed
  report.json                 what was measured. fit_mm is the lower quartile of the distance between
                              CT and tooth scan, because contacts and gum hide much of a crown

uv run prepare_teeth.py --segwork .segwork --scan a --grid labelmap.nii.gz \
    --upper upper.stl --lower lower.stl --out /tmp/teeth
"""

import argparse
import gzip
import json
import re
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

# Typical crown height, and range of the buccolingual crown width, in mm. Index 0 is the first incisor.
CROWN = {"upper": [10.5, 9.5, 10.0, 8.5, 8.0, 7.5, 7.0, 6.0], "lower": [9.0, 9.5, 10.0, 8.5, 8.0, 7.5, 7.0, 6.5]}
WIDTH = {
    "upper": [(6.8, 7.6), (6.0, 6.8), (7.6, 8.4), (8.8, 9.6), (8.8, 9.6), (10.8, 11.8), (10.4, 11.4), (9.2, 10.2)],
    "lower": [(5.6, 6.3), (5.8, 6.5), (7.0, 7.8), (7.4, 8.2), (7.8, 8.6), (10.2, 11.0), (9.8, 10.8), (9.2, 10.0)],
}
MAX_ROOTS = {"upper": [1, 1, 1, 2, 2, 3, 3, 3], "lower": [1, 1, 1, 1, 1, 2, 2, 2]}
SIDES = {1: ("upper", "ur"), 2: ("upper", "ul"), 3: ("lower", "ll"), 4: ("lower", "lr")}
COLUMNS = (
    "name arch class scanned neck_x neck_y neck_z axis_x axis_y axis_z buccal_x buccal_y buccal_z "
    "mesial_x mesial_y mesial_z mp_x mp_y mp_z mn_x mn_y mn_z dp_x dp_y dp_z dn_x dn_y dn_z "
    "width_md width_bl height furcation roots r1_x r1_y r1_z r2_x r2_y r2_z r3_x r3_y r3_z"
)


def unit(v):
    return v / np.linalg.norm(v)


def apply(matrix, points):
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def read_stl(path):
    data = Path(path).read_bytes()
    count = int.from_bytes(data[80:84], "little")
    if len(data) != 84 + 50 * count:
        raise SystemExit(f"{path} is not a binary STL")
    kind = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    v = np.frombuffer(data, kind, count, 84)["v"].astype(float)
    normal = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    size = np.linalg.norm(normal, axis=1)
    good = size > 1e-9
    return v[good].mean(1), normal[good] / size[good, None]


def tooth_points(segwork, scan, to_mm):
    """Voxel centres of every tooth the model found, in grid mm, by FDI number."""
    folder = Path(segwork) / "models" / scan
    info = json.loads((folder / "teeth.json").read_text())
    world = np.array(info["grid"]["index_to_world"])
    data = np.fromfile(folder / "teeth.bin", np.uint8)
    teeth = {}
    for item in info["parts"][0]["classes"]:
        found = re.fullmatch(r"(?:upper|lower)_(?:left|right)_[a-z_]+_fdi([1-4][1-8])", item["name"])
        if not found or "pulp" in item["name"]:
            continue
        size = item["size"]
        block = data[item["offset"] : item["offset"] + int(np.prod(size))].reshape(size[::-1])
        parts, count = ndimage.label(block > 127)
        if not count:
            continue
        biggest = np.argmax(np.bincount(parts.ravel())[1:]) + 1
        index = np.argwhere(parts == biggest)[:, ::-1] + item["low"]
        if len(index) > 400:
            teeth[int(found[1])] = apply(to_mm @ world, index.astype(float))
    return teeth


def measure(fdi, points, occlusal):
    """Long axis, neck, and root tips of one tooth."""
    arch, side = SIDES[fdi // 10]
    kind = fdi % 10 - 1
    centre = points.mean(0)
    values, vectors = np.linalg.eigh(np.cov((points - centre).T))
    axis = vectors[:, 2] if values[2] > 1.6 * values[1] else occlusal
    axis = axis if axis @ occlusal > 0 else -axis
    for _ in range(4):
        s = (points - centre) @ axis
        top = np.percentile(s, 99.5)
        axis = unit(points[s > top - 6].mean(0) - points[s < top - 10].mean(0)) if (s < top - 10).sum() > 50 else axis
    s = (points - centre) @ axis
    top, bottom = np.percentile(s, 99.8), np.percentile(s, 0.2)
    height = min(CROWN[arch][kind], 0.5 * (top - bottom))
    neck_s = top - height
    neck = points[np.abs(s - neck_s) < 0.8].mean(0)

    # Root tips: pieces that fall apart when the tooth is cut below its neck.
    best = (1, None, None)
    root = neck_s - bottom
    lattice = np.round((points - points.min(0)) / 0.5).astype(int)
    for depth in np.arange(0.3, 0.81, 0.05):
        low = s < neck_s - depth * root
        if low.sum() < 20:
            break
        cells = np.zeros(lattice.max(0) + 3, bool)
        cells[tuple((lattice[low] + 1).T)] = True
        parts, count = ndimage.label(cells)
        owner = parts[tuple((lattice[low] + 1).T)]
        pieces = [low.nonzero()[0][owner == n] for n in range(1, count + 1)]
        pieces = [p for p in pieces if len(p) >= 20 and np.ptp(s[p]) > 1.5]
        if len(pieces) > best[0]:
            best = (len(pieces), depth * root, pieces)
    count, furcation, pieces = best
    if count == 1:
        pieces, furcation = [np.flatnonzero(s < neck_s)], 0.0
    pieces = sorted(pieces, key=len, reverse=True)[: MAX_ROOTS[arch][kind]]
    if len(pieces) == 1 and count > 1:
        pieces, furcation = [np.flatnonzero(s < neck_s)], 0.0
    tips = [points[p[s[p] < np.percentile(s[p], 3)]].mean(0) for p in pieces]
    return {
        "name": f"{side}{fdi % 10}", "fdi": fdi, "arch": arch, "kind": kind, "points": points, "s": s,
        "neck_s": neck_s, "neck": neck, "axis": axis, "height": height, "furcation": furcation, "tips": tips,
        "crown": points[s > neck_s + 1.5],
    }


def split_plane(a, b):
    """Plane between two neighbouring teeth, with its normal pointing into a."""
    spread = np.cov((a - a.mean(0)).T) + np.cov((b - b.mean(0)).T)
    normal = unit(np.linalg.solve(spread, a.mean(0) - b.mean(0)))
    pa, pb = np.sort(a @ normal), np.sort(b @ normal)
    levels = np.linspace(np.percentile(pb, 50), np.percentile(pa, 50), 400)
    wrong = np.searchsorted(pa, levels) / len(pa) + 1 - np.searchsorted(pb, levels) / len(pb)
    level = levels[np.abs(wrong - wrong.min()) < 1e-9].mean()
    middle = (a.mean(0) + b.mean(0)) / 2
    return middle + (level - middle @ normal) * normal, normal


def arrange(teeth):
    """Directions, widths, and dividing planes from the neighbours in the arch."""
    for arch, right, left in (("upper", 10, 20), ("lower", 40, 30)):
        row = [right + n for n in range(8, 0, -1)] + [left + n for n in range(1, 9)]
        row = [teeth[f] for f in row if f in teeth]
        if len(row) < 3:
            continue
        middle = np.mean([t["neck"] for t in row], 0)
        for i, t in enumerate(row):
            before, after = row[max(i - 1, 0)], row[min(i + 1, len(row) - 1)]
            along = unit(after["neck"] - before["neck"])
            mesial = along if t["fdi"] // 10 in (1, 4) else -along
            t["mesial"] = unit(mesial - (mesial @ t["axis"]) * t["axis"])
            buccal = np.cross(t["axis"], t["mesial"])
            t["buccal"] = buccal if buccal @ (t["neck"] - middle) > 0 else -buccal
            for key, direction in (("width_md", t["mesial"]), ("width_bl", t["buccal"])):
                p = t["crown"] @ direction
                t[key] = np.percentile(p, 99.5) - np.percentile(p, 0.5) + 0.4
            t["width_bl"] = float(np.clip(t["width_bl"], *WIDTH[arch][t["kind"]]))
        for i, t in enumerate(row):
            on_right = t["fdi"] // 10 in (1, 4)
            for key, other, outward in (
                ("mesial_plane", i + 1 if on_right else i - 1, t["mesial"]),
                ("distal_plane", i - 1 if on_right else i + 1, -t["mesial"]),
            ):
                close = 0 <= other < len(row) and np.linalg.norm(row[other]["neck"] - t["neck"]) < 16
                if close:
                    t[key] = split_plane(t["points"], row[other]["points"])
                else:
                    t[key] = (t["neck"] + outward * (t["width_md"] / 2 + 1.0), -outward)


def enamel_surface(segwork, scan, to_mm, own, other):
    """Surface of the crowns in the CT itself, finer than the voxels, with outward normals."""
    folder = Path(segwork) / "scans"
    grid = json.loads((folder / f"{scan}.json").read_text())["geometry"]
    nx, ny, nz = grid["dimensions"]
    ct = np.memmap(folder / f"{scan}.raw", "<i2", "r", shape=(nz, ny, nx))
    to_ct = np.array(grid["world_to_index"]) @ np.linalg.inv(to_mm)
    index = apply(to_ct, own)
    low = np.maximum(np.floor(index.min(0)).astype(int) - 8, 0)
    high = np.minimum(np.ceil(index.max(0)).astype(int) + 9, [nx, ny, nz])
    crop = np.array(ct[low[2] : high[2], low[1] : high[1], low[0] : high[0]], float).transpose(2, 1, 0)
    inside = ndimage.map_coordinates(crop, (index - low).T, order=1)
    level = np.percentile(inside, 80) / 2
    verts, _, normals, _ = marching_cubes(crop, level, gradient_direction="descent")
    points = apply(np.linalg.inv(to_ct), verts + low)
    turn = np.linalg.inv(to_ct)[:3, :3]
    normals = normals @ np.linalg.inv(turn)
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-9)[:, None]
    d_own = cKDTree(own).query(points, distance_upper_bound=1.0)[0]
    d_other = cKDTree(other).query(points, distance_upper_bound=3.0)[0]
    keep = np.isfinite(d_own) & (d_own < d_other)
    points, normals = points[keep], normals[keep]
    flips = np.einsum("ij,ij->i", normals, points - own[cKDTree(own).query(points)[1]])
    return points, normals if np.median(flips) > 0 else -normals, float(level)


def fit(source, source_n, target, target_n, rounds, start):
    """Point-to-plane fit that moves the STL (source) onto the CT surface (target)."""
    tree = cKDTree(source)
    rotation, shift = start
    for radius in rounds:
        moved = (target - shift) @ rotation
        distance, near = tree.query(moved, distance_upper_bound=radius)
        found = np.isfinite(distance)
        near, p = near[found], target[found]
        n = source_n[near] @ rotation.T
        same = np.einsum("ij,ij->i", n, target_n[found]) > (0.25 if radius < 10 else -1)
        if same.sum() < 100:
            return rotation, shift, np.inf
        q, p, n = source[near[same]] @ rotation.T + shift, p[same], n[same]
        gap = np.einsum("ij,ij->i", p - q, n)
        weight = 1 / (1 + (gap / (0.25 * radius)) ** 2)
        middle = p.mean(0)
        a = np.hstack([np.cross(q - middle, n), n]) * weight[:, None]
        step = np.linalg.lstsq(a.T @ a + 1e-6 * np.eye(6), a.T @ (gap * weight), rcond=None)[0]
        angle = np.linalg.norm(step[:3])
        k = np.cross(np.eye(3), step[:3] / max(angle, 1e-12))
        angle = min(angle, 0.35)
        turn = np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k
        rotation, shift = turn @ rotation, turn @ (shift - middle) + middle + step[3:]
    distance = tree.query((target - shift) @ rotation)[0]
    return rotation, shift, float(np.mean(np.sort(distance)[: int(0.8 * len(distance))]))


def align(stl, target, target_n, seed=0):
    source, source_n = read_stl(stl)
    pick = np.random.default_rng(seed).permutation(len(target))
    few, many = pick[:1500], pick[:20000]
    thin = slice(None, None, max(1, len(source) // 20000))
    flat_s = np.linalg.eigh(np.cov(source[thin].T))[1]
    flat_t = np.linalg.eigh(np.cov(target[many].T))[1]
    tries = []
    for flip in (1, -1):
        for angle in np.arange(0, 2 * np.pi, np.pi / 6):
            c, s = np.cos(angle), np.sin(angle)
            frame = flat_t @ np.array([[flip, 0, 0], [0, c, -s], [0, s, c]])
            rotation = frame @ flat_s.T
            if np.linalg.det(rotation) < 0:
                rotation = frame @ np.diag([1, 1, -1]) @ flat_s.T
            shift = target[many].mean(0) - rotation @ source[thin].mean(0)
            rounds = [14] * 8 + [8] * 10 + [4] * 10 + [2] * 6
            tries.append(fit(source[thin], source_n[thin], target[few], target_n[few], rounds, (rotation, shift)))
    tries.sort(key=lambda t: t[2])
    rotation, shift, _ = tries[0]
    rounds = [2] * 10 + [1] * 15 + [0.6] * 15
    rotation, shift, score = fit(source, source_n, target[many], target_n[many], rounds, (rotation, shift))
    return rotation, shift, score, [round(t[2], 3) for t in tries[:3]], source


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--segwork", default=".segwork")
    parser.add_argument("--scan", required=True, help="scan name in the segctl workspace")
    parser.add_argument("--grid", required=True, help="labelmap (.nii.gz) exported from the maskctl workspace")
    parser.add_argument("--upper", required=True, help="STL of the upper teeth, mm")
    parser.add_argument("--lower", required=True, help="STL of the lower teeth, mm")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    with gzip.open(args.grid) as file:
        header = file.read(348)
    if int.from_bytes(header[254:256], "little") == 0:
        raise SystemExit("The labelmap has no sform, export it with maskctl")
    world = np.vstack([np.frombuffer(header, "<f4", 12, 280).reshape(3, 4), [0, 0, 0, 1]]).astype(float)
    spacing = np.linalg.norm(world[:3, :3], axis=0)
    if np.ptp(spacing) > 1e-3 or np.linalg.det(world[:3, :3]) < 0:
        raise SystemExit("The grid must have cubic voxels and must not be mirrored")
    to_mm = np.diag([*spacing, 1.0]) @ np.linalg.inv(world)

    found = tooth_points(args.segwork, args.scan, to_mm)
    centres = {a: np.mean([p.mean(0) for f, p in found.items() if SIDES[f // 10][0] == a], 0) for a in ("upper", "lower")}
    down = unit(centres["lower"] - centres["upper"])
    teeth = {f: measure(f, p, down if f < 30 else -down) for f, p in sorted(found.items())}
    arrange(teeth)

    report = {"arches": {}, "teeth": {}}
    crowns = {a: np.vstack([t["crown"] for t in teeth.values() if t["arch"] == a and t["kind"] < 7]) for a in centres}
    for arch, stl in (("upper", args.upper), ("lower", args.lower)):
        every = np.vstack([t["points"] for t in teeth.values() if t["arch"] != arch])
        target, normals, level = enamel_surface(args.segwork, args.scan, to_mm, crowns[arch], every)
        rotation, shift, score, tries, source = align(stl, target, normals)
        np.savetxt(out / f"xf_{arch}.txt", np.column_stack([rotation, shift]), fmt="%.10f")
        tree = cKDTree(source @ rotation.T + shift)
        distance = tree.query(target)[0]
        owner = cKDTree(crowns[arch]).query(target)[1]
        names = np.concatenate([[t["name"]] * len(t["crown"]) for t in teeth.values() if t["arch"] == arch and t["kind"] < 7])
        report["arches"][arch] = {
            "fit_mm": round(float(np.percentile(distance, 25)), 3),
            "determinant": round(float(np.linalg.det(rotation)), 6), "best_starts": tries, "enamel_level": round(level),
        }
        for t in teeth.values():
            if t["arch"] != arch:
                continue
            tip = t["points"][t["s"] > t["neck_s"] + 0.6 * t["height"]]
            t["scanned"] = bool(np.median(tree.query(tip)[0]) < 3.0 and (tree.query(tip)[0] < 1.0).mean() > 0.08)
            mine = distance[names[owner] == t["name"]]
            report["teeth"][t["name"]] = {
                "scanned": t["scanned"], "roots": len(t["tips"]), "length_mm": round(float(np.ptp(t["s"])), 1),
                "width_md": round(t["width_md"], 1), "fit_mm": round(float(np.percentile(mine, 25)), 2) if len(mine) else None,
            }

    lines = ["# " + COLUMNS]
    for t in teeth.values():
        tips = (t["tips"] + [np.zeros(3)] * 3)[:3]
        numbers = [t["neck"], t["axis"], t["buccal"], t["mesial"], *t["mesial_plane"], *t["distal_plane"]]
        places = {0, 4, 6}
        numbers = [n / spacing[0] if i in places else n for i, n in enumerate(numbers)]
        row = [f"{v:.4f}" for v in np.concatenate(numbers)]
        row += [f"{t[k]:.2f}" for k in ("width_md", "width_bl", "height", "furcation")] + [str(len(t["tips"]))]
        row += [f"{v:.1f}" for v in np.concatenate(tips) / spacing[0]]
        lines.append(" ".join([t["name"], str(int(t["arch"] == "lower")), str(t["kind"]), str(int(t["scanned"])), *row]))
    (out / "teeth.txt").write_text("\n".join(lines) + "\n")
    (out / "report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
