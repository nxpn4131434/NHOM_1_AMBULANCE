"""
KT_ROBOT - 3D vehicle animation widget.

Autodesk Inventor .iam/.ipt files keep the source colors and assembly mates, but
PySide/pyqtgraph cannot render that proprietary format directly. This viewer
uses the exported STL meshes and rebuilds the visible assembly with stable
per-part colors and GUI-side transforms.
"""

import math
import os
import sys
import unicodedata
from dataclasses import dataclass

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from PySide6.QtCore import QEasingCurve, QTimer, Signal, QVariantAnimation
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QVBoxLayout, QWidget

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import C_BG_DARK


@dataclass(frozen=True)
class PartDefinition:
    key: str
    display_name: str
    color: tuple[float, float, float, float]
    position: tuple[float, float, float]
    explode_vector: tuple[float, float, float]
    body_colorable: bool = False


# The individual STL files were exported from Inventor parts, not the .iam
# assembly, so they do not contain assembly constraints. These positions rebuild
# the vehicle layout for the GUI preview.
PART_DEFS = [
    PartDefinition(
        "khung xe", "Frame", (0.95, 0.95, 0.95, 1.0),
        (0, 0, 0), (0, 0, -34), body_colorable=True,
    ),
    PartDefinition(
        "be1", "Base plate", (0.18, 0.20, 0.24, 1.0),
        (0, 0, -34), (0, 0, -118),
    ),
    PartDefinition(
        "hop mach", "Electronics box", (0.95, 0.95, 0.95, 1.0),
        (-8, 0, 72), (0, 70, 70), body_colorable=True,
    ),
    PartDefinition(
        "nap hop mach", "Electronics lid", (0.82, 0.10, 0.14, 1.0),
        (-8, 0, 130), (0, 74, 128),
    ),
    PartDefinition(
        "nap hop khoang jetson", "Jetson cover", (0.10, 0.55, 0.30, 1.0),
        (70, -38, 118), (34, -92, 116),
    ),
    PartDefinition(
        "hop dung encoder mir1", "Right encoder", (0.82, 0.36, 0.10, 1.0),
        (-112, 104, -16), (-128, 106, -34),
    ),
    PartDefinition(
        "hop dung encoder", "Left encoder", (0.82, 0.36, 0.10, 1.0),
        (-112, -104, -16), (-128, -106, -34),
    ),
    PartDefinition(
        "motor with wheel v2 mir", "Right motor wheel", (0.06, 0.06, 0.08, 1.0),
        (26, 126, -42), (70, 158, -46),
    ),
    PartDefinition(
        "motor with wheel v2", "Left motor wheel", (0.06, 0.06, 0.08, 1.0),
        (26, -126, -42), (70, -158, -46),
    ),
    PartDefinition(
        "be do lidar", "LiDAR bracket", (0.42, 0.46, 0.52, 1.0),
        (44, 0, 134), (24, 0, 154),
    ),
    PartDefinition(
        "rplidar c1m1", "RPLidar", (0.08, 0.10, 0.14, 1.0),
        (44, 0, 188), (24, 0, 198),
    ),
    PartDefinition(
        "hc sr04", "Ultrasonic sensor", (0.08, 0.45, 0.72, 1.0),
        (-178, 0, 12), (-204, 0, 22),
    ),
]


def _normalized_name(text):
    text = os.path.splitext(str(text))[0]
    text = text.replace("\u0110", "D").replace("\u0111", "d")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold()
    for ch in ("_", "-", "(", ")", ".", ","):
        text = text.replace(ch, " ")
    return " ".join(text.split())


def match_part_definition(filename):
    name_key = _normalized_name(filename)
    for definition in PART_DEFS:
        if _normalized_name(definition.key) in name_key:
            return definition
    return None


def _rgba_from_hex(hex_color):
    color = QColor(hex_color)
    if not color.isValid():
        color = QColor("#f8fafc")
    return (color.redF(), color.greenF(), color.blueF(), 1.0)


def set_mesh_item_color(item, rgba):
    md = item.opts["meshdata"]
    face_colors = md.faceColors()
    face_colors[:] = rgba
    md.setFaceColors(face_colors)
    item.meshDataChanged()


class GLPart:
    """A mesh item with base placement and animated explode transform."""

    def __init__(self, item, position, explode_vector, name=""):
        self.item = item
        self.name = name
        self.position = np.array(position, dtype=np.float32)
        self.explode_vec = np.array(explode_vector, dtype=np.float32)
        self._progress = 0.0
        self.set_progress(0.0, 0.0, 1.0)

    def set_progress(self, progress, rotation_deg=0.0, scale=1.0):
        tr = pg.Transform3D()
        tr.scale(scale, scale, scale)
        tr.rotate(rotation_deg, 0, 0, 1)
        pulse = math.sin(progress * math.pi) * 12.0
        offset = self.explode_vec * progress
        pos = self.position + offset
        tr.translate(float(pos[0]), float(pos[1]), float(pos[2] + pulse))
        self.item.setTransform(tr)
        self._progress = progress


def _load_stl_file(filepath, center_locally=False):
    """Load an STL file and return vertices as a flat face vertex array."""
    try:
        from stl import mesh as stl_mesh

        stl = stl_mesh.Mesh.from_file(filepath)
        verts = stl.vectors.reshape(-1, 3).astype(np.float32)
        n_faces = verts.shape[0] // 3

        if len(verts) > 0:
            mn = verts.min(0)
            mx = verts.max(0)
        else:
            mn = np.zeros(3)
            mx = np.zeros(3)

        center = (mn + mx) / 2.0
        if center_locally:
            verts -= center

        return verts, n_faces, center, mn, mx
    except Exception as exc:
        print(f"[3D] Failed to load {filepath}: {exc}")
        return None, 0, np.zeros(3), np.zeros(3), np.zeros(3)


def _make_mesh_item(verts, n_faces, color):
    """Create a GLMeshItem from vertex array with uniform face color."""
    if n_faces == 0:
        return None

    face_verts = verts.reshape(n_faces, 3, 3)
    flat_verts = face_verts.reshape(-1, 3)
    faces = np.arange(flat_verts.shape[0]).reshape(-1, 3)

    face_colors = np.zeros((n_faces, 4), dtype=np.float32)
    face_colors[:] = color

    mesh_data = gl.MeshData(vertexes=flat_verts, faces=faces, faceColors=face_colors)
    return gl.GLMeshItem(
        meshdata=mesh_data,
        smooth=False,
        drawEdges=True,
        edgeColor=(0.1, 0.1, 0.1, 0.3),
        shader="balloon",
        glOptions="opaque",
    )


class AmbulanceAnimationWidget(QWidget):
    """3D vehicle viewer with orbit, zoom, rotate, and explode controls."""

    animation_finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._vehicle_color = (0.88, 0.92, 0.96, 1.0)
        self._exploded = False
        self._parts = []
        self._body_meshes = []
        self._trace_items = []
        self._idle_angle = 0.0
        self._decor_angle = 0.0
        self._manual_rotation = 0.0
        self._camera_distance = 420.0
        self._idle_active = True
        self._open_after_explode = False

        self.setMinimumSize(600, 350)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.view = gl.GLViewWidget()
        self.view.setBackgroundColor(C_BG_DARK)
        self.view.setCameraPosition(
            distance=self._camera_distance,
            elevation=24,
            azimuth=-132,
        )
        layout.addWidget(self.view)

        self._build_scene_decoration()
        self._build_from_parts()
        self._build_explode_traces()

        self.timeline = QVariantAnimation(self)
        self.timeline.setDuration(2200)
        self.timeline.setEasingCurve(QEasingCurve.OutCubic)
        self.timeline.valueChanged.connect(self._on_anim_frame)
        self.timeline.finished.connect(self._on_anim_finished)

        self.spin_timeline = QVariantAnimation(self)
        self.spin_timeline.setDuration(1200)
        self.spin_timeline.setEasingCurve(QEasingCurve.InOutCubic)
        self.spin_timeline.valueChanged.connect(self._on_spin_frame)

        self._idle_timer = QTimer(self)
        self._idle_timer.timeout.connect(self._idle_orbit_tick)
        self._idle_timer.start(33)

    def _build_scene_decoration(self):
        grid = gl.GLGridItem()
        grid.setSize(x=720, y=720)
        grid.setSpacing(x=32, y=32)
        grid.setColor((28, 58, 82, 84))
        grid.translate(0, 0, -130)
        self.view.addItem(grid)

        self._rings = []
        for radius, color in (
            (160, (0.22, 0.74, 0.97, 0.55)),
            (238, (0.90, 0.10, 0.18, 0.34)),
        ):
            ring = self._make_ring(radius, -127, color)
            self._rings.append(ring)
            self.view.addItem(ring)

        pts = np.array([[0, 0, -124], [240, 0, -124]], dtype=np.float32)
        self._scan_line = gl.GLLinePlotItem(
            pos=pts,
            color=(0.22, 0.74, 0.97, 0.80),
            width=2,
            antialias=True,
        )
        self.view.addItem(self._scan_line)

    def _make_ring(self, radius, z, color):
        angles = np.linspace(0, math.tau, 128, dtype=np.float32)
        pts = np.column_stack(
            (np.cos(angles) * radius, np.sin(angles) * radius,
             np.full_like(angles, z))
        ).astype(np.float32)
        return gl.GLLinePlotItem(pos=pts, color=color, width=1, antialias=True)

    def _build_from_parts(self):
        obj_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets",
            "ktrobot2.obj",
        )
        mtl_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets",
            "ktrobot2.mtl",
        )
        if os.path.isfile(obj_path) and os.path.isfile(mtl_path):
            print("[3D] Found OBJ assembly, loading...")
            self._build_from_obj(obj_path, mtl_path)
            return

        parts_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets",
            "parts",
        )

        if not os.path.isdir(parts_dir):
            print(f"[3D] Parts directory not found: {parts_dir}")
            self._build_fallback()
            return

        stl_files = [
            f for f in os.listdir(parts_dir)
            if f.lower().endswith(".stl") and "ktrobot2" not in f.lower()
        ]
        if not stl_files:
            self._build_fallback()
            return

        loaded_count = 0
        for fname in stl_files:
            definition = match_part_definition(fname)
            if definition is None:
                continue

            fpath = os.path.join(parts_dir, fname)
            verts, n_faces, center, _mn, _mx = _load_stl_file(
                fpath, center_locally=False
            )
            if verts is None or n_faces == 0:
                continue

            # Center each Inventor part locally, then place it using GUI layout
            # coordinates. Keep STL Z as viewer Z so top-mounted parts stay up.
            verts -= center
            verts[:, 1] = -verts[:, 1]

            mesh_item = _make_mesh_item(verts, n_faces, definition.color)
            if mesh_item is None:
                continue

            self.view.addItem(mesh_item)
            part = GLPart(
                mesh_item,
                definition.position,
                definition.explode_vector,
                name=definition.display_name,
            )
            self._parts.append(part)

            if definition.body_colorable:
                self._body_meshes.append(mesh_item)

            loaded_count += 1
            safe_fname = fname.encode("ascii", "replace").decode("ascii")
            print(f"[3D] Loaded: {safe_fname} ({n_faces} faces)")

        if loaded_count == 0:
            self._build_fallback()
        else:
            print(f"[3D] Total: {loaded_count} positioned parts loaded")

    def _build_from_obj(self, obj_path, mtl_path):
        try:
            # 1. Parse MTL — map material names to RGBA tuples
            materials = {}
            cur_mtl = None
            with open(mtl_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("newmtl "):
                        cur_mtl = line.split(None, 1)[1]
                        materials[cur_mtl] = (0.8, 0.8, 0.8, 1.0)
                    elif line.startswith("Kd ") and cur_mtl:
                        parts = line.split()
                        if len(parts) >= 4:
                            materials[cur_mtl] = (
                                float(parts[1]),
                                float(parts[2]),
                                float(parts[3]),
                                1.0,
                            )

            # 2. Parse OBJ — track per-face material via usemtl state
            vertices = []
            # Each group: list of (face_vertex_indices, material_name)
            groups = {}
            current_group = None
            active_mtl = None

            with open(obj_path, "r") as f:
                for line in f:
                    if line.startswith("v "):
                        parts = line.split()
                        # OBJ axes: X=width, Y=depth, Z=height
                        # GLViewWidget: X=right, Y=forward, Z=up  — same!
                        vertices.append(
                            [float(parts[1]), float(parts[2]), float(parts[3])]
                        )
                    elif line.startswith("g "):
                        current_group = line.strip().split(None, 1)[1]
                        if current_group not in groups:
                            groups[current_group] = []
                    elif line.startswith("usemtl "):
                        active_mtl = line.strip().split(None, 1)[1]
                    elif line.startswith("f ") and current_group is not None:
                        parts = line.strip().split()
                        face = []
                        for p in parts[1:]:
                            idx = int(p.split("/")[0])
                            idx = (len(vertices) + idx) if idx < 0 else (idx - 1)
                            face.append(idx)
                        if len(face) == 3:
                            groups[current_group].append((face, active_mtl))
                        elif len(face) >= 4:
                            # Fan-triangulate quads / n-gons
                            for i in range(1, len(face) - 1):
                                groups[current_group].append(
                                    ([face[0], face[i], face[i + 1]], active_mtl)
                                )

            verts_arr = np.array(vertices, dtype=np.float32)

            # 3. Center around whole assembly bounding box
            assembly_center = (
                np.min(verts_arr, axis=0) + np.max(verts_arr, axis=0)
            ) / 2.0
            verts_arr -= assembly_center
            verts_arr[:, 2] = -verts_arr[:, 2]  # Flip Z to prevent upside down render

            # Identify frame solid for explode logic
            frame_solid = None
            for name in groups:
                if name == "Solid1:13":
                    frame_solid = name
                    break

            # 4. Build mesh items — one per group, with per-face colors
            loaded_count = 0
            BODY_MTLS = {"191,191,191", "245,245,246", "255,255,255", "255,255,242", "246,246,243", "235,235,235", "198,198,198"}

            for name, face_list in groups.items():
                if not face_list:
                    continue

                # Collect unique vertex indices and build local index map
                all_v_indices = list(
                    set(idx for face, _mtl in face_list for idx in face)
                )
                idx_map = {old: new for new, old in enumerate(all_v_indices)}
                solid_verts = verts_arr[all_v_indices]

                n_faces = len(face_list)
                flat_verts = np.zeros((n_faces * 3, 3), dtype=np.float32)
                face_colors = np.zeros((n_faces, 4), dtype=np.float32)
                face_indices = np.arange(n_faces * 3, dtype=np.int32).reshape(
                    -1, 3
                )
                body_mask = np.zeros(n_faces, dtype=bool)

                for fi, (face, mtl_name) in enumerate(face_list):
                    for vi in range(3):
                        flat_verts[fi * 3 + vi] = solid_verts[idx_map[face[vi]]]
                    color = materials.get(mtl_name, (0.8, 0.8, 0.8, 1.0))
                    face_colors[fi] = color
                    if mtl_name in BODY_MTLS:
                        body_mask[fi] = True

                mesh_data = gl.MeshData(
                    vertexes=flat_verts,
                    faces=face_indices,
                    faceColors=face_colors,
                )
                mesh_item = gl.GLMeshItem(
                    meshdata=mesh_data,
                    smooth=False,
                    drawEdges=True,
                    edgeColor=(0.08, 0.08, 0.08, 0.15),
                    shader="balloon",
                    glOptions="opaque",
                )
                self.view.addItem(mesh_item)

                # Centroid for explode direction
                centroid = np.mean(solid_verts, axis=0)
                explode_vec = np.zeros(3, dtype=np.float32)

                if name != frame_solid:
                    # Radial explode from center
                    if abs(centroid[1]) > 70:
                        explode_vec[1] = np.sign(centroid[1]) * 120.0
                    if abs(centroid[0]) > 140:
                        explode_vec[0] = np.sign(centroid[0]) * 100.0
                    if centroid[2] > 60:
                        explode_vec[2] = 120.0
                    elif centroid[2] < -20:
                        explode_vec[2] = -80.0

                part = GLPart(mesh_item, (0, 0, 0), explode_vec, name=name)
                self._parts.append(part)

                # Mark white-ish parts as body-colorable
                dominant_mtl = face_list[0][1] if face_list else None
                if dominant_mtl and (
                    "255,255,255" in dominant_mtl
                    or "245,245,246" in dominant_mtl
                ):
                    self._body_meshes.append(mesh_item)

                loaded_count += 1

            print(f"[3D] Loaded OBJ assembly: {loaded_count} solids")
        except Exception as exc:
            import traceback

            traceback.print_exc()
            print(f"[3D] Failed to load OBJ: {exc}")
            self._build_fallback()

    def _build_fallback(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        stl_path = os.path.join(base, "assets", "parts", "ktrobot2 (design).stl")
        if not os.path.isfile(stl_path):
            stl_path = os.path.join(base, "assets", "ambulance.stl")

        if not os.path.isfile(stl_path):
            print("[3D] No STL files found at all")
            return

        verts, n_faces, center, _mn, _mx = _load_stl_file(stl_path)
        if verts is None:
            return

        verts -= center
        verts[:, 1] = -verts[:, 1]

        mesh_item = _make_mesh_item(verts, n_faces, self._vehicle_color)
        if mesh_item:
            self.view.addItem(mesh_item)
            self._parts.append(GLPart(mesh_item, (0, 0, 0), (0, 0, 90), "Assembly"))
            self._body_meshes.append(mesh_item)

    def _build_explode_traces(self):
        for part in self._parts:
            line = gl.GLLinePlotItem(
                pos=np.array([[0, 0, 0], [0, 0, 0]], dtype=np.float32),
                color=(0.22, 0.74, 0.97, 0.0),
                width=1,
                antialias=True,
            )
            line.hide()
            self.view.addItem(line)
            self._trace_items.append((line, part))

    def set_vehicle_color(self, hex_color):
        rgba = _rgba_from_hex(hex_color)
        self._vehicle_color = rgba
        for mesh in self._body_meshes:
            if isinstance(mesh, tuple):
                item, orig_colors, mask = mesh
                new_colors = orig_colors.copy()
                new_colors[mask] = rgba
                md = item.opts["meshdata"]
                md.setFaceColors(new_colors)
                item.meshDataChanged()
            else:
                set_mesh_item_color(mesh, rgba)
        self.view.update()

    def rotate_360(self):
        self._idle_active = False
        self.spin_timeline.stop()
        self.spin_timeline.setStartValue(float(self._manual_rotation))
        self.spin_timeline.setEndValue(float(self._manual_rotation + 360.0))
        self.spin_timeline.start()

    def zoom_in(self):
        self._camera_distance = max(250.0, self._camera_distance - 55.0)
        self._apply_camera()

    def zoom_out(self):
        self._camera_distance = min(620.0, self._camera_distance + 55.0)
        self._apply_camera()

    def toggle_exploded(self):
        if self._exploded:
            self.play_assemble()
        else:
            self.play_explode(open_control=False)

    def _apply_camera(self, azimuth=None):
        if azimuth is None:
            azimuth = -132 + self._idle_angle + self._manual_rotation
        self.view.setCameraPosition(
            distance=self._camera_distance,
            elevation=24,
            azimuth=azimuth,
        )

    def _idle_orbit_tick(self):
        if self._idle_active:
            self._idle_angle += 0.26
            self._apply_camera()

        self._decor_angle += 1.2
        self._update_scan_line(self._decor_angle)

    def _update_scan_line(self, angle_deg):
        rad = math.radians(angle_deg)
        pts = np.array(
            [[0, 0, -124], [math.cos(rad) * 250, math.sin(rad) * 250, -124]],
            dtype=np.float32,
        )
        self._scan_line.setData(pos=pts)

    def _update_explode_traces(self, progress):
        for line, part in self._trace_items:
            if progress <= 0.02:
                line.hide()
                continue

            line.show()
            start = part.position
            end = part.position + part.explode_vec * progress
            color = (0.22, 0.74, 0.97, min(0.78, progress))
            line.setData(pos=np.vstack((start, end)), color=color)

    def _on_spin_frame(self, val):
        self._manual_rotation = float(val)
        for part in self._parts:
            part.set_progress(part._progress, self._manual_rotation, 1.0)
        self._apply_camera()

    def _on_anim_frame(self, val):
        progress = float(val)
        if self._exploded:
            rotation = self._manual_rotation + progress * 420.0
            zoom_curve = math.sin(progress * math.pi)
            if progress < 0.25:
                explode_progress = 0.0
            else:
                t = (progress - 0.25) / 0.75
                explode_progress = t * t * (3.0 - 2.0 * t)
        else:
            rotation = self._manual_rotation + (1.0 - progress) * 360.0
            zoom_curve = math.sin(progress * math.pi)
            if progress > 0.75:
                explode_progress = 0.0
            else:
                t = progress / 0.75
                explode_progress = t * t * (3.0 - 2.0 * t)

        model_scale = 1.0 + 0.10 * zoom_curve
        for part in self._parts:
            part.set_progress(explode_progress, rotation, model_scale)

        self._update_explode_traces(explode_progress)
        self._update_scan_line(self._decor_angle + progress * 280.0)

        self._camera_distance = 420.0 - 54.0 * zoom_curve + progress * 42.0
        self.view.setCameraPosition(
            distance=self._camera_distance,
            elevation=24 + zoom_curve * 8.0,
            azimuth=-132 + progress * 210.0 + self._manual_rotation,
        )

    def _on_anim_finished(self):
        if self._exploded:
            for part in self._parts:
                part.set_progress(1.0, self._manual_rotation, 1.0)
            self._update_explode_traces(1.0)
            if self._open_after_explode:
                self.animation_finished.emit()
        else:
            self._idle_active = True
            self._update_explode_traces(0.0)

    def play_explode(self, open_control=True):
        if self._exploded:
            if open_control:
                self.animation_finished.emit()
            return

        self._open_after_explode = open_control
        self._exploded = True
        self._idle_active = False
        self.timeline.stop()
        self.timeline.setDuration(2300)
        self.timeline.setEasingCurve(QEasingCurve.OutCubic)
        self.timeline.setStartValue(0.0)
        self.timeline.setEndValue(1.0)
        self.timeline.start()

    def play_assemble(self):
        if not self._exploded:
            return

        self._open_after_explode = False
        self._exploded = False
        self.timeline.stop()
        self.timeline.setDuration(1500)
        self.timeline.setEasingCurve(QEasingCurve.InOutQuad)
        self.timeline.setStartValue(1.0)
        self.timeline.setEndValue(0.0)
        self.timeline.start()

    def reset(self):
        self._exploded = False
        self._open_after_explode = False
        self._idle_active = True
        self._camera_distance = 420.0
        self.timeline.stop()
        self.spin_timeline.stop()
        for part in self._parts:
            part.set_progress(0.0, self._manual_rotation, 1.0)
        self._update_explode_traces(0.0)
        self._apply_camera()
