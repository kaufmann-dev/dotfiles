"""Elastic soft tissue that moved bones pull along, on the grid of a scan. Used by airway.py and face.py."""

import json
from concurrent.futures import ThreadPoolExecutor

import nibabel as nib
import numpy as np
import pyvista as pv
from numba import njit, prange
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from skull_mesh import labelmap, move

FINE = 0.5  # mm, grid of the scan
COARSE = 4  # fine steps per step of the tissue model, so 2 mm
ALIGNED = 0.3  # mm that the pieces may lie beside the bone of the labels; right ones lie within 0.05


def load_pieces(plan, folder, to_head):
    """Points of every piece before and after the movement, and its faces. True if any piece moves."""
    scan = vars(plan).get("frame", "head") == "scan"
    for piece in plan.pieces:
        mesh = pv.read(folder / piece.stl).clean()
        matrix = vars(piece).get("matrix", np.eye(4))
        if isinstance(matrix, str):  # a file from `maskctl pose show -o`
            matrix = json.loads((folder / matrix).read_text())
        matrix = np.array(matrix, float)
        piece.points, piece.faces = np.asarray(mesh.points, float), mesh.faces.reshape(-1, 4)[:, 1:]
        if scan:
            piece.points, matrix = move(to_head, piece.points), to_head @ matrix @ np.linalg.inv(to_head)
        piece.moves = not np.allclose(matrix, np.eye(4))
        piece.goal = lambda points, matrix=matrix: move(matrix, points)
    return any(piece.moves for piece in plan.pieces)


class Scan:
    """A CT and the labels that lie on it, read at places in the head frame."""

    def __init__(self, ct, workspace, branch, to_head):
        image, (self.labels, affine) = nib.load(ct), labelmap(workspace, branch)
        self.values, from_head = np.asarray(image.dataobj, np.float32), np.linalg.inv(to_head)
        self.to_voxel, self.to_label = np.linalg.inv(image.affine) @ from_head, np.linalg.inv(affine) @ from_head

    def ct(self, points):
        """Hounsfield units, and nan outside of the scan."""
        at = np.moveaxis(move(self.to_voxel, points), -1, 0)
        return ndi.map_coordinates(self.values, at, order=1, cval=np.nan)

    def block(self, axes):
        """CT and labels on a whole grid, part by part, because all places at once would not fit into the memory."""
        ct, labels = (np.empty([len(a) for a in axes], v.dtype) for v in (self.values, self.labels))

        def read(start):
            part = slice(start, start + 24)
            points = np.stack(np.meshgrid(axes[0][part], *axes[1:], indexing="ij"), -1)
            ct[part] = self.ct(points)
            labels[part] = ndi.map_coordinates(self.labels, np.moveaxis(move(self.to_label, points), -1, 0), order=0)

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(read, range(0, len(axes[0]), 24)))
        return ct, labels


def check_place(labels, axes, pieces):
    """Stops if the pieces in their old position lie beside the bone of the labels, all in one direction."""
    half = (slice(None, None, 2),) * 3
    slopes, gaps = [], []
    for numbers in {tuple(sorted(piece.labels)) for piece in pieces}:
        bone = np.isin(labels[half], numbers)
        away = (ndi.distance_transform_edt(~bone) - ndi.distance_transform_edt(bone)).astype(np.float32) * 2 * FINE
        away = ndi.gaussian_filter(away, 0.7)
        slope = np.gradient(away, 2 * FINE)
        for piece in (p for p in pieces if tuple(sorted(p.labels)) == numbers):
            at = (piece.points[::20] - [a[0] for a in axes]) / (2 * FINE)
            at = at[((at > 2) & (at < np.array(bone.shape) - 3)).all(1)].T
            gap = ndi.map_coordinates(away, at, order=1)
            near = np.abs(gap) < 4
            gaps.append(gap[near])
            slopes.append(np.stack([ndi.map_coordinates(s, at[:, near], order=1) for s in slope], 1))
    if sum(map(len, gaps)) < 100:
        raise SystemExit("the pieces do not lie on the bone in the scan: are they in the frame of the plan?")
    gap = np.linalg.norm(np.linalg.lstsq(np.concatenate(slopes), np.concatenate(gaps), rcond=None)[0])
    if gap > ALIGNED:
        raise SystemExit(f"the pieces lie {gap:.1f} mm beside the bone in the scan: are they in the frame of the plan?")


def touched(mask):
    """Nodes of the coarse grid that a mask on the fine grid touches."""
    return ndi.maximum_filter(mask.view(np.uint8), COARSE + 1)[(slice(None, None, COARSE),) * 3] > 0


def carried(nodes, held, label, pieces):
    """Where each node on bone goes, and the number of the piece that takes it there, or -1.

    A node belongs to the closest piece that has its label.
    """
    target, owner, closest = np.zeros(nodes.shape), np.full(held.shape, -1), np.full(held.shape, np.inf)
    for number, piece in enumerate(pieces):
        here = held & np.isin(label, piece.labels)
        points = nodes[here]
        far = cKDTree(piece.points[::3]).query(points, workers=4)[0]
        mine = far < closest[here]
        here[here] = mine
        closest[here], owner[here], target[here] = far[mine], number, piece.goal(points[mine]) - points[mine]
    return target, owner


def spine(ct, labels, axes, plan):
    """Mask of the neck spine, which stays where it is."""
    x, y, z = axes
    bone = (ct > 250) & (labels == 0)
    bone &= (np.abs(x - plan.middle)[:, None, None] < 38) & (y > plan.throat[1])[None, :, None] & (z < -18)
    return ndi.binary_opening(bone)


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
                    if stiff[i, j, k] == 0:
                        continue
                    for n in range(24):
                        v[n] = u[i + (n // 12), j + (n // 6) % 2, k + (n // 3) % 2, n % 3] * stiff[i, j, k]
                    f[:] = 0
                    for q in range(24):
                        for p in range(24):
                            f[p] += matrix[q, p] * v[q]
                    for n in range(24):
                        out[i + (n // 12), j + (n // 6) % 2, k + (n // 3) % 2, n % 3] += f[n]


def solve(stiff, held, target, settle, poisson, base=None, slide=None, normal=None, start=None, close=1e-7):
    """Displacement of every node: target where held, elsewhere at rest. Conjugate gradients.

    settle is the distance from the bone in mm over which tissue follows it; base is the stiffness that pulls back.
    Nodes in slide reach their target only along their normal, and slide sideways.
    """
    matrix = stiffness(poisson)

    def around(cubes):  # stiffness of the cubes around each node
        share = np.zeros(held.shape, np.float32)
        for i, j, k in np.ndindex(2, 2, 2):
            share[i: i + cubes.shape[0], j: j + cubes.shape[1], k: k + cubes.shape[2]] += cubes / 8
        return share

    share = around(stiff)
    held = held | (share == 0)
    free = (~held)[..., None].astype(np.float32)
    spring = (share if base is None else around(base))[..., None] * np.float32((COARSE * FINE / settle) ** 2)
    scale = free / np.maximum(8 * matrix[0, 0] * share[..., None] + spring, 1e-12)
    u = np.where(held[..., None], target, 0 if start is None else start).astype(np.float32)
    if slide is not None:
        at = np.flatnonzero(slide & ~held)
        way = normal.reshape(-1, 3)[at].astype(np.float32)
        flat = u.reshape(-1, 3)
        flat[at] += ((target.reshape(-1, 3)[at] - flat[at]) * way).sum(1, keepdims=True).astype(np.float32) * way

    def allowed(v):
        v = v * free
        if slide is not None:
            flat = v.reshape(-1, 3)
            flat[at] -= (flat[at] * way).sum(1, keepdims=True) * way
        return v

    a = np.empty((*held.shape, 3), np.float32)
    forces(u, stiff, matrix, a)
    r = allowed(-a if start is None and slide is None else -a - spring * u)
    z = allowed(r * scale)
    p, rz = z.copy(), float(np.vdot(r, z))
    first = rz
    for _ in range(2000):
        forces(p, stiff, matrix, a)
        a = allowed(a + spring * p)
        step = np.float32(rz / float(np.vdot(p, a)))
        u += step * p
        r -= step * a
        z = allowed(r * scale)
        rz, old = float(np.vdot(r, z)), rz
        if rz < close * first:
            return u
        p = z + np.float32(rz / old) * p
    raise SystemExit("the tissue model did not settle")
