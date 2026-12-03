"""
HAND-X hand visualizer (drop-in replacement).

Public API (unchanged):
    HandVisualizer().create_hand(angles) -> plotly.graph_objects.Figure
    angles = [Thumb, Index, Middle, Ring, Pinky], each 0..90 degrees.

Design notes
------------
* Every finger is a real kinematic chain:
      MCP pivot -> proximal -> PIP pivot -> middle -> DIP pivot -> distal
  Each pivot sits on the joint axis (not the mesh centre), and every
  child segment is transformed by its parent's matrix, so nothing floats.
* The palm is a thin, bevelled plate. Fingers pivot ABOVE its top edge, so
  curled fingers sweep in FRONT of the palm face and stay visible.
* Joint limits and coupling follow a human hand:
      MCP 0-90, PIP 0-100, DIP 0-70 (DIP driven by PIP, ~2/3 coupling).
* Geometry is merged per colour, so the figure is only a handful of
  Mesh3d traces (fast to re-render in Streamlit).

Local frame used for modelling (right-handed):
    +x across the palm, +y along the fingers, +z out of the palm face.
Converted to Plotly axes (x, -z, y) so Plotly's z is "up".
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
SHELL = "#c4c8ce"       # light armour plates
SHELL_DARK = "#9aa0a8"  # shaded plates
JOINT = "#1d1f23"       # joint modules / inner mechanics
BEARING = "#6b7078"     # bearing rings
GOLD = "#d4a24c"        # accent ring
BG = "#0f141c"

# --------------------------------------------------------------------------
# Joint limits (degrees)
# --------------------------------------------------------------------------
MCP_MAX = 90.0
PIP_MAX = 100.0
DIP_MAX = 70.0


# --------------------------------------------------------------------------
# Matrix helpers
# --------------------------------------------------------------------------
def _T(x=0.0, y=0.0, z=0.0):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def _Rx(deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def _Ry(deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def _Rz(deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def _apply(M, V):
    return V @ M[:3, :3].T + M[:3, 3]


# --------------------------------------------------------------------------
# Mesh primitives (return vertices Nx3, faces Mx3)
# --------------------------------------------------------------------------
def _loft(rings, seg=20, cap_start=True, cap_end=True):
    """
    Loft a rounded-square cross-section along +y.
    rings: list of (y, width, depth, squareness) ; squareness 2=ellipse, 4=squarish.
    """
    t = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    verts, faces = [], []
    for (y, w, d, n) in rings:
        e = 2.0 / n
        x = (w / 2) * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** e
        z = (d / 2) * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** e
        verts.append(np.column_stack([x, np.full(seg, y), z]))
    k = len(rings)
    for r in range(k - 1):
        for i in range(seg):
            a = r * seg + i
            b = r * seg + (i + 1) % seg
            c = (r + 1) * seg + i
            d_ = (r + 1) * seg + (i + 1) % seg
            faces += [(a, b, c), (b, d_, c)]
    V = np.vstack(verts)
    F = list(faces)
    if cap_start:
        ci = len(V)
        V = np.vstack([V, [0, rings[0][0], 0]])
        F += [(ci, (i + 1) % seg, i) for i in range(seg)]
    if cap_end:
        ci = len(V)
        V = np.vstack([V, [0, rings[-1][0], 0]])
        base = (k - 1) * seg
        F += [(ci, base + i, base + (i + 1) % seg) for i in range(seg)]
    return V, np.array(F)


def _phalanx(length, width, depth, taper=0.88, tip=False, seg=20):
    """Armoured finger segment: slim chamfered body, rounded when `tip`."""
    y0, y1 = 0.075, length - 0.05
    L = y1 - y0
    rings = [
        (y0, width * 0.80, depth * 0.80, 3.0),
        (y0 + 0.12 * L, width, depth, 3.6),
        (y0 + 0.80 * L, width * taper, depth * taper, 3.6),
    ]
    if tip:
        rings += [
            (y1 - 0.10 * L, width * taper * 0.92, depth * taper * 0.92, 3.0),
            (y1 + 0.02, width * taper * 0.55, depth * taper * 0.55, 2.4),
            (y1 + 0.045, width * taper * 0.20, depth * taper * 0.20, 2.0),
        ]
    else:
        rings += [(y1, width * taper * 0.85, depth * taper * 0.85, 3.0)]
    return _loft(rings, seg)


def _cylinder_x(radius, length, seg=24):
    """Cylinder whose axis is the local X axis, centred at the origin."""
    t = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.column_stack([np.zeros(seg), radius * np.cos(t), radius * np.sin(t)])
    a = ring + [-length / 2, 0, 0]
    b = ring + [length / 2, 0, 0]
    V = np.vstack([a, b, [-length / 2, 0, 0], [length / 2, 0, 0]])
    F = []
    for i in range(seg):
        j = (i + 1) % seg
        F += [(i, j, seg + i), (j, seg + j, seg + i)]
        F += [(2 * seg, j, i), (2 * seg + 1, seg + i, seg + j)]
    return V, np.array(F)


def _cylinder_y(radius, length, y0=0.0, seg=28):
    """Cylinder whose axis is the local Y axis, from y0 to y0+length."""
    t = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.column_stack([radius * np.cos(t), np.zeros(seg), radius * np.sin(t)])
    a = ring + [0, y0, 0]
    b = ring + [0, y0 + length, 0]
    V = np.vstack([a, b, [0, y0, 0], [0, y0 + length, 0]])
    F = []
    for i in range(seg):
        j = (i + 1) % seg
        F += [(i, j, seg + i), (j, seg + j, seg + i)]
        F += [(2 * seg, j, i), (2 * seg + 1, seg + i, seg + j)]
    return V, np.array(F)


def _stack_poly(poly, layers):
    """
    Extrude a convex 2D outline through (z, scale) layers -> bevelled plate.
    poly: Nx2 points; layers: list of (z, scale about centroid).
    """
    poly = np.asarray(poly, float)
    c = poly.mean(axis=0)
    n = len(poly)
    verts = []
    for z, s in layers:
        p = c + (poly - c) * s
        verts.append(np.column_stack([p, np.full(n, z)]))
    V = np.vstack(verts)
    F = []
    for r in range(len(layers) - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b = r * n + i, r * n + j
            c2, d = (r + 1) * n + i, (r + 1) * n + j
            F += [(a, b, c2), (b, d, c2)]
    ci0 = len(V)
    zb, zt = layers[0][0], layers[-1][0]
    V = np.vstack([V, [c[0], c[1], zb], [c[0], c[1], zt]])
    top = (len(layers) - 1) * n
    for i in range(n):
        j = (i + 1) % n
        F += [(ci0, j, i), (ci0 + 1, top + i, top + j)]
    return V, np.array(F)


def _box(cx, cy, cz, sx, sy, sz):
    x, y, z = sx / 2, sy / 2, sz / 2
    V = np.array(
        [[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z],
         [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]]
    ) + [cx, cy, cz]
    F = np.array(
        [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (2, 3, 7), (2, 7, 6), (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    )
    return V, F


# --------------------------------------------------------------------------
# Scene builder: accumulates geometry per colour
# --------------------------------------------------------------------------
class _Scene:
    def __init__(self):
        self.parts = {}

    def add(self, color, V, F, M=None):
        if M is not None:
            V = _apply(M, V)
        bucket = self.parts.setdefault(color, [[], [], 0])
        bucket[0].append(V)
        bucket[1].append(F + bucket[2])
        bucket[2] += len(V)

    def traces(self):
        out = []
        for color, (vs, fs, _) in self.parts.items():
            V = np.vstack(vs)
            F = np.vstack(fs)
            # model frame (x, y, z) -> plotly (x, -z, y)
            x, y, z = V[:, 0], -V[:, 2], V[:, 1]
            out.append(
                go.Mesh3d(
                    x=x, y=y, z=z,
                    i=F[:, 0], j=F[:, 1], k=F[:, 2],
                    color=color,
                    flatshading=False,
                    lighting=dict(ambient=0.45, diffuse=0.85, specular=0.55,
                                  roughness=0.35, fresnel=0.25),
                    lightposition=dict(x=-150, y=-300, z=250),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
        return out


# --------------------------------------------------------------------------
# Hand description
# --------------------------------------------------------------------------
# name: (x position on palm, [L1, L2, L3], width, depth)
FINGER_SPECS = {
    "Index":  (-0.345, [0.56, 0.34, 0.27], 0.205, 0.17),
    "Middle": (-0.115, [0.63, 0.38, 0.29], 0.210, 0.175),
    "Ring":   (0.115,  [0.58, 0.35, 0.28], 0.200, 0.17),
    "Pinky":  (0.335,  [0.46, 0.27, 0.23], 0.175, 0.15),
}

PALM_OUTLINE = [
    (-0.50, 0.00), (0.50, 0.00), (0.49, -0.55), (0.40, -0.92),
    (0.22, -1.08), (-0.22, -1.08), (-0.44, -0.80), (-0.52, -0.40),
]
PALM_BACK = -0.15
PALM_FRONT = 0.15
KNUCKLE_Z = 0.06   # finger pivot depth: slightly behind the palm face plane


class HandVisualizer:
    """Builds the 3D robotic hand for a list of 5 finger angles (0-90)."""

    FINGER_ORDER = ["Thumb", "Index", "Middle", "Ring", "Pinky"]

    # ---- public --------------------------------------------------------
    def create_hand(self, angles):
        angles = self._sanitize(angles)
        scene = _Scene()
        self._build_wrist_and_palm(scene)
        self._build_thumb(scene, angles[0])
        for name, a in zip(self.FINGER_ORDER[1:], angles[1:]):
            self._build_finger(scene, name, a)
        return self._figure(scene)

    # ---- helpers -------------------------------------------------------
    @staticmethod
    def _sanitize(angles):
        out = []
        for a in list(angles)[:5]:
            try:
                out.append(float(np.clip(float(a), 0.0, 90.0)))
            except (TypeError, ValueError):
                out.append(0.0)
        while len(out) < 5:
            out.append(0.0)
        return out

    @staticmethod
    def finger_joint_angles(slider):
        """slider 0-90 -> (MCP, PIP, DIP) with limits and PIP/DIP coupling."""
        k = slider / 90.0
        mcp = MCP_MAX * k
        pip = min(PIP_MAX, PIP_MAX * k)
        dip = min(DIP_MAX, (2.0 / 3.0) * pip)
        return mcp, pip, dip

    # ---- palm / wrist ----------------------------------------------------
    def _build_wrist_and_palm(self, s):
        # Palm base plate (dark inner chassis) + light bevelled shell
        V, F = _stack_poly(PALM_OUTLINE,
                           [(PALM_BACK, 0.90), (PALM_BACK + 0.04, 1.0),
                            (PALM_FRONT - 0.05, 1.0), (PALM_FRONT, 0.90)])
        s.add(SHELL, V, F)

        # Raised armour plate on the palm face
        plate = [(-0.30, -0.20), (0.30, -0.20), (0.34, -0.60),
                 (0.20, -0.90), (-0.12, -0.90), (-0.30, -0.55)]
        V, F = _stack_poly(plate, [(PALM_FRONT - 0.01, 1.0),
                                   (PALM_FRONT + 0.025, 0.97),
                                   (PALM_FRONT + 0.04, 0.90)])
        s.add(SHELL_DARK, V, F)

        # Vent slots
        for k in range(5):
            V, F = _box(0.20, -0.45 - 0.06 * k, PALM_FRONT + 0.04,
                        0.14, 0.018, 0.02)
            s.add(JOINT, V, F)

        # Knuckle bar: dark housing the MCP joints sit in (top edge of palm)
        V, F = _box(0.0, -0.02, KNUCKLE_Z, 1.02, 0.10, 0.20)
        s.add(JOINT, V, F)

        # Wrist: dark joint module, silver cuff, gold ring, forearm
        V, F = _cylinder_y(0.31, 0.22, y0=-1.30)
        s.add(JOINT, V, F)
        V, F = _cylinder_y(0.36, 0.34, y0=-1.64)
        s.add(SHELL, V, F)
        V, F = _cylinder_y(0.375, 0.035, y0=-1.50)
        s.add(GOLD, V, F)
        V, F = _cylinder_y(0.33, 0.30, y0=-1.08)
        s.add(JOINT, V, F)
        # wrist side bearings
        for sx in (-1, 1):
            V, F = _cylinder_x(0.10, 0.05)
            s.add(BEARING, V, F, _T(sx * 0.31, -1.18, 0.0))

    # ---- fingers -----------------------------------------------------------
    def _build_finger(self, s, name, slider):
        x0, lens, width, depth = FINGER_SPECS[name]
        mcp, pip, dip = self.finger_joint_angles(slider)
        r = width * 0.50

        M = _T(x0, 0.03, KNUCKLE_Z)
        chain = [(mcp, lens[0], False), (pip, lens[1], False), (dip, lens[2], True)]
        w, d = width, depth
        for ang, L, is_tip in chain:
            M = M @ _Rx(ang)                     # rotate about joint axis (X)
            # joint module sits ON the pivot
            V, F = _cylinder_x(r, width * 1.12)
            s.add(JOINT, V, F, M)
            V, F = _cylinder_x(r * 0.62, width * 1.22)
            s.add(BEARING, V, F, M)
            # phalanx
            V, F = _phalanx(L, w, d, tip=is_tip)
            s.add(SHELL, V, F, M)
            # small dark inset plate on the front of each segment
            if not is_tip:
                V, F = _box(0.0, L * 0.50, d * 0.46, w * 0.45, L * 0.38, 0.012)
                s.add(JOINT, V, F, M)
            M = M @ _T(0.0, L, 0.0)              # child frame at next joint
            w, d = w * 0.90, d * 0.92

    # ---- thumb ---------------------------------------------------------------
    def _build_thumb(self, s, slider):
        k = slider / 90.0
        # Opposition: splay swings across the palm and the thumb flexes forward
        splay = 42.0 - 112.0 * k     # swings from outward (+) to across the palm (-)
        cmc_flex = 10.0 + 42.0 * k   # carpometacarpal flexion (toward +z)
        roll = 0.0
        mcp = 55.0 * k
        ip = 65.0 * k

        base = _T(-0.47, -0.62, 0.02)
        M = base @ _Rz(splay) @ _Ry(roll) @ _Rx(cmc_flex)

        # Thumb base shell (thenar pad) - low and wide, fused to the palm side
        V, F = _loft([(-0.05, 0.32, 0.24, 3.0), (0.10, 0.34, 0.25, 3.2),
                      (0.30, 0.26, 0.20, 3.2), (0.40, 0.21, 0.17, 3.0)])
        s.add(SHELL, V, F, M)
        V, F = _cylinder_x(0.14, 0.32)
        s.add(JOINT, V, F, M @ _T(0, 0, 0))
        V, F = _cylinder_x(0.09, 0.38)
        s.add(BEARING, V, F, M @ _T(0, 0, 0))

        M = M @ _T(0, 0.40, 0) @ _Rx(mcp)
        V, F = _cylinder_x(0.11, 0.25)
        s.add(JOINT, V, F, M)
        V, F = _cylinder_x(0.07, 0.30)
        s.add(BEARING, V, F, M)
        V, F = _phalanx(0.31, 0.21, 0.17)
        s.add(SHELL, V, F, M)

        M = M @ _T(0, 0.31, 0) @ _Rx(ip)
        V, F = _cylinder_x(0.10, 0.22)
        s.add(JOINT, V, F, M)
        V, F = _cylinder_x(0.065, 0.27)
        s.add(BEARING, V, F, M)
        V, F = _phalanx(0.26, 0.19, 0.155, tip=True)
        s.add(SHELL, V, F, M)

    # ---- figure ------------------------------------------------------------
    @staticmethod
    def _figure(scene):
        fig = go.Figure(data=scene.traces())
        axis = dict(visible=False, showbackground=False, showgrid=False,
                    zeroline=False, showticklabels=False, title="")
        fig.update_layout(
            height=680,
            margin=dict(l=0, r=0, t=0, b=0),
            paper_bgcolor=BG,
            scene=dict(
                xaxis={**axis, "range": [-1.6, 1.6]},
                yaxis={**axis, "range": [-1.2, 1.2]},
                zaxis={**axis, "range": [-1.8, 1.4]},
                aspectmode="manual",
                aspectratio=dict(x=1.0, y=0.75, z=1.0),
                bgcolor=BG,
                camera=dict(
                    eye=dict(x=0.55, y=-1.55, z=0.45),
                    up=dict(x=0, y=0, z=1),
                    center=dict(x=0, y=0, z=-0.15),
                ),
            ),
        )
        return fig


if __name__ == "__main__":
    # Quick local test: renders open + fist PNGs (needs `pip install kaleido`)
    viz = HandVisualizer()
    viz.create_hand([0, 0, 0, 0, 0]).write_image("hand_open.png", width=700, height=760)
    viz.create_hand([90, 90, 90, 90, 90]).write_image("hand_fist.png", width=700, height=760)