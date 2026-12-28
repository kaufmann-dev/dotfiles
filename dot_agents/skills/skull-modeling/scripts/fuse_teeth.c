/*
 * Replaces the teeth of a labelmap: crowns from intraoral scans, roots and bone around them in one step.
 *
 * Input comes from prepare_teeth.py. Labels are those of the segctl "head" preset. Run it with maskctl:
 *   gcc -O3 -march=native -fopenmp fuse_teeth.c -o fuse_teeth -lm
 *   maskctl exec --box X0 Y0 Z0 X1 Y1 Z1 -l teeth_upper --overwrite-labels teeth_lower,skull,mandible \
 *     --json -- ./fuse_teeth teeth.txt upper.stl xf_upper.txt lower.stl xf_lower.txt
 *
 * w is the height above the neck of a tooth along its axis, in mm. Distances are negative inside.
 */

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.14159265358979323846
/* Labels of the segctl "head" preset */
enum { JAW = 1, LOWER = 2, SKULL = 3, SINUS = 5, UPPER = 7 };

static double SP; /* voxel size in mm, read from MASKCTL_META */

typedef struct { double x, y, z; } V3;

static inline double clampd(double x, double lo, double hi) {
    return x < lo ? lo : (x > hi ? hi : x);
}
static inline V3 vadd(V3 a, V3 b) { return (V3){a.x+b.x, a.y+b.y, a.z+b.z}; }
static inline V3 vsub(V3 a, V3 b) { return (V3){a.x-b.x, a.y-b.y, a.z-b.z}; }
static inline V3 vscale(V3 a, double s) { return (V3){a.x*s, a.y*s, a.z*s}; }
static inline double vdot(V3 a, V3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
static inline V3 vcross(V3 a, V3 b) {
    return (V3){a.y*b.z - a.z*b.y, a.z*b.x - a.x*b.z, a.x*b.y - a.y*b.x};
}
static inline double vlen(V3 a) { return sqrt(vdot(a, a)); }
static inline V3 vnorm(V3 a) { double l = vlen(a); return l > 1e-12 ? vscale(a, 1.0/l) : (V3){0,0,0}; }
static inline double dot3(const double a[3], const double b[3]) {
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
}
static inline void norm3(double v[3]) {
    double l = sqrt(dot3(v, v));
    if (l > 1e-12) { v[0]/=l; v[1]/=l; v[2]/=l; }
}
static inline double smin(double a, double b, double k) {
    if (k <= 1e-6) return a < b ? a : b;
    double h = clampd(0.5 + 0.5*(b - a)/k, 0.0, 1.0);
    return b*(1.0 - h) + a*h - k*h*(1.0 - h);
}
static inline double smax(double a, double b, double k) {
    return -smin(-a, -b, k);
}
static inline double smoothstep(double e0, double e1, double x) {
    double t = clampd((x - e0) / (e1 - e0), 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
}

/* --- Triangle mesh and signed distance to it --- */

typedef struct {
    int vi[3];
    V3 v0, v1, v2;
    V3 c;
    V3 nf;        /* unit face normal */
    V3 ne[3];     /* edge pseudonormals for edges (0-1), (1-2), (2-0) */
} MeshTri;

typedef struct {
    int nv, nt;
    V3 *verts;
    V3 *vnorm_aw; /* angle-weighted vertex pseudonormals */
    MeshTri *tris;
    V3 bmin, bmax;
    double cell;
    int gx, gy, gz;
    int *cell_off;
    int *cell_tris;
} IosMesh;

/* Open-addressing hash map for vertex welding (quantized to 1e-3 mm) */
typedef struct { int64_t kx, ky, kz; int idx; uint8_t used; } VHashEntry;
static uint64_t hash3i(int64_t x, int64_t y, int64_t z) {
    uint64_t h = (uint64_t)x * 73856093ULL ^ (uint64_t)y * 19349663ULL ^ (uint64_t)z * 83492791ULL;
    h ^= h >> 33; h *= 0xff51afd7ed558ccdULL; h ^= h >> 33;
    return h;
}

/* Open-addressing hash map for edge pseudonormal accumulation */
typedef struct { int a, b; V3 nsum; uint8_t used; } EHashEntry;
static uint64_t hash2i(int a, int b) {
    uint64_t k = ((uint64_t)(uint32_t)a << 32) | (uint32_t)b;
    k ^= k >> 33; k *= 0xff51afd7ed558ccdULL; k ^= k >> 33;
    return k;
}

static IosMesh load_ios_mesh(const char *stl_path, const char *xf_path, double cell_mm) {
    IosMesh m;
    memset(&m, 0, sizeof(m));

    double M[3][4];
    FILE *xf = fopen(xf_path, "r");
    if (!xf) { perror(xf_path); exit(1); }
    for (int r = 0; r < 3; r++) {
        if (fscanf(xf, "%lf %lf %lf %lf", &M[r][0], &M[r][1], &M[r][2], &M[r][3]) != 4) exit(1);
    }
    fclose(xf);

    FILE *f = fopen(stl_path, "rb");
    if (!f) { perror(stl_path); exit(1); }
    fseek(f, 80, SEEK_SET);
    uint32_t nt = 0;
    if (fread(&nt, 4, 1, f) != 1) exit(1);

    m.nt = (int)nt;
    m.tris = (MeshTri *)malloc((size_t)nt * sizeof(MeshTri));
    int vcap = (int)nt + 16;
    m.verts = (V3 *)malloc((size_t)vcap * sizeof(V3));
    m.vnorm_aw = (V3 *)calloc((size_t)vcap, sizeof(V3));
    m.nv = 0;

    /* Vertex hash table (power of 2 >= 2 * nt) */
    size_t vht_sz = 1;
    while (vht_sz < (size_t)nt * 3) vht_sz <<= 1;
    VHashEntry *vht = (VHashEntry *)calloc(vht_sz, sizeof(VHashEntry));
    size_t vht_mask = vht_sz - 1;

    /* Edge hash table (power of 2 >= 4 * nt) */
    size_t eht_sz = 1;
    while (eht_sz < (size_t)nt * 4) eht_sz <<= 1;
    EHashEntry *eht = (EHashEntry *)calloc(eht_sz, sizeof(EHashEntry));
    size_t eht_mask = eht_sz - 1;

    m.bmin = (V3){1e30, 1e30, 1e30};
    m.bmax = (V3){-1e30, -1e30, -1e30};

    for (uint32_t i = 0; i < nt; i++) {
        float b[12]; uint16_t attr;
        if (fread(b, 4, 12, f) != 12) exit(1);
        if (fread(&attr, 2, 1, f) != 1) exit(1);
        V3 v[3];
        int vi[3];
        for (int k = 0; k < 3; k++) {
            double x = b[3 + 3*k], y = b[4 + 3*k], z = b[5 + 3*k];
            v[k].x = M[0][0]*x + M[0][1]*y + M[0][2]*z + M[0][3];
            v[k].y = M[1][0]*x + M[1][1]*y + M[1][2]*z + M[1][3];
            v[k].z = M[2][0]*x + M[2][1]*y + M[2][2]*z + M[2][3];
            if (v[k].x < m.bmin.x) m.bmin.x = v[k].x;
            if (v[k].x > m.bmax.x) m.bmax.x = v[k].x;
            if (v[k].y < m.bmin.y) m.bmin.y = v[k].y;
            if (v[k].y > m.bmax.y) m.bmax.y = v[k].y;
            if (v[k].z < m.bmin.z) m.bmin.z = v[k].z;
            if (v[k].z > m.bmax.z) m.bmax.z = v[k].z;

            int64_t kx = llround(v[k].x * 1000.0);
            int64_t ky = llround(v[k].y * 1000.0);
            int64_t kz = llround(v[k].z * 1000.0);
            size_t slot = (size_t)hash3i(kx, ky, kz) & vht_mask;
            while (vht[slot].used) {
                if (vht[slot].kx == kx && vht[slot].ky == ky && vht[slot].kz == kz) break;
                slot = (slot + 1) & vht_mask;
            }
            if (!vht[slot].used) {
                vht[slot].used = 1; vht[slot].kx = kx; vht[slot].ky = ky; vht[slot].kz = kz;
                vht[slot].idx = m.nv;
                m.verts[m.nv] = v[k];
                m.nv++;
            }
            vi[k] = vht[slot].idx;
        }
        V3 e01 = vsub(v[1], v[0]);
        V3 e12 = vsub(v[2], v[1]);
        V3 e20 = vsub(v[0], v[2]);
        V3 nf = vnorm(vcross(e01, vsub(v[2], v[0])));
        m.tris[i].vi[0] = vi[0]; m.tris[i].vi[1] = vi[1]; m.tris[i].vi[2] = vi[2];
        m.tris[i].v0 = v[0]; m.tris[i].v1 = v[1]; m.tris[i].v2 = v[2];
        m.tris[i].c = vscale(vadd(v[0], vadd(v[1], v[2])), 1.0/3.0);
        m.tris[i].nf = nf;

        /* Accumulate exact interior angles for angle-weighted vertex pseudonormals */
        V3 u0 = vnorm(e01), u1 = vnorm(e12), u2 = vnorm(e20);
        double a0 = acos(clampd(vdot(u0, vscale(u2, -1.0)), -1.0, 1.0));
        double a1 = acos(clampd(vdot(u1, vscale(u0, -1.0)), -1.0, 1.0));
        double a2 = acos(clampd(vdot(u2, vscale(u1, -1.0)), -1.0, 1.0));
        m.vnorm_aw[vi[0]] = vadd(m.vnorm_aw[vi[0]], vscale(nf, a0));
        m.vnorm_aw[vi[1]] = vadd(m.vnorm_aw[vi[1]], vscale(nf, a1));
        m.vnorm_aw[vi[2]] = vadd(m.vnorm_aw[vi[2]], vscale(nf, a2));

        /* Accumulate undirected edge pseudonormals */
        int ep[3][2] = { {vi[0], vi[1]}, {vi[1], vi[2]}, {vi[2], vi[0]} };
        for (int e = 0; e < 3; e++) {
            int ea = ep[e][0] < ep[e][1] ? ep[e][0] : ep[e][1];
            int eb = ep[e][0] < ep[e][1] ? ep[e][1] : ep[e][0];
            size_t slot = (size_t)hash2i(ea, eb) & eht_mask;
            while (eht[slot].used) {
                if (eht[slot].a == ea && eht[slot].b == eb) break;
                slot = (slot + 1) & eht_mask;
            }
            if (!eht[slot].used) { eht[slot].used = 1; eht[slot].a = ea; eht[slot].b = eb; }
            eht[slot].nsum = vadd(eht[slot].nsum, nf);
        }
    }
    fclose(f);
    free(vht);

    for (int i = 0; i < m.nv; i++) m.vnorm_aw[i] = vnorm(m.vnorm_aw[i]);

    for (int i = 0; i < m.nt; i++) {
        int ep[3][2] = {
            {m.tris[i].vi[0], m.tris[i].vi[1]},
            {m.tris[i].vi[1], m.tris[i].vi[2]},
            {m.tris[i].vi[2], m.tris[i].vi[0]}
        };
        for (int e = 0; e < 3; e++) {
            int ea = ep[e][0] < ep[e][1] ? ep[e][0] : ep[e][1];
            int eb = ep[e][0] < ep[e][1] ? ep[e][1] : ep[e][0];
            size_t slot = (size_t)hash2i(ea, eb) & eht_mask;
            while (eht[slot].used) {
                if (eht[slot].a == ea && eht[slot].b == eb) break;
                slot = (slot + 1) & eht_mask;
            }
            m.tris[i].ne[e] = vnorm(eht[slot].nsum);
        }
    }
    free(eht);

    /* Build uniform 3D grid indexing every triangle into every overlapped AABB cell */
    m.cell = cell_mm;
    m.bmin = vsub(m.bmin, (V3){cell_mm, cell_mm, cell_mm});
    m.bmax = vadd(m.bmax, (V3){cell_mm, cell_mm, cell_mm});
    m.gx = (int)ceil((m.bmax.x - m.bmin.x) / cell_mm) + 1;
    m.gy = (int)ceil((m.bmax.y - m.bmin.y) / cell_mm) + 1;
    m.gz = (int)ceil((m.bmax.z - m.bmin.z) / cell_mm) + 1;
    size_t ncells = (size_t)m.gx * m.gy * m.gz;
    int *counts = (int *)calloc(ncells, sizeof(int));

    for (int i = 0; i < m.nt; i++) {
        V3 a = m.tris[i].v0, b = m.tris[i].v1, c = m.tris[i].v2;
        double x0 = fmin(a.x, fmin(b.x, c.x)), x1 = fmax(a.x, fmax(b.x, c.x));
        double y0 = fmin(a.y, fmin(b.y, c.y)), y1 = fmax(a.y, fmax(b.y, c.y));
        double z0 = fmin(a.z, fmin(b.z, c.z)), z1 = fmax(a.z, fmax(b.z, c.z));
        int ix0 = (int)floor((x0 - m.bmin.x) / cell_mm); if (ix0 < 0) ix0 = 0;
        int ix1 = (int)floor((x1 - m.bmin.x) / cell_mm); if (ix1 >= m.gx) ix1 = m.gx - 1;
        int iy0 = (int)floor((y0 - m.bmin.y) / cell_mm); if (iy0 < 0) iy0 = 0;
        int iy1 = (int)floor((y1 - m.bmin.y) / cell_mm); if (iy1 >= m.gy) iy1 = m.gy - 1;
        int iz0 = (int)floor((z0 - m.bmin.z) / cell_mm); if (iz0 < 0) iz0 = 0;
        int iz1 = (int)floor((z1 - m.bmin.z) / cell_mm); if (iz1 >= m.gz) iz1 = m.gz - 1;
        for (int ix = ix0; ix <= ix1; ix++)
            for (int iy = iy0; iy <= iy1; iy++)
                for (int iz = iz0; iz <= iz1; iz++)
                    counts[((size_t)ix * m.gy + iy) * m.gz + iz]++;
    }

    m.cell_off = (int *)malloc((ncells + 1) * sizeof(int));
    m.cell_off[0] = 0;
    for (size_t c = 0; c < ncells; c++) m.cell_off[c + 1] = m.cell_off[c] + counts[c];
    m.cell_tris = (int *)malloc((size_t)m.cell_off[ncells] * sizeof(int));
    memset(counts, 0, ncells * sizeof(int));

    for (int i = 0; i < m.nt; i++) {
        V3 a = m.tris[i].v0, b = m.tris[i].v1, c = m.tris[i].v2;
        double x0 = fmin(a.x, fmin(b.x, c.x)), x1 = fmax(a.x, fmax(b.x, c.x));
        double y0 = fmin(a.y, fmin(b.y, c.y)), y1 = fmax(a.y, fmax(b.y, c.y));
        double z0 = fmin(a.z, fmin(b.z, c.z)), z1 = fmax(a.z, fmax(b.z, c.z));
        int ix0 = (int)floor((x0 - m.bmin.x) / cell_mm); if (ix0 < 0) ix0 = 0;
        int ix1 = (int)floor((x1 - m.bmin.x) / cell_mm); if (ix1 >= m.gx) ix1 = m.gx - 1;
        int iy0 = (int)floor((y0 - m.bmin.y) / cell_mm); if (iy0 < 0) iy0 = 0;
        int iy1 = (int)floor((y1 - m.bmin.y) / cell_mm); if (iy1 >= m.gy) iy1 = m.gy - 1;
        int iz0 = (int)floor((z0 - m.bmin.z) / cell_mm); if (iz0 < 0) iz0 = 0;
        int iz1 = (int)floor((z1 - m.bmin.z) / cell_mm); if (iz1 >= m.gz) iz1 = m.gz - 1;
        for (int ix = ix0; ix <= ix1; ix++)
            for (int iy = iy0; iy <= iy1; iy++)
                for (int iz = iz0; iz <= iz1; iz++) {
                    size_t ci = ((size_t)ix * m.gy + iy) * m.gz + iz;
                    m.cell_tris[m.cell_off[ci] + counts[ci]++] = i;
                }
    }
    free(counts);
    return m;
}

/* Ericson closest point on triangle (a, b, c) with feature code:
 * 0=vert A, 1=vert B, 2=vert C, 3=edge AB, 4=edge BC, 5=edge CA, 6=face interior */
static inline V3 closest_pt_tri(V3 p, V3 a, V3 b, V3 c, int *feat) {
    V3 ab = vsub(b, a), ac = vsub(c, a), ap = vsub(p, a);
    double d1 = vdot(ab, ap), d2 = vdot(ac, ap);
    if (d1 <= 0.0 && d2 <= 0.0) { *feat = 0; return a; }

    V3 bp = vsub(p, b);
    double d3 = vdot(ab, bp), d4 = vdot(ac, bp);
    if (d3 >= 0.0 && d4 <= d3) { *feat = 1; return b; }

    double vc = d1*d4 - d3*d2;
    if (vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0) {
        double v = d1 / (d1 - d3);
        *feat = 3; return vadd(a, vscale(ab, v));
    }

    V3 cp = vsub(p, c);
    double d5 = vdot(ab, cp), d6 = vdot(ac, cp);
    if (d6 >= 0.0 && d5 <= d6) { *feat = 2; return c; }

    double vb = d5*d2 - d1*d6;
    if (vb <= 0.0 && d2 >= 0.0 && d6 <= 0.0) {
        double w = d2 / (d2 - d6);
        *feat = 5; return vadd(a, vscale(ac, w));
    }

    double va = d3*d6 - d5*d4;
    if (va <= 0.0 && (d4 - d3) >= 0.0 && (d5 - d6) >= 0.0) {
        double w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
        *feat = 4; return vadd(b, vscale(vsub(c, b), w));
    }

    double denom = 1.0 / (va + vb + vc);
    double v = vb * denom, w = vc * denom;
    *feat = 6;
    return vadd(a, vadd(vscale(ab, v), vscale(ac, w)));
}

/* Exact signed distance to optical scan shell (negative = inside solid tooth, positive = air) */
static double eval_ios_sdf(const IosMesh *m, V3 p, double max_search_mm) {
    if (p.x < m->bmin.x - max_search_mm || p.x > m->bmax.x + max_search_mm ||
        p.y < m->bmin.y - max_search_mm || p.y > m->bmax.y + max_search_mm ||
        p.z < m->bmin.z - max_search_mm || p.z > m->bmax.z + max_search_mm) {
        return max_search_mm + 1.0;
    }

    int ix0 = (int)floor((p.x - m->bmin.x) / m->cell);
    int iy0 = (int)floor((p.y - m->bmin.y) / m->cell);
    int iz0 = (int)floor((p.z - m->bmin.z) / m->cell);
    int max_rad = (int)ceil(max_search_mm / m->cell) + 1;

    double best_d2 = max_search_mm * max_search_mm;
    int best_ti = -1;
    int best_feat = 6;
    V3 best_q = {0, 0, 0};

    for (int rad = 0; rad <= max_rad; rad++) {
        /* Early exit: any cell at shell `rad` is at least `(rad - 1) * cell` away from p */
        if (rad >= 2 && best_ti >= 0) {
            double min_shell_d = (rad - 1) * m->cell;
            if (min_shell_d * min_shell_d >= best_d2) break;
        }
        int x_lo = ix0 - rad, x_hi = ix0 + rad;
        int y_lo = iy0 - rad, y_hi = iy0 + rad;
        int z_lo = iz0 - rad, z_hi = iz0 + rad;
        for (int ix = x_lo; ix <= x_hi; ix++) {
            if (ix < 0 || ix >= m->gx) continue;
            for (int iy = y_lo; iy <= y_hi; iy++) {
                if (iy < 0 || iy >= m->gy) continue;
                for (int iz = z_lo; iz <= z_hi; iz++) {
                    if (iz < 0 || iz >= m->gz) continue;
                    /* Only visit the outer surface of the cube at radius `rad` */
                    if (rad > 0 && ix > x_lo && ix < x_hi && iy > y_lo && iy < y_hi && iz > z_lo && iz < z_hi)
                        continue;
                    size_t ci = ((size_t)ix * m->gy + iy) * m->gz + iz;
                    int s = m->cell_off[ci], e = m->cell_off[ci + 1];
                    for (int k = s; k < e; k++) {
                        int ti = m->cell_tris[k];
                        const MeshTri *tr = &m->tris[ti];
                        int feat = 6;
                        V3 q = closest_pt_tri(p, tr->v0, tr->v1, tr->v2, &feat);
                        V3 diff = vsub(p, q);
                        double d2 = vdot(diff, diff);
                        if (d2 < best_d2) {
                            best_d2 = d2;
                            best_ti = ti;
                            best_feat = feat;
                            best_q = q;
                        }
                    }
                }
            }
        }
    }

    if (best_ti < 0) return max_search_mm + 1.0;

    const MeshTri *tr = &m->tris[best_ti];
    V3 np;
    if (best_feat == 6) np = tr->nf;
    else if (best_feat == 3) np = tr->ne[0];
    else if (best_feat == 4) np = tr->ne[1];
    else if (best_feat == 5) np = tr->ne[2];
    else np = m->vnorm_aw[tr->vi[best_feat]];

    double dist = sqrt(best_d2);
    double sgn = vdot(vsub(p, best_q), np) >= 0.0 ? 1.0 : -1.0;
    return sgn * dist;
}

/* --- Teeth: gum line, roots, calculated crowns --- */

typedef struct {
    char id[16];
    int arch;       /* 0 = upper, 1 = lower */
    int cls;        /* 0=CI, 1=LI, 2=C, 3=P1, 4=P2, 5=M1, 6=M2, 7=M3 */
    int scanned;    /* 1 = crown from the tooth scan, 0 = calculated crown */
    double cej[3];  /* neck centre in voxels, later centred on the scanned crown */
    double ew[3], ev[3], eu[3]; /* orthonormal: +eu=mesial, +ev=buccal, +ew=occlusal */
    double mp_o[3], mp_n[3];
    double dp_o[3], dp_n[3];
    double w_md, w_bl, h_mm;
    double furc_mm; /* neck to where the roots split, 0 = unknown */
    int n_roots;
    double roots[3][3];
    double bmin[3], bmax[3];

    /* Measured in the tooth scan */
    double w_max_ios;     /* occlusal/incisal tip height above cej (mm) */
    double w_gum_buc;     /* buccal gingival margin height above cej (mm) */
    double w_gum_lin;     /* lingual/palatal gingival margin height above cej (mm) */
    double r_gum_buc;     /* buccal enamel radius right at gingival margin (mm) */
    double r_gum_lin;     /* lingual enamel radius right at gingival margin (mm) */
    double u_min_ios;     /* distal enamel extent (mm, negative) */
    double u_max_ios;     /* mesial enamel extent (mm, positive) */
    double crest_buc;     /* anatomical alveolar bone crest height buccal (mm) */
    double crest_lin;     /* anatomical alveolar bone crest height lingual (mm) */
} Tooth;

static double tapered_capsule_mm(
    const double p[3], const double a[3], const double b[3],
    double ra, double rb
) {
    double pa[3] = { p[0]-a[0], p[1]-a[1], p[2]-a[2] };
    double ba[3] = { b[0]-a[0], b[1]-a[1], b[2]-a[2] };
    double l2 = dot3(ba, ba);
    double t = (l2 > 1e-9) ? clampd(dot3(pa, ba) / l2, 0.0, 1.0) : 0.0;
    double dx = pa[0] - ba[0]*t;
    double dy = pa[1] - ba[1]*t;
    double dz = pa[2] - ba[2]*t;
    double r = ra + (rb - ra) * t;
    return sqrt(dx*dx + dy*dy + dz*dz) - r;
}

/* Centre of the crown, gum line and enamel radii of a tooth, measured in the tooth scan */
static void calibrate_tooth_from_ios(Tooth *t, const IosMesh *m) {
    V3 cej = { t->cej[0]*SP, t->cej[1]*SP, t->cej[2]*SP };
    V3 eu = { t->eu[0], t->eu[1], t->eu[2] };
    V3 ev = { t->ev[0], t->ev[1], t->ev[2] };
    V3 ew = { t->ew[0], t->ew[1], t->ew[2] };

    /* Pass 1: Refine lateral center (du, dv) using mid-crown enamel surface (w in [3.0, 6.5] mm) */
    double buc_sum = 0, lin_sum = 0, mes_sum = 0, dis_sum = 0;
    int buc_n = 0, lin_n = 0, mes_n = 0, dis_n = 0;
    double u_lim = 0.55 * t->w_md + 0.8;
    double v_lim = 0.60 * t->w_bl + 1.5;

    for (int i = 0; i < m->nt; i++) {
        V3 dp = vsub(m->tris[i].c, cej);
        if (vdot(dp, dp) > 256.0) continue;
        double u = vdot(dp, eu), v = vdot(dp, ev), w = vdot(dp, ew);
        if (w < 3.0 || w > 6.5) continue;
        if (fabs(u) > u_lim || fabs(v) > v_lim) continue;
        double nv = vdot(m->tris[i].nf, ev);
        double nu = vdot(m->tris[i].nf, eu);
        if (fabs(u) < 0.35 * t->w_md) {
            if (v > 0.5 && nv > 0.45) { buc_sum += v; buc_n++; }
            if (v < -0.5 && nv < -0.45) { lin_sum += v; lin_n++; }
        }
        if (fabs(v) < 0.35 * t->w_bl) {
            if (u > 0.5 && nu > 0.35) { mes_sum += u; mes_n++; }
            if (u < -0.5 && nu < -0.35) { dis_sum += u; dis_n++; }
        }
    }
    double dv_shift = 0.0, du_shift = 0.0;
    if (buc_n >= 8 && lin_n >= 8) {
        double v_mid = 0.5 * (buc_sum / buc_n + lin_sum / lin_n);
        dv_shift = clampd(v_mid, -1.6, 1.6);
    }
    if (mes_n >= 5 && dis_n >= 5) {
        double u_mid = 0.5 * (mes_sum / mes_n + dis_sum / dis_n);
        du_shift = clampd(u_mid, -1.4, 1.4);
    }
    /* Shift the neck sideways so that crown and root share one axis */
    cej = vadd(cej, vadd(vscale(eu, du_shift), vscale(ev, dv_shift)));
    t->cej[0] = cej.x / SP;
    t->cej[1] = cej.y / SP;
    t->cej[2] = cej.z / SP;

    /* Pass 2: Bin buccal & lingual enamel profile from w=-2.0 to +12.5 mm (0.25 mm bins, 58 bins) */
    enum { NB = 58 };
    double bv_sum[NB]={0}, bnw_sum[NB]={0}, lv_sum[NB]={0}, lnw_sum[NB]={0};
    int b_cnt[NB]={0}, l_cnt[NB]={0};
    double w_max = 0.0;
    double u_min = -0.5 * t->w_md, u_max = 0.5 * t->w_md;

    for (int i = 0; i < m->nt; i++) {
        V3 dp = vsub(m->tris[i].c, cej);
        if (vdot(dp, dp) > 256.0) continue;
        double u = vdot(dp, eu), v = vdot(dp, ev), w = vdot(dp, ew);
        if (fabs(u) < 0.48 * t->w_md + 0.5 && fabs(v) < 0.58 * t->w_bl + 1.0) {
            if (w > w_max) w_max = w;
        }
        /* Track actual mesial/distal crown extents above gingival level */
        if (w >= 3.5 && fabs(v) < 0.52 * t->w_bl + 0.8 && fabs(u) < 0.65 * t->w_md + 1.5) {
            if (u < u_min) u_min = u;
            if (u > u_max) u_max = u;
        }
        if (fabs(u) < fmax(1.0, 0.25 * t->w_md)) {
            int bin = (int)floor((w + 2.0) / 0.25);
            if (bin >= 0 && bin < NB) {
                double nw = vdot(m->tris[i].nf, ew);
                if (v > 0.5 && v < 0.68 * t->w_bl + 2.5) { bv_sum[bin] += v; bnw_sum[bin] += nw; b_cnt[bin]++; }
                if (v < -0.5 && -v < 0.68 * t->w_bl + 2.5) { lv_sum[bin] += -v; lnw_sum[bin] += nw; l_cnt[bin]++; }
            }
        }
    }
    if (w_max < 5.0) w_max = t->h_mm;
    t->w_max_ios = w_max;
    t->u_min_ios = clampd(u_min, -0.62 * t->w_md - 1.0, -0.35 * t->w_md);
    t->u_max_ios = clampd(u_max,  0.35 * t->w_md,       0.62 * t->w_md + 1.0);

    /* Walk downward from w = min(4.25, 0.48*w_max) down to w = -1.25 to find the rolled gingival margin:
     * signature = sharp upward-facing gingival roll (nw > 0.36) AND/OR outward expansion (dr/dw < -0.18). */
    int top_bin = (int)floor((fmin(4.0, 0.45 * w_max) + 2.0) / 0.25);
    if (top_bin >= NB - 2) top_bin = NB - 3;

    double wg_b = -0.2, rg_b = 0.45 * t->w_bl;
    for (int b = top_bin; b >= 3; b--) {
        if (b_cnt[b] < 2) continue;
        double w = -2.0 + (b + 0.5) * 0.25;
        double nw = bnw_sum[b] / b_cnt[b];
        double r_cur = bv_sum[b] / b_cnt[b];
        double r_above = (b + 2 < NB && b_cnt[b + 2] >= 2) ? (bv_sum[b + 2] / b_cnt[b + 2]) : r_cur;
        /* Incisors widen towards the neck, so only an upward-facing shelf counts as gum */
        if (nw > 0.38 && w < 3.6) {
            wg_b = w + 0.35;
            /* Sample enamel radius 0.5-0.75 mm coronal to the sulcus */
            int be = b + 3; if (be >= NB) be = NB - 1;
            rg_b = (b_cnt[be] >= 2) ? (bv_sum[be] / b_cnt[be]) : r_above;
            break;
        }
        /* Secondary check: strong concavity (sulcus where r_cur > r_above + 0.35 mm and nw > 0.28) */
        if (nw > 0.28 && (r_cur - r_above) > 0.35 && w < 3.2) {
            wg_b = w + 0.35;
            rg_b = r_above;
            break;
        }
    }
    if (wg_b < 0.0) {
        /* No gum found, the gum line is low: read the enamel radius near w = 0.5 mm */
        int b0 = (int)floor((0.5 + 2.0) / 0.25);
        if (b0 >= 0 && b0 < NB && b_cnt[b0] >= 2) rg_b = bv_sum[b0] / b_cnt[b0];
        wg_b = 0.15;
    }

    double wg_l = -0.2, rg_l = 0.45 * t->w_bl;
    for (int b = top_bin; b >= 3; b--) {
        if (l_cnt[b] < 2) continue;
        double w = -2.0 + (b + 0.5) * 0.25;
        double nw = lnw_sum[b] / l_cnt[b];
        double r_cur = lv_sum[b] / l_cnt[b];
        double r_above = (b + 2 < NB && l_cnt[b + 2] >= 2) ? (lv_sum[b + 2] / l_cnt[b + 2]) : r_cur;
        if (nw > 0.40 && w < 3.8) {
            wg_l = w + 0.35;
            int be = b + 3; if (be >= NB) be = NB - 1;
            rg_l = (l_cnt[be] >= 2) ? (lv_sum[be] / l_cnt[be]) : r_above;
            break;
        }
        if (nw > 0.30 && (r_cur - r_above) > 0.35 && w < 3.4) {
            wg_l = w + 0.35;
            rg_l = r_above;
            break;
        }
    }
    if (wg_l < 0.0) {
        int b0 = (int)floor((0.5 + 2.0) / 0.25);
        if (b0 >= 0 && b0 < NB && l_cnt[b0] >= 2) rg_l = lv_sum[b0] / l_cnt[b0];
        wg_l = 0.30;
    }

    /* Sanity bounds on enamel radii right above gingival margin */
    t->w_gum_buc = clampd(wg_b, 0.15, 3.4);
    t->w_gum_lin = clampd(wg_l, 0.25, 3.6);
    t->r_gum_buc = clampd(rg_b, 0.34 * t->w_bl, 0.62 * t->w_bl);
    t->r_gum_lin = clampd(rg_l, 0.34 * t->w_bl, 0.62 * t->w_bl);

    /* The bone edge sits 1.25 mm below the gum line. 1.55 mm and more broke thin bone into pieces. */
    t->crest_buc = clampd(t->w_gum_buc - 1.25, -0.75, 1.35);
    t->crest_lin = clampd(t->w_gum_lin - 1.25, -0.75, 1.35);
}

/* Calculated crown with four cusps, only for teeth that the tooth scan does not show */
static double eval_wisdom_crown_sdf(const Tooth *t, double u, double v, double w) {
    double H = t->h_mm;
    double half_md = 0.5 * t->w_md;
    double half_bl = 0.5 * t->w_bl;
    double tn = clampd(w / H, 0.0, 1.0);
    double bulge = 0.82 + 0.22 * sin(PI * pow(tn, 0.75));
    double occl_taper = 1.0 - 0.10 * pow(tn, 2.4);
    double a = half_md * bulge * occl_taper;
    double b = half_bl * bulge * occl_taper;
    double un = u / fmax(a, 0.5);
    double vn = v / fmax(b, 0.5);

    double side_groove = 0.06 * smoothstep(0.30, 0.85, tn) * exp(-14.0 * un * un);
    double r_se = pow(pow(fabs(un), 3.0) + pow(fabs(vn), 3.0), 1.0 / 3.0) + side_groove;
    double d_lat = (r_se - 1.0) * fmin(a, b);

    double c_mb = 1.00 * exp(-((un - 0.44)*(un - 0.44)/0.26 + (vn - 0.44)*(vn - 0.44)/0.26));
    double c_db = 0.94 * exp(-((un + 0.44)*(un + 0.44)/0.26 + (vn - 0.42)*(vn - 0.42)/0.26));
    double c_ml = 0.96 * exp(-((un - 0.40)*(un - 0.40)/0.30 + (vn + 0.44)*(vn + 0.44)/0.26));
    double c_dl = 0.78 * exp(-((un + 0.42)*(un + 0.42)/0.28 + (vn + 0.42)*(vn + 0.42)/0.26));
    double m_ridge = 0.78 * exp(-pow((fabs(un) - 0.84) / 0.18, 2.0)) * exp(-0.8 * vn * vn);
    double cusp_h = fmax(fmax(c_mb, c_db), fmax(fmax(c_ml, c_dl), m_ridge));
    double c_fossa = 0.22 * exp(-(un*un/0.16 + vn*vn/0.16));
    double h_eff = H * (0.74 + 0.26 * cusp_h - c_fossa);
    double d_top = w - h_eff;
    double d_bot = -w - 0.6;
    return smax(d_lat, smax(d_top, d_bot, 0.5), 0.80);
}

/* Tapered roots (1 to 3) that rise smoothly into the neck */
static double eval_root_sdf(const Tooth *t, const double p_mm[3], double u, double v, double w) {
    double cej_mm[3] = { t->cej[0]*SP, t->cej[1]*SP, t->cej[2]*SP };
    /* A broad neck: 84% of the crown width, 93% of the enamel radius. Narrower necks look like cones. */
    double r_cej_u = (t->cls <= 2 ? 0.42 : 0.40) * t->w_md;
    double r_cej_v_buc = t->scanned ? clampd(0.93 * t->r_gum_buc, 0.35 * t->w_bl, 0.52 * t->w_bl) : 0.39 * t->w_bl;
    double r_cej_v_lin = t->scanned ? clampd(0.93 * t->r_gum_lin, 0.35 * t->w_bl, 0.52 * t->w_bl) : 0.39 * t->w_bl;
    double r_cej_v = 0.5 * (r_cej_v_buc + r_cej_v_lin);
    double v_off_cej = 0.5 * (r_cej_v_buc - r_cej_v_lin);

    /* Neck between w = 0 and the gum line */
    double w_contact_est = (t->arch == 1 && t->cls <= 2) ? 0.54 * t->w_max_ios
                         : ((t->cls <= 2) ? 0.42 * t->w_max_ios : 0.42 * t->w_max_ios);
    double d_cerv_shaft = 1e9;
    if (t->scanned && w >= -0.8 && w <= w_contact_est + 1.4) {
        double wg_v = (v >= 0.0) ? t->w_gum_buc : t->w_gum_lin;
        double tn_v = clampd(w / fmax(wg_v + 0.4, 0.8), 0.0, 1.0);
        double tn_u = clampd(w / fmax(w_contact_est, 1.8), 0.0, 1.0);
        double ru = r_cej_u + (0.47 * t->w_md - r_cej_u) * smoothstep(0.0, 1.0, tn_u);
        double rv_b = r_cej_v_buc + (t->r_gum_buc - r_cej_v_buc) * smoothstep(0.0, 1.0, tn_v);
        double rv_l = r_cej_v_lin + (t->r_gum_lin - r_cej_v_lin) * smoothstep(0.0, 1.0, tn_v);
        double rv = (v >= 0.0) ? rv_b : rv_l;
        double r_se = pow(pow(fabs(u / fmax(ru, 0.5)), 2.8) + pow(fabs(v / fmax(rv, 0.5)), 2.8), 1.0 / 2.8);
        double d_lat = (r_se - 1.0) * fmin(ru, rv);
        double d_w = fmax(w - (w_contact_est + 0.4), -w - 0.6);
        d_cerv_shaft = smax(d_lat, d_w, 0.45);
    }

    double d_sub = 1e9;
    if (t->n_roots <= 1) {
        double ap_mm[3] = { t->roots[0][0]*SP, t->roots[0][1]*SP, t->roots[0][2]*SP };
        double ba[3] = { ap_mm[0]-cej_mm[0], ap_mm[1]-cej_mm[1], ap_mm[2]-cej_mm[2] };
        double len = sqrt(dot3(ba, ba));
        if (len < 1.0) len = 10.0;
        double pa[3] = { p_mm[0]-cej_mm[0], p_mm[1]-cej_mm[1], p_mm[2]-cej_mm[2] };
        double s = clampd(dot3(pa, ba) / (len * len), 0.0, 1.0);
        double q[3] = { cej_mm[0] + ba[0]*s, cej_mm[1] + ba[1]*s, cej_mm[2] + ba[2]*s };
        double dp[3] = { p_mm[0]-q[0], p_mm[1]-q[1], p_mm[2]-q[2] };
        double du = dot3(dp, t->eu);
        double dv = dot3(dp, t->ev) - v_off_cej * (1.0 - s);
        double r_apex = (t->cls >= 5) ? 1.35 : 0.85;
        double taper = pow(1.0 - s, 0.72);
        double ru = r_apex + (r_cej_u - r_apex) * taper;
        double rv = r_apex + (r_cej_v - r_apex) * taper;
        double radial_norm = sqrt((du*du)/(ru*ru) + (dv*dv)/(rv*rv));
        double d_rad = (radial_norm - 1.0) * fmin(ru, rv);
        if (s <= 0.001 || s >= 0.999) {
            double axial_out = sqrt(dp[0]*dp[0] + dp[1]*dp[1] + dp[2]*dp[2]) - fmin(ru, rv);
            d_sub = fmax(d_rad, axial_out);
        } else {
            d_sub = d_rad;
        }
    } else {
        /* Multi-rooted tooth (2R / 3R) */
        double furc_len = 3.2;
        if (t->furc_mm > 0.0) furc_len = clampd(t->furc_mm, 2.2, 4.8);
        double trunk_end[3] = {
            cej_mm[0] - t->ew[0] * furc_len,
            cej_mm[1] - t->ew[1] * furc_len,
            cej_mm[2] - t->ew[2] * furc_len
        };
        double tn_tr = clampd(-w / furc_len, 0.0, 1.0);
        double ru_tr = r_cej_u * (1.0 - 0.08 * tn_tr);
        double rv_tr = r_cej_v * (1.0 - 0.08 * tn_tr);
        double v_adj = v - v_off_cej * (1.0 - tn_tr);
        double d_tr_lat = (sqrt((u*u)/(ru_tr*ru_tr) + (v_adj*v_adj)/(rv_tr*rv_tr)) - 1.0) * fmin(ru_tr, rv_tr);
        double d_tr_w = fmax(w - 0.5, -w - furc_len);
        double d_trunk = smax(d_tr_lat, d_tr_w, 0.6);

        double d_roots = 1e9;
        double r_start = (t->n_roots == 3) ? 2.15 : 2.35;
        double r_tip   = (t->n_roots == 3) ? 0.95 : 1.05;
        for (int k = 0; k < t->n_roots; k++) {
            double ap_mm[3] = { t->roots[k][0]*SP, t->roots[k][1]*SP, t->roots[k][2]*SP };
            double start[3] = {
                0.55 * trunk_end[0] + 0.45 * (ap_mm[0] - t->ew[0] * (dot3(ap_mm, t->ew) - dot3(trunk_end, t->ew))),
                0.55 * trunk_end[1] + 0.45 * (ap_mm[1] - t->ew[1] * (dot3(ap_mm, t->ew) - dot3(trunk_end, t->ew))),
                0.55 * trunk_end[2] + 0.45 * (ap_mm[2] - t->ew[2] * (dot3(ap_mm, t->ew) - dot3(trunk_end, t->ew)))
            };
            double dk = tapered_capsule_mm(p_mm, start, ap_mm, r_start, r_tip);
            d_roots = (k == 0) ? dk : smin(d_roots, dk, 1.1);
        }
        d_sub = smin(d_trunk, d_roots, 1.2);
    }

    if (t->scanned && d_cerv_shaft < 1e8) {
        return smin(d_sub, d_cerv_shaft, 0.65);
    }
    return d_sub;
}

/* Signed distance to one tooth: scanned crown above the gum line, calculated root below it.
 * Gum, palate and papillae of the tooth scan are cut away. */
static double eval_hybrid_tooth(
    const Tooth *t, const IosMesh *ios, double gx, double gy, double gz,
    double *out_u, double *out_v, double *out_w, double *out_root_sdf,
    double *cached_ios_sdf, int *has_ios_sdf
) {
    double p_mm[3] = { gx * SP, gy * SP, gz * SP };
    double dp_mm[3] = { (gx - t->cej[0])*SP, (gy - t->cej[1])*SP, (gz - t->cej[2])*SP };
    double u = dot3(dp_mm, t->eu);
    double v = dot3(dp_mm, t->ev);
    double w = dot3(dp_mm, t->ew);
    if (out_u) *out_u = u;
    if (out_v) *out_v = v;
    if (out_w) *out_w = w;

    double d_root = eval_root_sdf(t, p_mm, u, v, w);
    if (out_root_sdf) *out_root_sdf = d_root;

    /* Voronoi signed distances to mesial & distal neighbor planes (positive = inside this tooth's cell) */
    double dm_mm = ((gx - t->mp_o[0])*t->mp_n[0]
                  + (gy - t->mp_o[1])*t->mp_n[1]
                  + (gz - t->mp_o[2])*t->mp_n[2]) * SP;
    double dd_mm = ((gx - t->dp_o[0])*t->dp_n[0]
                  + (gy - t->dp_o[1])*t->dp_n[1]
                  + (gz - t->dp_o[2])*t->dp_n[2]) * SP;

    /* Not in the tooth scan: calculated crown and root */
    if (!t->scanned) {
        double d_crown = eval_wisdom_crown_sdf(t, u, v, w);
        double d_raw = smin(d_crown, d_root, 0.85);
        double d_vor = smax(0.55 - dm_mm, 0.55 - dd_mm, 0.50);
        return smax(d_raw, d_vor, 0.55);
    }

    /* In the tooth scan */
    /* Heights of the contacts. Lower incisors have tall narrow papillae, upper teeth short ones. */
    double w_contact = (t->arch == 1 && t->cls <= 2) ? (0.54 * t->w_max_ios)
                     : ((t->cls <= 2) ? (0.42 * t->w_max_ios) : (0.44 * t->w_max_ios));
    double s_bv = smoothstep(-1.5, 1.5, v);
    double w_g_base = t->w_gum_lin * (1.0 - s_bv) + t->w_gum_buc * s_bv;
    double un = fabs(u) / fmax(0.5 * t->w_md, 1.0);
    /* Gum line: flat over the middle 60% of the crown, rising only at the papillae. A cut across the
     * middle of the crown would turn broad incisors into cones. */
    double max_pap_rise = (t->arch == 1 && t->cls <= 2) ? fmax(1.8, w_contact - w_g_base)
                        : ((t->cls <= 2) ? 1.85 : 1.40);
    double papilla_rise = max_pap_rise * pow(smoothstep(0.58, 0.98, un), 1.5);
    double w_g = w_g_base + papilla_rise;

    /* Root only */
    if (w < w_g - 0.9) {
        double d_vor_root = smax(0.52 - dm_mm, 0.52 - dd_mm, 0.45);
        return smax(d_root, d_vor_root, 0.45);
    }

    /* Envelope that keeps all enamel and cuts away palate, cheek and gum */
    double above_g = w - w_g_base;
    double rad_flare = 0.40 + 2.40 * smoothstep(-0.2, 1.6, above_g);
    double r_buc_lim = t->r_gum_buc + rad_flare;
    double r_lin_lim = t->r_gum_lin + rad_flare;
    double d_buc = v - r_buc_lim;
    double d_lin = -v - r_lin_lim;

    double d_u_hi = u - (t->u_max_ios + 1.4);
    double d_u_lo = (t->cls == 6) ? ((t->u_min_ios - 0.4) - u) : ((t->u_min_ios - 1.4) - u);
    double d_w_top = w - (t->w_max_ios + 1.6);

    /* Separate neighbours only inside the papilla, so that real contacts stay */
    double cerv_weight = 1.0 - smoothstep(w_contact - 1.0, w_contact + 0.3, w);
    double d_vor = -10.0;
    if (cerv_weight > 0.001) {
        double t_pap = smoothstep(0.0, fmax(1.0, w_contact - 0.8), w);
        /* 0.52 mm of bone between roots, 0.24 mm in the papilla */
        double inset_c = 0.52 * (1.0 - t_pap) + 0.24 * t_pap;
        double d_vor_raw = smax(inset_c - dm_mm, inset_c - dd_mm, 0.30);
        d_vor = d_vor_raw - (1.0 - cerv_weight) * 4.5;
    }
    if (t->cls == 6) {
        double d_dist_m3 = 0.45 - dd_mm;
        if (d_dist_m3 > d_vor) d_vor = d_dist_m3;
    }

    double d_env = fmax(fmax(d_buc, d_lin), fmax(fmax(d_u_hi, d_u_lo), fmax(d_w_top, d_vor)));
    if (d_env > 1.8 && d_root > 1.8) {
        return fmin(d_env, d_root);
    }

    /* The search radius must exceed half the thickness of a molar, or its middle turns into air */
    double d_ios;
    if (*has_ios_sdf) {
        d_ios = *cached_ios_sdf;
    } else {
        d_ios = eval_ios_sdf(ios, (V3){p_mm[0], p_mm[1], p_mm[2]}, 9.0);
        *cached_ios_sdf = d_ios;
        *has_ios_sdf = 1;
    }

    double d_crown_ios = smax(d_ios, d_env, 0.25);

    /* Blend crown into root around the gum line */
    double alpha = smoothstep(w_g - 0.9, w_g + 0.5, w);
    if (alpha >= 0.999) {
        return d_crown_ios;
    }
    double d_vor_root = smax(0.52 - dm_mm, 0.52 - dd_mm, 0.45);
    double d_root_sep = smax(d_root, d_vor_root, 0.45);
    return (1.0 - alpha) * d_root_sep + alpha * d_crown_ios;
}

/* --- Files of maskctl exec --- */

static uint16_t *read_npy_u16(const char *path, int shape[3]) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    unsigned char pre[10];
    if (fread(pre, 1, 10, f) != 10) exit(1);
    uint32_t hlen = (uint32_t)(pre[8] | (pre[9] << 8));
    if (pre[6] >= 2) {
        unsigned char b2[2];
        if (fread(b2, 1, 2, f) != 2) exit(1);
        hlen |= ((uint32_t)b2[0] << 16) | ((uint32_t)b2[1] << 24);
    }
    char *hdr = (char *)malloc(hlen + 1);
    if (fread(hdr, 1, hlen, f) != hlen) exit(1);
    hdr[hlen] = '\0';
    char *sp = strstr(hdr, "'shape'");
    if (!sp) sp = strstr(hdr, "\"shape\"");
    char *lp = sp ? strchr(sp, '(') : NULL;
    if (!lp || sscanf(lp, "(%d, %d, %d", &shape[0], &shape[1], &shape[2]) != 3) {
        fprintf(stderr, "failed parsing shape: %s\n", hdr); exit(1);
    }
    free(hdr);
    size_t n = (size_t)shape[0] * shape[1] * shape[2];
    uint16_t *buf = (uint16_t *)malloc(n * sizeof(uint16_t));
    if (fread(buf, sizeof(uint16_t), n, f) != n) exit(1);
    fclose(f);
    return buf;
}

static void write_npy_u16(const char *path, const int shape[3], const uint16_t *buf) {
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); exit(1); }
    char dict[256];
    int dlen = snprintf(dict, sizeof(dict),
        "{'descr': '<u2', 'fortran_order': False, 'shape': (%d, %d, %d), }",
        shape[0], shape[1], shape[2]);
    int total_hdr = 10 + dlen + 1;
    int pad = (64 - (total_hdr % 64)) % 64;
    uint16_t hlen = (uint16_t)(dlen + pad + 1);
    unsigned char pre[10] = { 0x93,'N','U','M','P','Y', 1, 0, (unsigned char)(hlen & 0xff), (unsigned char)(hlen >> 8) };
    fwrite(pre, 1, 10, f);
    fwrite(dict, 1, (size_t)dlen, f);
    for (int i = 0; i < pad; i++) fputc(' ', f);
    fputc('\n', f);
    size_t n = (size_t)shape[0] * shape[1] * shape[2];
    fwrite(buf, sizeof(uint16_t), n, f);
    fclose(f);
}

static double *read_triple(const char *txt, const char *key, double v[3]) {
    const char *p = strstr(txt, key);
    const char *lb = p ? strchr(p, '[') : NULL;
    if (!lb || sscanf(lb, "[ %lf , %lf , %lf", &v[0], &v[1], &v[2]) != 3) {
        fprintf(stderr, "no %s in MASKCTL_META\n", key); exit(1);
    }
    return v;
}

static void read_meta(const char *path, int origin[3]) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    static char txt[1 << 20];
    size_t n = fread(txt, 1, sizeof(txt) - 1, f);
    txt[n] = '\0';
    fclose(f);
    double v[3];
    read_triple(txt, "\"origin_ijk\"", v);
    for (int a = 0; a < 3; a++) origin[a] = (int)v[a];
    read_triple(txt, "\"spacing_mm\"", v);
    if (fabs(v[0] - v[1]) > 1e-3 || fabs(v[0] - v[2]) > 1e-3) {
        fprintf(stderr, "voxels must be cubes\n"); exit(1);
    }
    SP = v[0];
}

/* --- Main --- */

int main(int argc, char **argv) {
    if (argc < 6) {
        fprintf(stderr, "usage: fuse_teeth teeth.txt upper.stl xf_upper.txt lower.stl xf_lower.txt\n");
        return 2;
    }
    const char *params_path = argv[1];
    const char *u_stl_path  = argv[2];
    const char *u_xf_path   = argv[3];
    const char *l_stl_path  = argv[4];
    const char *l_xf_path   = argv[5];

    const char *roi_in   = getenv("MASKCTL_ROI_IN");
    const char *roi_out  = getenv("MASKCTL_ROI_OUT");
    const char *meta_path = getenv("MASKCTL_META");
    if (!roi_in || !roi_out || !meta_path) {
        fprintf(stderr, "must be run via maskctl exec\n");
        return 2;
    }

    int shape[3], origin[3];
    read_meta(meta_path, origin);
    IosMesh u_ios = load_ios_mesh(u_stl_path, u_xf_path, 1.6);
    IosMesh l_ios = load_ios_mesh(l_stl_path, l_xf_path, 1.6);

    FILE *pf = fopen(params_path, "r");
    if (!pf) { perror(params_path); return 1; }
    Tooth teeth[64];
    int nt = 0;
    char line[2048];

    printf("tooth height gum_buccal gum_lingual bone_buccal bone_lingual\n");
    while (fgets(line, sizeof(line), pf)) {
        if (line[0] == '#' || strspn(line, " \t\r\n") == strlen(line)) continue;
        if (nt == 64) { fprintf(stderr, "too many teeth\n"); return 1; }
        Tooth t;
        memset(&t, 0, sizeof(t));
        double la[3], bn[3], mt[3];
        if (sscanf(line,
            "%15s %d %d %d %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf "
            "%lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %d "
            "%lf %lf %lf %lf %lf %lf %lf %lf %lf",
            t.id, &t.arch, &t.cls, &t.scanned,
            &t.cej[0], &t.cej[1], &t.cej[2],
            &la[0], &la[1], &la[2],
            &bn[0], &bn[1], &bn[2],
            &mt[0], &mt[1], &mt[2],
            &t.mp_o[0], &t.mp_o[1], &t.mp_o[2],
            &t.mp_n[0], &t.mp_n[1], &t.mp_n[2],
            &t.dp_o[0], &t.dp_o[1], &t.dp_o[2],
            &t.dp_n[0], &t.dp_n[1], &t.dp_n[2],
            &t.w_md, &t.w_bl, &t.h_mm, &t.furc_mm, &t.n_roots,
            &t.roots[0][0], &t.roots[0][1], &t.roots[0][2],
            &t.roots[1][0], &t.roots[1][1], &t.roots[1][2],
            &t.roots[2][0], &t.roots[2][1], &t.roots[2][2]) != 42) {
            fprintf(stderr, "cannot read this line of %s: %s", params_path, line);
            return 1;
        }
        /* ew = long axis, eu = mesial, ev = buccal */
        memcpy(t.ew, la, sizeof(la)); norm3(t.ew);
        double d_mw = dot3(mt, t.ew);
        for (int a=0; a<3; a++) t.eu[a] = mt[a] - d_mw * t.ew[a];
        norm3(t.eu);
        double d_bw = dot3(bn, t.ew), d_bu = dot3(bn, t.eu);
        for (int a=0; a<3; a++) t.ev[a] = bn[a] - d_bw * t.ew[a] - d_bu * t.eu[a];
        norm3(t.ev);

        if (t.scanned) {
            calibrate_tooth_from_ios(&t, t.arch == 0 ? &u_ios : &l_ios);
            printf("%s %.1f %.1f %.1f %.1f %.1f\n", t.id, t.w_max_ios, t.w_gum_buc, t.w_gum_lin, t.crest_buc, t.crest_lin);
        } else {
            t.w_max_ios = t.h_mm;
            t.crest_buc = -0.8;
            t.crest_lin = -0.8;
        }

        /* Box around crown, roots and bone, to skip far voxels */
        double pad = 12.8 / SP;
        for (int a=0; a<3; a++) {
            t.bmin[a] = t.cej[a] - pad;
            t.bmax[a] = t.cej[a] + pad;
            double oc = t.cej[a] + t.ew[a] * ((t.w_max_ios + 2.0) / SP);
            if (oc - 6.4 / SP < t.bmin[a]) t.bmin[a] = oc - 6.4 / SP;
            if (oc + 6.4 / SP > t.bmax[a]) t.bmax[a] = oc + 6.4 / SP;
            for (int r=0; r<t.n_roots; r++) {
                if (t.roots[r][a] - 5.6 / SP < t.bmin[a]) t.bmin[a] = t.roots[r][a] - 5.6 / SP;
                if (t.roots[r][a] + 5.6 / SP > t.bmax[a]) t.bmax[a] = t.roots[r][a] + 5.6 / SP;
            }
        }
        teeth[nt++] = t;
    }
    fclose(pf);

    uint16_t *in = read_npy_u16(roi_in, shape);
    size_t total = (size_t)shape[0] * shape[1] * shape[2];
    uint16_t *out = (uint16_t *)malloc(total * sizeof(uint16_t));
    memcpy(out, in, total * sizeof(uint16_t));

    int sx = shape[0], sy = shape[1], sz = shape[2];

    /* Voxels next to the maxillary sinus, where roots need a cover of bone */
    uint8_t *near_sinus = (uint8_t *)calloc(total, 1);
    for (int x = 0; x < sx; x++) {
        for (int y = 0; y < sy; y++) {
            for (int z = 0; z < sz; z++) {
                if (in[((size_t)x * sy + y) * sz + z] == SINUS) {
                    for (int dx = -1; dx <= 1; dx++) {
                        int nx = x + dx; if (nx < 0 || nx >= sx) continue;
                        for (int dy = -1; dy <= 1; dy++) {
                            int ny = y + dy; if (ny < 0 || ny >= sy) continue;
                            for (int dz = -1; dz <= 1; dz++) {
                                int nz = z + dz; if (nz < 0 || nz >= sz) continue;
                                near_sinus[((size_t)nx * sy + ny) * sz + nz] = 1;
                            }
                        }
                    }
                }
            }
        }
    }

    long cnt_u = 0, cnt_l = 0, cnt_col = 0;
    long cnt_bone_u_add = 0, cnt_bone_l_add = 0;
    long cnt_bone_u_trim = 0, cnt_bone_l_trim = 0;

    #pragma omp parallel for schedule(dynamic, 2) \
        reduction(+:cnt_u,cnt_l,cnt_col,cnt_bone_u_add,cnt_bone_l_add,cnt_bone_u_trim,cnt_bone_l_trim)
    for (int x = 0; x < sx; x++) {
        double gx = (double)(origin[0] + x);
        for (int y = 0; y < sy; y++) {
            double gy = (double)(origin[1] + y);
            for (int z = 0; z < sz; z++) {
                size_t idx = ((size_t)x * sy + y) * sz + z;
                uint16_t old = in[idx];
                /* Never touch the sinuses or any other label */
                if (old != 0 && old != JAW && old != LOWER && old != SKULL && old != UPPER) continue;

                double gz = (double)(origin[2] + z);

                /* Evaluate upper arch (arch=0) and lower arch (arch=1) separately */
                double best_d[2] = { 1e9, 1e9 };
                double best_u[2] = { 0, 0 }, best_v[2] = { 0, 0 }, best_w[2] = { 0, 0 };
                int best_ti[2] = { -1, -1 };
                double collar_sdf[2] = { 1e9, 1e9 };

                double ios_cache[2] = { 0.0, 0.0 };
                int has_ios[2] = { 0, 0 };

                for (int ti = 0; ti < nt; ti++) {
                    const Tooth *t = &teeth[ti];
                    if (gx < t->bmin[0] || gx > t->bmax[0] ||
                        gy < t->bmin[1] || gy > t->bmax[1] ||
                        gz < t->bmin[2] || gz > t->bmax[2]) continue;

                    int a = t->arch;
                    double u, v, w, d_root;
                    double dt = eval_hybrid_tooth(
                        t, a == 0 ? &u_ios : &l_ios, gx, gy, gz,
                        &u, &v, &w, &d_root, &ios_cache[a], &has_ios[a]
                    );
                    if (dt < best_d[a]) {
                        best_d[a] = dt;
                        best_u[a] = u; best_v[a] = v; best_w[a] = w;
                        best_ti[a] = ti;
                    }

                    /* Bone around the roots: thin at the edge, about 1.2 mm further down, blended between
                     * neighbours so that it does not form ribs */
                    double s_bv = smoothstep(-1.5, 1.5, v);
                    double cr_base = t->crest_lin * (1.0 - s_bv) + t->crest_buc * s_bv;
                    double un = fabs(u) / fmax(0.5 * t->w_md, 1.0);
                    double sc_amp = (t->arch == 1 && t->cls <= 2) ? 2.10 : 1.75;
                    double scallop = t->scanned ? (sc_amp * smoothstep(0.45, 0.96, un)) : 0.0;
                    double crest_local = cr_base + scallop;

                    if (w <= crest_local + 1.2) {
                        double depth_below = crest_local - w;
                        /* Thick enough to leave no pinholes */
                        double coat = 0.32 + 0.85 * smoothstep(0.0, 2.8, depth_below);
                        coat += 0.50 * smoothstep(0.38, 0.90, un) * smoothstep(0.0, 2.0, depth_below);
                        if (t->arch == 1 && t->cls <= 2 && v > 0.0) {
                            coat += 0.22 * smoothstep(0.0, 2.4, depth_below);
                        }
                        double d_c_rad = d_root - coat;
                        double d_c_top = w - crest_local;
                        double dc = smax(d_c_rad, d_c_top, 0.70);
                        collar_sdf[a] = (collar_sdf[a] > 1e8) ? dc : smin(collar_sdf[a], dc, 3.4);
                    }
                }

                /* 1. Teeth. Where both arches claim a voxel, the deeper one wins. */
                int in_u = (best_d[0] <= 0.0);
                int in_l = (best_d[1] <= 0.0);
                if (in_u || in_l) {
                    int win_arch;
                    if (in_u && in_l) {
                        cnt_col++;
                        win_arch = (best_d[0] < best_d[1]) ? 0 : 1;
                    } else {
                        win_arch = in_u ? 0 : 1;
                    }
                    if (win_arch == 0) {
                        if (near_sinus[idx] && best_w[0] < -1.0) {
                            out[idx] = SKULL; /* keep one voxel of bone between a root and the sinus */
                            cnt_bone_u_add++;
                        } else {
                            out[idx] = UPPER;
                            cnt_u++;
                        }
                    } else {
                        out[idx] = LOWER;
                        cnt_l++;
                    }
                    continue;
                }

                /* 2. Old tooth voxels outside the new teeth become bone or air */
                if (old == UPPER || old == LOWER) {
                    int a = (old == UPPER) ? 0 : 1;
                    uint16_t bone_lbl = (a == 0) ? SKULL : JAW;
                    if (best_ti[a] >= 0) {
                        const Tooth *t = &teeth[best_ti[a]];
                        double s_bv = smoothstep(-1.5, 1.5, best_v[a]);
                        double cr_base = t->crest_lin * (1.0 - s_bv) + t->crest_buc * s_bv;
                        double un = fabs(best_u[a]) / fmax(0.5 * t->w_md, 1.0);
                        double crest_local = cr_base + (t->scanned ? 1.45 * smoothstep(0.40, 0.95, un) : 0.0);
                        if (best_w[a] <= crest_local || collar_sdf[a] <= 0.0) {
                            out[idx] = bone_lbl;
                            if (a == 0) cnt_bone_u_add++; else cnt_bone_l_add++;
                        } else {
                            out[idx] = 0;
                        }
                    } else {
                        out[idx] = 0;
                    }
                    continue;
                }

                /* 3. Bone around the roots */
                if (old == 0) {
                    if (collar_sdf[0] <= 0.0 && (collar_sdf[1] > 0.0 || collar_sdf[0] <= collar_sdf[1])) {
                        out[idx] = SKULL;
                        cnt_bone_u_add++;
                        continue;
                    }
                    if (collar_sdf[1] <= 0.0) {
                        out[idx] = JAW;
                        cnt_bone_l_add++;
                        continue;
                    }
                }

                /* 4. Remove old bone that hangs over the crowns */
                if (old == SKULL && best_ti[0] >= 0) {
                    const Tooth *t = &teeth[best_ti[0]];
                    if (t->scanned && best_d[0] < 1.8) {
                        double s_bv = smoothstep(-1.5, 1.5, best_v[0]);
                        double cr_base = t->crest_lin * (1.0 - s_bv) + t->crest_buc * s_bv;
                        double un = fabs(best_u[0]) / fmax(0.5 * t->w_md, 1.0);
                        double crest_local = cr_base + 1.45 * smoothstep(0.40, 0.95, un);
                        if (best_w[0] > crest_local + 0.70) {
                            out[idx] = 0;
                            cnt_bone_u_trim++;
                        }
                    }
                } else if (old == JAW && best_ti[1] >= 0) {
                    const Tooth *t = &teeth[best_ti[1]];
                    if (t->scanned && best_d[1] < 1.8) {
                        double s_bv = smoothstep(-1.5, 1.5, best_v[1]);
                        double cr_base = t->crest_lin * (1.0 - s_bv) + t->crest_buc * s_bv;
                        double un = fabs(best_u[1]) / fmax(0.5 * t->w_md, 1.0);
                        double crest_local = cr_base + 1.45 * smoothstep(0.40, 0.95, un);
                        if (best_w[1] > crest_local + 0.70) {
                            out[idx] = 0;
                            cnt_bone_l_trim++;
                        }
                    }
                }
            }
        }
    }

    write_npy_u16(roi_out, shape, out);
    printf("teeth_upper=%ld teeth_lower=%ld occl_ties=%ld | skull(+%ld,-%ld) mandible(+%ld,-%ld)\n",
           cnt_u, cnt_l, cnt_col, cnt_bone_u_add, cnt_bone_u_trim, cnt_bone_l_add, cnt_bone_l_trim);

    free(near_sinus);
    free(in);
    free(out);
    return 0;
}
