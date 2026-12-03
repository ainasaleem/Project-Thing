
import numpy as np
import plotly.graph_objects as go


class HandVisualizer:

    SILVER = "#BFC7D0"
    WHITE = "#EDF0F3"
    DARK = "#242C36"
    BLACK = "#10151B"
    GOLD = "#A98754"

    def __init__(self):
        self.fig = None

        self.finger_specs = [
            (-0.57, [0.78, 0.65, 0.49], 0.19),
            (-0.19, [0.91, 0.73, 0.55], 0.20),
            (0.19, [0.85, 0.69, 0.52], 0.19),
            (0.56, [0.68, 0.54, 0.41], 0.16)
        ]

    # -----------------------------------------
    # SOLID EXTRUDED POLYGON
    # -----------------------------------------

    def add_prism(self, polygon, z_front, z_back, color):

        n = len(polygon)

        cx = sum(p[0] for p in polygon) / n
        cy = sum(p[1] for p in polygon) / n

        vertices = (
            [(x, y, z_back) for x, y in polygon]
            + [(x, y, z_front) for x, y in polygon]
            + [(cx, cy, z_back), (cx, cy, z_front)]
        )

        back_center = 2 * n
        front_center = 2 * n + 1

        faces = []

        for i in range(n):
            j = (i + 1) % n

            faces.extend([
                (back_center, j, i),
                (front_center, n + i, n + j),
                (i, j, n + j),
                (i, n + j, n + i)
            ])

        self.fig.add_trace(go.Mesh3d(
            x=[p[0] for p in vertices],
            y=[p[1] for p in vertices],
            z=[p[2] for p in vertices],
            i=[f[0] for f in faces],
            j=[f[1] for f in faces],
            k=[f[2] for f in faces],
            color=color,
            flatshading=False,
            showscale=False,
            hoverinfo="skip",
            lighting=dict(
                ambient=0.5,
                diffuse=0.8,
                specular=0.7,
                roughness=0.35
            )
        ))

    # -----------------------------------------
    # CYLINDER BETWEEN TWO 3D POINTS
    # -----------------------------------------

    def add_cylinder(self, start, end, radius, color):

        start = np.array(start, dtype=float)
        end = np.array(end, dtype=float)

        direction = end - start
        length = np.linalg.norm(direction)

        if length < 0.0001:
            return

        direction /= length

        reference = np.array([0.0, 0.0, 1.0])

        if abs(np.dot(direction, reference)) > 0.95:
            reference = np.array([0.0, 1.0, 0.0])

        u = np.cross(direction, reference)
        u /= np.linalg.norm(u)

        v = np.cross(direction, u)
        v /= np.linalg.norm(v)

        theta = np.linspace(
            0, 2 * np.pi, 24, endpoint=False
        )

        vertices = []

        for point in [start, end]:
            for angle in theta:

                p = (
                    point
                    + radius * np.cos(angle) * u
                    + radius * np.sin(angle) * v
                )

                vertices.append(p)

        n = len(theta)
        faces = []

        for i in range(n):
            j = (i + 1) % n

            faces.extend([
                (i, j, j + n),
                (i, j + n, i + n)
            ])

        self.fig.add_trace(go.Mesh3d(
            x=[p[0] for p in vertices],
            y=[p[1] for p in vertices],
            z=[p[2] for p in vertices],
            i=[f[0] for f in faces],
            j=[f[1] for f in faces],
            k=[f[2] for f in faces],
            color=color,
            showscale=False,
            hoverinfo="skip"
        ))

    # -----------------------------------------
    # COMPACT MECHANICAL HINGE
    # -----------------------------------------

    def add_joint(self, point, radius):

        x, y, z = point

        # Main hinge axle
        self.add_cylinder(
            (x - radius * 0.85, y, z),
            (x + radius * 0.85, y, z),
            radius * 0.28,
            self.BLACK
        )

        # Side bearing collars
        for side in [-1, 1]:

            px = x + side * radius * 0.65

            self.add_cylinder(
                (px - 0.018, y, z),
                (px + 0.018, y, z),
                radius * 0.42,
                self.GOLD
            )

        # Small front pivot
        self.add_cylinder(
            (x, y, z + radius * 0.30),
            (x, y, z + radius * 0.55),
            radius * 0.20,
            self.SILVER
        )

    # -----------------------------------------
    # FINGER ARMOUR
    # -----------------------------------------

    def add_armour(self, start, end, width, depth):

        start = np.array(start, dtype=float)
        end = np.array(end, dtype=float)

        direction = end - start
        direction /= np.linalg.norm(direction)

        perpendicular = np.array([
            -direction[1],
            direction[0],
            0.0
        ])

        # Small gaps around the mechanical joints
        start = start + direction * 0.055
        end = end - direction * 0.055

        if np.linalg.norm(end - start) < 0.06:
            return

        # Bevelled eight-sided shell
        points = [
            start + perpendicular * width * 0.32,
            start + perpendicular * width * 0.48
                    + direction * 0.09,
            end + perpendicular * width * 0.48
                    - direction * 0.09,
            end + perpendicular * width * 0.32,
            end - perpendicular * width * 0.32,
            end - perpendicular * width * 0.48
                    - direction * 0.09,
            start - perpendicular * width * 0.48
                    + direction * 0.09,
            start - perpendicular * width * 0.32
        ]

        polygon = [(p[0], p[1]) for p in points]

        self.add_prism(
            polygon,
            depth / 2,
            -depth / 2,
            self.SILVER
        )

        # Raised front armour panel
        panel_start = start + direction * 0.22
        panel_end = end - direction * 0.22

        if np.linalg.norm(panel_end - panel_start) > 0.08:

            panel = [
                panel_start + perpendicular * width * 0.25,
                panel_end + perpendicular * width * 0.25,
                panel_end - perpendicular * width * 0.25,
                panel_start - perpendicular * width * 0.25
            ]

            self.add_prism(
                [(p[0], p[1]) for p in panel],
                depth / 2 + 0.025,
                depth / 2 + 0.012,
                self.WHITE
            )

    # -----------------------------------------
    # PALM
    # -----------------------------------------

    def add_palm(self):

        # Tapered palm silhouette
        outline = [
            (-0.39, -0.82),
            (-0.51, -0.45),
            (-0.66, 0.08),
            (-0.68, 0.48),
            (-0.55, 0.70),
            (-0.39, 0.65),
            (-0.24, 0.57),
            (0.24, 0.57),
            (0.39, 0.65),
            (0.55, 0.70),
            (0.68, 0.48),
            (0.66, 0.08),
            (0.51, -0.45),
            (0.39, -0.82)
        ]

        self.add_prism(
            outline, 0.18, -0.18, self.DARK
        )

        # Main silver palm plate
        inner = [
            (x * 0.94, y * 0.95)
            for x, y in outline
        ]

        self.add_prism(
            inner, 0.205, 0.18, self.SILVER
        )

        # Central armour panel
        panel = [
            (-0.40, 0.40),
            (-0.29, 0.49),
            (0.29, 0.49),
            (0.40, 0.40),
            (0.33, -0.43),
            (0.22, -0.57),
            (-0.22, -0.57),
            (-0.33, -0.43)
        ]

        self.add_prism(
            panel, 0.23, 0.205, self.WHITE
        )

        # Palm screws
        for x in [-0.46, 0.46]:
            for y in [-0.40, 0.34, 0.57]:

                self.add_cylinder(
                    (x, y, 0.23),
                    (x, y, 0.25),
                    0.027,
                    self.GOLD
                )

    # -----------------------------------------
    # FOUR FINGERS
    # -----------------------------------------

    def add_finger(self, x, lengths, width, angle):

        current = np.array([x, 0.60, 0.34])

        cumulative_bend = 0.0

        bend_distribution = [0.35, 0.30, 0.35]

        for index, length in enumerate(lengths):

            cumulative_bend += np.radians(
                angle * bend_distribution[index]
            )

            direction = np.array([
                np.sin(cumulative_bend) * 0.25,
                np.cos(cumulative_bend),
                0.0
            ])

            next_point = current + direction * (length * 0.75)

            # Internal mechanical support
            self.add_cylinder(
                current,
                next_point,
                width * 0.20,
                self.DARK
            )

            # Outer silver shell
            self.add_armour(
                current,
                next_point,
                width,
                width * 0.65
            )

            # Two intermediate joints
            if index < len(lengths) - 1:
                self.add_joint(
                    next_point,
                    width * 0.40
                )

            current = next_point


    # -----------------------------------------
    # THUMB
    # -----------------------------------------

    def add_thumb(self, angle):

        current = np.array([-0.56, -0.30, 0.0])

        lengths = [0.52, 0.44, 0.34]

        cumulative_bend = np.radians(-55)

        for index, length in enumerate(lengths):
            cumulative_bend += np.radians(
                angle * [0.30, 0.30, 0.40][index] * 1.5
            )

            direction = np.array([
                np.sin(cumulative_bend),
                np.cos(cumulative_bend),
                0.0
            ])

            next_point = current + direction * length

            self.add_cylinder(
                current,
                next_point,
                0.045,
                self.DARK
            )

            self.add_armour(
                current,
                next_point,
                0.17,
                0.12
            )

            self.add_joint(
                next_point,
                0.075
            )

            current = next_point

    # -----------------------------------------
    # WRIST
    # -----------------------------------------

    def add_wrist(self):

        # Central wrist connector
        self.add_cylinder(
            (0, -0.82, 0),
            (0, -1.55, 0),
            0.29,
            self.BLACK
        )

        wrist_outline = [
            (-0.31, -1.20),
            (-0.37, -1.60),
            (-0.28, -1.78),
            (0.28, -1.78),
            (0.37, -1.60),
            (0.31, -1.20)
        ]

        self.add_prism(
            wrist_outline,
            0.19,
            -0.19,
            self.SILVER
        )

        # Wrist bearing
        self.add_cylinder(
            (0, -1.30, 0),
            (0, -1.37, 0),
            0.34,
            self.GOLD
        )

    # -----------------------------------------
    # BUILD THE COMPLETE HAND
    # -----------------------------------------

    def create_hand(self, angles):

        if not isinstance(angles, (list, tuple)) or len(angles) != 5:
            raise ValueError(
                "Exactly five finger angles are required."
            )

        for angle in angles:

            if (
                not isinstance(angle, (int, float))
                or isinstance(angle, bool)
                or not 0 <= angle <= 90
            ):
                raise ValueError(
                    "Angles must be numbers between 0 and 90."
                )

        self.fig = go.Figure()

        self.add_palm()

        # Index, middle, ring and pinky
        for index, (x, lengths, width) in enumerate(
            self.finger_specs, start=1
        ):

            self.add_finger(
                x,
                lengths,
                width,
                angles[index]
            )

        self.add_thumb(angles[0])
        self.add_wrist()

        self.fig.update_layout(
            title=dict(
                text="HAND-X | Mechanical Robotic Hand",
                x=0.5,
                font=dict(
                    size=22,
                    color=self.WHITE
                )
            ),
            template="plotly_dark",
            height=780,
            paper_bgcolor="#111820",
            margin=dict(l=0, r=0, t=65, b=0),
            scene=dict(
                bgcolor="#111820",
                xaxis=dict(
                    visible=False,
                    range=[-1.5, 1.5]
                ),
                yaxis=dict(
                    visible=False,
                    range=[-2.0, 3.5]
                ),
                zaxis=dict(
                    visible=False,
                    range=[-0.8, 0.8]
                ),
                aspectmode="manual",
                aspectratio=dict(
                    x=1,
                    y=1.8,
                    z=0.55
                ),
                camera=dict(
                    eye=dict(x=0, y=0.1, z=5.5),
                    up=dict(x=0, y=1, z=0)
                )
            )
        )

        return self.fig
