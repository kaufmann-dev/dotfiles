# /// script
# requires-python = ">=3.12"
# dependencies = ["meshlib==3.2.0.75", "nibabel", "numba", "numpy", "scikit-image", "scipy"]
# ///
"""Smooth STL files of bone from a maskctl workspace, in the head frame. Also the shared part of airway.py.

    uv run skull_mesh.py --workspace .maskwork --branch main --out meshes --part skull=3,7 --part mandible=1,2

Broad bone gets smoother than teeth and thin parts, and the rims are cleaner than those of `maskctl mesh`. Every canal
and sinus stays, unless --printable closes the slits that are one voxel wide. The head frame is in mm: x to the
patient's left, y to the back, z up, Frankfort plane level, origin midway between the ear canals. It needs the landmarks
porion_l and porion_r and `maskctl frame set`. Exits with an error if a check fails.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import meshlib.mrmeshnumpy as mn
import meshlib.mrmeshpy as mm
import nibabel as nib
import numpy as np
from numba import njit, prange
from scipy import ndimage as ndi
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skimage.measure import euler_number

TEETH = (2, 7)  # labels of segctl
MAX_ERROR = 0.02  # mm, surface error allowed when removing triangles


def step(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def corner_codes(mask):
    """Inside/outside pattern of the 8 voxels around every grid corner."""
    m = mask.view(np.uint8)
    code = np.zeros(tuple(s - 1 for s in m.shape), np.uint8)
    for i in range(8):
        a, b, c = i & 1, i >> 1 & 1, i >> 2 & 1
        code |= m[a : m.shape[0] - 1 + a, b : m.shape[1] - 1 + b, c : m.shape[2] - 1 + c] << i
    return code


def _pinch_table():
    """Patterns whose inside or outside voxels are not face-connected; the surface would touch itself there."""
    def parts(bits):
        todo, n = {i for i in range(8) if bits >> i & 1}, 0
        while todo:
            stack, n = [todo.pop()], n + 1
            while stack:
                i = stack.pop()
                for j in (i ^ 1, i ^ 2, i ^ 4):
                    if j in todo:
                        todo.discard(j)
                        stack.append(j)
        return n

    return np.array([parts(b) > 1 or parts(255 - b) > 1 for b in range(256)])


PINCH = _pinch_table()


def pinches(mask):
    return PINCH[corner_codes(mask)]


def remove_pinches(mask, other):
    """Flip the fewest voxels so that the surface touches itself nowhere; never grow against the other part."""
    for _ in range(30):
        spots = np.argwhere(pinches(mask))
        if not len(spots):
            return
        for x, y, z in spots:
            box = np.s_[x - 3 : x + 5, y - 3 : y + 5, z - 3 : z + 5]
            m = mask[box]
            if not pinches(m[3:5, 3:5, 3:5]).any():
                continue
            blocked = ndi.binary_dilation(other[box])
            best = (int(pinches(m).sum()), 0, None)
            for i in range(8):
                p = (3 + (i & 1), 3 + (i >> 1 & 1), 3 + (i >> 2 & 1))
                if blocked[p] and not m[p]:
                    continue
                m[p] ^= 1
                like = int((m[p[0] - 1 : p[0] + 2, p[1] - 1 : p[1] + 2, p[2] - 1 : p[2] + 2] == m[p]).sum())
                best = min(best, (int(pinches(m).sum()), -like, p), key=lambda t: t[:2])
                m[p] ^= 1
            if best[2]:
                m[best[2]] ^= 1
            else:  # a crack that crosses itself: close it here
                m[3:5, 3:5, 3:5] |= ~blocked[3:5, 3:5, 3:5]
    raise SystemExit(f"{len(spots)} spots still pinch the surface")


@njit
def _net(code, mask):
    """One vertex per mixed grid corner, one outward quad per boundary face."""
    nx, ny, nz = code.shape
    ids = np.full(code.shape, -1, np.int32)
    points, quads = [], []
    for x in range(nx):
        for y in range(ny):
            for z in range(nz):
                if code[x, y, z] not in (0, 255):
                    ids[x, y, z] = len(points)
                    points.append((x + 0.5, y + 0.5, z + 0.5))
    for x in range(1, nx):
        for y in range(1, ny):
            for z in range(1, nz):
                a = mask[x, y, z]
                if a != mask[x + 1, y, z]:
                    q = (ids[x, y - 1, z - 1], ids[x, y, z - 1], ids[x, y, z], ids[x, y - 1, z])
                    quads.append(q if a else q[::-1])
                if a != mask[x, y + 1, z]:
                    q = (ids[x - 1, y, z - 1], ids[x - 1, y, z], ids[x, y, z], ids[x, y, z - 1])
                    quads.append(q if a else q[::-1])
                if a != mask[x, y, z + 1]:
                    q = (ids[x - 1, y - 1, z], ids[x, y - 1, z], ids[x, y, z], ids[x - 1, y, z])
                    quads.append(q if a else q[::-1])
    return np.array(points, np.float32), np.array(quads, np.int32)


def close_hairlines(mask):
    """Fill the one-voxel slits and pores that run right through; grooves and visible gaps stay as they are."""
    filled = (ndi.gaussian_filter(mask.astype(np.float32), 0.7) > 0.5) & ~mask
    spots, _ = ndi.label(filled, np.ones((3, 3, 3)))
    for i, box in enumerate(ndi.find_objects(spots), 1):
        box = tuple(slice(s.start - 2, s.stop + 2) for s in box)
        spot = spots[box] == i
        if euler_number(mask[box] | spot, connectivity=1) > euler_number(mask[box], connectivity=1):
            mask[box] |= spot
    mask |= ndi.binary_fill_holes(mask)


def neighbours(quads, n):
    """Up to 6 net neighbours per vertex, -1 where there are fewer."""
    e = np.concatenate([quads[:, [i, (i + 1) % 4]] for i in range(4)]).astype(np.int64)
    key = np.unique(np.concatenate([e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0]]))
    a, b = key // n, key % n
    table = np.full((n, 6), -1, np.int32)
    table[a, np.arange(len(a)) - np.searchsorted(a, a)] = b
    return table


@njit(parallel=True, fastmath=True)
def _relax(src, dst, near, start, factor, limit):
    for i in prange(len(src)):
        count = 0
        while count < 6 and near[i, count] >= 0:
            count += 1
        for a in range(src.shape[1]):
            total = np.float32(0)
            for j in range(count):
                total += src[near[i, j], a]
            move = src[i, a] + factor * (total / count - src[i, a]) - start[i, a]
            dst[i, a] = start[i, a] + min(max(move, -limit), limit)


def fair(start, near, limit, rounds, shrink, grow):
    """Low-pass smoothing without shrinkage; no vertex leaves the box of +-limit voxels around its start."""
    a, b = start.copy(), start.copy()
    limit, shrink, grow = np.float32((limit, shrink, grow))
    for _ in range(rounds):
        _relax(a, b, near, start, shrink, limit)
        _relax(b, a, near, start, grow, limit)
    return a


@njit(parallel=True, fastmath=True)
def _laplacian(src, near):
    dst = np.empty_like(src)
    for i in prange(len(src)):
        x = y = z = np.float32(0)
        for k in near[i]:
            if k < 0:
                break
            x += src[i, 0] - src[k, 0]
            y += src[i, 1] - src[k, 1]
            z += src[i, 2] - src[k, 2]
        dst[i] = x / 4, y / 4, z / 4
    return dst


def thin_plate(start, near, stiffness):
    """Solve (1 + stiffness * L^2) x = start on the net by conjugate gradients."""
    x = start - start.mean(0)
    r = -stiffness * _laplacian(_laplacian(x, near), near)
    d, rr = r.copy(), np.einsum("ij,ij->j", r, r, dtype=np.float64)
    for _ in range(300):
        ad = d + stiffness * _laplacian(_laplacian(d, near), near)
        a = (rr / np.einsum("ij,ij->j", d, ad, dtype=np.float64)).astype(np.float32)
        x += a * d
        r -= a * ad
        rr, old = np.einsum("ij,ij->j", r, r, dtype=np.float64), rr
        d = r + (rr / old).astype(np.float32) * d
    return x + start.mean(0)


def normals(points, quads):
    n = np.cross(points[quads[:, 2]] - points[quads[:, 0]], points[quads[:, 3]] - points[quads[:, 1]])
    total = np.stack([np.bincount(quads.ravel(), np.repeat(n[:, i], 4), len(points)) for i in range(3)], 1)
    return total / np.linalg.norm(total, axis=1, keepdims=True)


def broad_bone(mask, teeth):
    """1 on broad bone, 0 near teeth and parts thinner than about 3 mm (half resolution)."""
    half = mask[::2, ::2, ::2]
    core = ndi.distance_transform_edt(half) > 2
    thin = ndi.binary_opening(half & (ndi.distance_transform_edt(~core) > 3.2)) | teeth[::2, ::2, ::2]
    return np.clip((ndi.distance_transform_edt(~thin) - 3) / 8, 0, 1).astype(np.float32)


def triangles(points, quads):
    """Split every quad along its shorter diagonal."""
    a, b, c, d = points[quads].transpose(1, 0, 2)
    ac = (((a - c) ** 2).sum(1) <= ((b - d) ** 2).sum(1))[:, None]
    return np.concatenate([np.where(ac, quads[:, [0, 1, 2]], quads[:, [0, 1, 3]]),
                           np.where(ac, quads[:, [0, 2, 3]], quads[:, [1, 2, 3]])])


def to_mesh(points, faces):
    return mn.meshFromFacesVerts(np.ascontiguousarray(faces, np.int32), np.ascontiguousarray(points, np.float32))


def crossing(mesh):
    """True for every face that cuts through another one."""
    found = mn.getNumpyBitSet(mm.findSelfCollidingTrianglesBS(mm.MeshPart(mesh)))
    return np.pad(found, (0, mesh.topology.faceSize() - len(found)))


def shells(points, faces):
    """Number of the shell of every face, and the volume of each shell in mm3; closed cavities are negative."""
    links = coo_array((np.ones(2 * len(faces)), (np.r_[faces[:, 0], faces[:, 0]], np.r_[faces[:, 1], faces[:, 2]])),
                      shape=(len(points),) * 2)
    shell = np.unique(connected_components(links, directed=False)[1][faces[:, 0]], return_inverse=True)[1]
    a, b, c = np.asarray(points, float)[faces].transpose(1, 0, 2)
    return shell, np.bincount(shell, np.einsum("ij,ij->i", a, np.cross(b, c)) / 6)


def maskctl(workspace, branch, *command):
    """Answer of a maskctl command."""
    run = subprocess.run(["maskctl", "-w", workspace, "-b", branch, *map(str, command), "--json"],
                         capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"maskctl {' '.join(map(str, command))}: {(run.stdout or run.stderr).strip()}")
    return json.loads(run.stdout)


def head(workspace, branch):
    """4 x 4 matrix from the RAS mm of the scan to the head frame."""
    frame = maskctl(workspace, branch, "frame", "show")
    marks = maskctl(workspace, branch, "landmark", "list")["landmarks"]
    if not {"porion_l", "porion_r"} <= marks.keys():
        raise SystemExit("set the landmarks porion_l and porion_r first")
    matrix = np.eye(4)
    matrix[:3, :3] = -np.array(frame["right"]), -np.array(frame["forward"]), frame["up"]
    matrix[:3, 3] = -matrix[:3, :3] @ (np.add(marks["porion_l"]["world_mm"], marks["porion_r"]["world_mm"]) / 2)
    return matrix


def labelmap(workspace, branch):
    """Labels, and the matrix from voxel indices to the RAS mm of the scan."""
    with tempfile.TemporaryDirectory() as folder:
        maskctl(workspace, branch, "export", f"{folder}/labels.nii.gz")
        image = nib.load(f"{folder}/labels.nii.gz")
        return np.asarray(image.dataobj).astype(np.uint8), image.affine


def move(matrix, points):
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def bone_mesh(labels, to_head, wanted, printable=False):
    """Smooth surface around some labels. to_head leads from voxel indices to the head frame.

    printable closes the slits and pores that are one voxel wide; without it, every opening stays.
    """
    size = np.linalg.norm(to_head[:3, :3], axis=0)
    voxel = size.mean()
    if np.ptp(size) > 0.01 * voxel:
        raise SystemExit("the voxels are not cubes: maskctl resample first")
    mask, teeth = np.isin(labels, wanted), np.isin(labels, [n for n in wanted if n in TEETH])
    if not mask.any():
        raise SystemExit(f"no voxels with the labels {wanted}")
    margin = 8  # voxels
    mask, teeth, labels = (np.pad(v, margin) for v in (mask, teeth, labels))
    lo = [int(np.flatnonzero(mask.any(axis))[0]) - 6 for axis in ((1, 2), (0, 2), (0, 1))]
    hi = [int(np.flatnonzero(mask.any(axis))[-1]) + 7 for axis in ((1, 2), (0, 2), (0, 1))]
    box = tuple(slice(a, b) for a, b in zip(lo, hi))
    mask, teeth, crop = mask[box].copy(), teeth[box], labels[box]
    if printable:
        close_hairlines(mask)
    remove_pinches(mask, (crop > 0) & ~np.isin(crop, wanted))
    start, quads = _net(corner_codes(mask), mask)
    if np.linalg.det(to_head[:3, :3]) < 0:
        quads = quads[:, ::-1].copy()
    near = neighbours(quads, len(start))
    fine = fair(start, near, 0.5, 600, 0.5, -0.51)
    broad = fair(start, near, 1.0, 1500, 0.5, -0.503)
    share = ndi.map_coordinates(broad_bone(mask, teeth), start.T / 2, order=1, mode="nearest")
    share = fair(share[:, None].astype(np.float32), near, 9.0, 15, 0.5, 0.5)
    p = fine + share * (broad - fine)
    # Open bone: also drop marks a few millimetres wide, but keep real relief. Moves along the normal only.
    normal = normals(p, quads)
    offset = ((thin_plate(start, near, np.float32(4000)) - p) * normal).sum(1, keepdims=True)
    open_bone = share * (1 - step(0.15, 0.4, np.abs(offset) * voxel))
    p = p + fair(open_bone.astype(np.float32), near, 9.0, 60, 0.5, 0.5) * np.clip(offset, -1, 1) * normal
    for _ in range(6):  # where strong smoothing folds a thin edge, return to the light one
        points = move(to_head, p.astype(float) + lo - margin).astype(np.float32)
        faces = triangles(points, quads)
        folded = crossing(to_mesh(points, faces))
        if not folded.any():
            break
        calm = np.zeros((len(p), 1), np.float32)
        calm[faces[folded]] = 1
        for _ in range(8):
            calm = np.maximum(calm, np.where(near[..., None] < 0, 0, calm[near]).max(1))
        p = p + np.clip(fair(calm, near, 9.0, 10, 0.5, 0.5), 0, 1) * (fine - p)
    return points, faces


def write(path, points, faces, max_error=MAX_ERROR):
    """Remove triangles that are not needed and save the mesh; where that makes faces cross, all triangles stay."""
    settings = mm.DecimateSettings()
    settings.strategy = mm.DecimateStrategy.MinimizeError
    settings.maxError = max_error
    settings.maxEdgeLen = 6.0
    settings.maxTriangleAspectRatio = 20
    settings.packMesh = True
    reduce = np.ones(len(faces), bool)
    for _ in range(5):
        mesh = to_mesh(points, faces)
        if not reduce.all():
            settings.region = mn.faceBitSetFromBools(reduce)
        mm.decimateMesh(mesh, settings)
        crossed = crossing(mesh)
        if not crossed.any():
            break
        spots = mn.getNumpyVerts(mesh)[mn.getNumpyFaces(mesh.topology)[crossed]].mean(1)
        reduce &= cKDTree(spots).query(points[faces[:, 0]], distance_upper_bound=1.0)[0] > 1.0
    mm.saveMesh(mesh, str(path))


def build(part, workspace, branch, out, printable, max_error):
    """Write one file. Returns what the checks found: whether each is fine, and a line of text."""
    name, wanted = part
    labels, affine = labelmap(workspace, branch)
    to_head = head(workspace, branch) @ affine
    path = out / f"{name}.stl"
    write(path, *bone_mesh(labels, to_head, wanted, printable), max_error)
    mesh = mm.loadMesh(str(path))
    faces = mn.getNumpyFaces(mesh.topology)
    holes, crossed = mesh.topology.findHoleRepresentiveEdges().size(), int(crossing(mesh).sum())
    volumes = shells(mn.getNumpyVerts(mesh), faces)[1] / 1e3
    voxels = np.isin(labels, wanted).sum() * abs(np.linalg.det(to_head[:3, :3])) / 1e3
    return [(holes == 0 and crossed == 0, f"{name}: {holes} holes, {crossed} crossing faces ({len(faces)} faces)"),
            ((volumes > 0).sum() == 1, f"{name}: {(volumes > 0).sum()} solid pieces, should be 1; "
                                       f"{(volumes < 0).sum()} closed cavities"),
            (printable or abs(volumes.sum() / voxels - 1) < 0.02,
             f"{name}: {volumes.sum():.1f} cm3, labelmap {voxels:.1f} cm3, {path.stat().st_size / 1e6:.0f} MB")]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workspace", default=".maskwork")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--out", type=Path, required=True, help="folder for the files")
    parser.add_argument("--part", action="append", metavar="NAME=LABELS", help="one file, such as skull=3,7")
    parser.add_argument("--printable", action="store_true", help="close slits and pores that are one voxel wide")
    parser.add_argument("--max-error", type=float, default=MAX_ERROR, help="mm; more makes smaller files")
    args = parser.parse_args()
    parts = [part.split("=") for part in args.part or ("skull=3,7", "mandible=1,2")]
    parts = [(name, [int(n) for n in labels.split(",")]) for name, labels in parts]
    args.out.mkdir(parents=True, exist_ok=True)
    job = partial(build, workspace=args.workspace, branch=args.branch, out=args.out, printable=args.printable,
                  max_error=args.max_error)
    with ProcessPoolExecutor(2) as pool:
        results = [result for found in pool.map(job, parts) for result in found]
    for ok, text in results:
        print(("ok    " if ok else "FAIL  ") + text)
    if not all(ok for ok, _ in results):
        sys.exit("some checks failed")


if __name__ == "__main__":
    main()
