"""
KT_ROBOT — Vehicle Settings Page
Color theme customization for the ambulance and UI accents.
Redesigned to match a premium dark red Dribbble mockup.
"""

import sys, os
import math
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QColorDialog, QSizePolicy)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (C_BG_DARK, C_BG_CARD_S, C_BORDER, C_RED, C_RED_HOVER,
    C_CYAN, C_CYAN_HOVER, C_TEXT, C_TEXT_DIM, FONT_FAMILY)

import pyqtgraph.opengl as gl
import pyqtgraph as pg
import numpy as np

from widgets.ambulance_animation import (
    _load_stl_file,
    _make_mesh_item,
    match_part_definition,
    set_mesh_item_color,
    GLPart,
)


class AmbulancePreview(QWidget):
    """Mini 3D ambulance preview for settings page — uses real OBJ/MTL assembly."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self.view = gl.GLViewWidget()
        self.view.setBackgroundColor("#05080c")  # Deeper dark background for contrast
        self.view.setCameraPosition(distance=340, elevation=25, azimuth=-135)
        lay.addWidget(self.view)

        g = gl.GLGridItem()
        g.setSize(x=600, y=600)
        g.setSpacing(x=30, y=30)
        g.setColor((30, 50, 70, 80))
        g.translate(0, 0, -120)
        self.view.addItem(g)

        self._vehicle_color = (0.72, 0.74, 0.76, 1.0)
        self._body_meshes = []
        self._build()

    def _build(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        obj_path = os.path.join(base, "assets", "ktrobot2.obj")
        mtl_path = os.path.join(base, "assets", "ktrobot2.mtl")
        
        if os.path.isfile(obj_path) and os.path.isfile(mtl_path):
            self._build_from_obj(obj_path, mtl_path)
        else:
            self._build_fallback()

    def _build_from_obj(self, obj_path, mtl_path):
        try:
            # 1. Parse MTL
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
                            materials[cur_mtl] = (float(parts[1]), float(parts[2]), float(parts[3]), 1.0)

            # 2. Parse OBJ
            vertices = []
            groups = {}
            current_group = None
            active_mtl = None

            with open(obj_path, "r") as f:
                for line in f:
                    if line.startswith("v "):
                        parts = line.split()
                        vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])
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
                            for i in range(1, len(face) - 1):
                                groups[current_group].append(([face[0], face[i], face[i+1]], active_mtl))

            verts_arr = np.array(vertices, dtype=np.float32)
            assembly_center = (np.min(verts_arr, axis=0) + np.max(verts_arr, axis=0)) / 2.0
            verts_arr -= assembly_center
            verts_arr[:, 2] = -verts_arr[:, 2]  # Fix upright orientation

            # Define body materials
            BODY_MTLS = {"191,191,191", "245,245,246", "255,255,255", "255,255,242", "246,246,243", "235,235,235", "198,198,198"}

            for name, face_list in groups.items():
                if not face_list:
                    continue

                all_v_indices = list(set(idx for face, _mtl in face_list for idx in face))
                idx_map = {old: new for new, old in enumerate(all_v_indices)}
                solid_verts = verts_arr[all_v_indices]

                n_faces = len(face_list)
                flat_verts = np.zeros((n_faces * 3, 3), dtype=np.float32)
                face_colors = np.zeros((n_faces, 4), dtype=np.float32)
                face_indices = np.arange(n_faces * 3, dtype=np.int32).reshape(-1, 3)
                body_mask = np.zeros(n_faces, dtype=bool)

                for fi, (face, mtl_name) in enumerate(face_list):
                    for vi in range(3):
                        flat_verts[fi * 3 + vi] = solid_verts[idx_map[face[vi]]]
                    color = materials.get(mtl_name, (0.8, 0.8, 0.8, 1.0))
                    face_colors[fi] = color
                    if mtl_name in BODY_MTLS:
                        body_mask[fi] = True

                mesh_data = gl.MeshData(vertexes=flat_verts, faces=face_indices, faceColors=face_colors)
                mesh_item = gl.GLMeshItem(
                    meshdata=mesh_data,
                    smooth=False,
                    drawEdges=True,
                    edgeColor=(0.08, 0.08, 0.08, 0.15),
                    shader="balloon",
                    glOptions="opaque",
                )
                self.view.addItem(mesh_item)

                if np.any(body_mask):
                    self._body_meshes.append((mesh_item, face_colors.copy(), body_mask))

        except Exception as exc:
            print(f"[Preview] Failed to load OBJ: {exc}")
            self._build_fallback()

    def _build_fallback(self):
        parts_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "assets", "parts"
        )
        if not os.path.isdir(parts_dir):
            return

        stl_files = [f for f in os.listdir(parts_dir) if f.lower().endswith('.stl')]
        individual = [f for f in stl_files if 'ktrobot2' not in f.lower()]
        if len(individual) >= 3:
            stl_files = individual

        for fname in stl_files:
            definition = match_part_definition(fname)
            if definition is None:
                continue

            fpath = os.path.join(parts_dir, fname)
            verts, n_faces, part_center, _mn, _mx = _load_stl_file(fpath, center_locally=False)
            if verts is None or n_faces == 0:
                continue

            verts -= part_center
            verts[:, 1] = -verts[:, 1]

            mesh_item = _make_mesh_item(verts, n_faces, definition.color)
            if mesh_item is None:
                continue
            self.view.addItem(mesh_item)
            # We don't support fallback dynamic coloring well here now, but it's okay, OBJ is the focus

    def set_color(self, hex_color):
        c = QColor(hex_color)
        rgba = (c.redF(), c.greenF(), c.blueF(), 1.0)
        self._vehicle_color = rgba
        for item, orig_colors, mask in self._body_meshes:
            new_colors = orig_colors.copy()
            new_colors[mask] = rgba
            md = item.opts["meshdata"]
            md.setFaceColors(new_colors)
            item.meshDataChanged()
        self.view.update()


class AccordionRow(QFrame):
    """Clickable preset card styled matching the dark red Dribbble interface."""
    clicked = Signal()

    def __init__(self, title, desc, color_hex, parent=None):
        super().__init__(parent)
        self.color_hex = color_hex
        self.desc = desc
        self.title_text = title
        self.is_active = False
        
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 14, 18, 14)
        self.lay.setSpacing(6)
        
        header = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setFont(QFont(FONT_FAMILY, 11, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #ffffff; background: transparent;")
        
        self.chevron_lbl = QLabel("▼")
        self.chevron_lbl.setFont(QFont(FONT_FAMILY, 10))
        self.chevron_lbl.setStyleSheet("color: #94a3b8; background: transparent;")
        
        header.addWidget(self.title_lbl)
        header.addWidget(self.chevron_lbl)
        self.lay.addLayout(header)
        
        self.body_lbl = QLabel(desc)
        self.body_lbl.setWordWrap(True)
        self.body_lbl.setFont(QFont(FONT_FAMILY, 9.5))
        self.body_lbl.setStyleSheet("color: #cbd5e1; background: transparent; line-height: 1.3;")
        self.lay.addWidget(self.body_lbl)
        
        if color_hex == "CUSTOM":
            self.picker_btn = QPushButton("CHOOSE PAINT COLOR")
            self.picker_btn.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
            self.picker_btn.setStyleSheet("""
                QPushButton {
                    background: #ff3344;
                    color: #ffffff;
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                }
                QPushButton:hover {
                    background: #ff4d5a;
                }
            """)
            self.lay.addWidget(self.picker_btn)
            
        self.set_active(False)

    def set_active(self, active):
        self.is_active = active
        if active:
            self.chevron_lbl.setText("▲")
            self.body_lbl.show()
            if hasattr(self, "picker_btn"):
                self.picker_btn.show()
            # Gradient red to deep black-red
            self.setStyleSheet("""
                AccordionRow {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7a080f, stop:1 #140203);
                    border: 1px solid #ff3344;
                    border-radius: 10px;
                }
            """)
        else:
            self.chevron_lbl.setText("▼")
            self.body_lbl.hide()
            if hasattr(self, "picker_btn"):
                self.picker_btn.hide()
            # Dark grey background
            self.setStyleSheet(f"""
                AccordionRow {{
                    background: #0b0f15;
                    border: 1px solid #1e293b;
                    border-radius: 10px;
                }}
                AccordionRow:hover {{
                    border-color: #475569;
                }}
            """)

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


class VehicleSettingsPage(QWidget):
    """Vehicle color theme settings redesigned to match premium Dribbble aesthetics."""

    theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_color = "#f8fafc"
        self._build_ui()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(36, 28, 36, 28)
        root.setSpacing(36)

        # ── Left Column (40%) ──
        left_col = QVBoxLayout()
        left_col.setSpacing(16)

        # Bold uppercase title
        self.title_lbl = QLabel("EXPLORE THE\nDETAILS")
        self.title_lbl.setFont(QFont("Arial Black", 30))
        self.title_lbl.setStyleSheet("color: #ffffff; line-height: 0.95;")
        left_col.addWidget(self.title_lbl)

        # Subtitle
        self.sub_lbl = QLabel("Customize the vehicle's paint profile, livery options, and operation theme settings.")
        self.sub_lbl.setWordWrap(True)
        self.sub_lbl.setFont(QFont(FONT_FAMILY, 10.5))
        self.sub_lbl.setStyleSheet("color: #94a3b8;")
        left_col.addWidget(self.sub_lbl)

        # 3D preview rounded card
        self.preview_frame = QFrame()
        self.preview_frame.setStyleSheet("""
            QFrame {
                background: #05080c;
                border: 1px solid #1e293b;
                border-radius: 18px;
            }
        """)
        preview_lay = QVBoxLayout(self.preview_frame)
        preview_lay.setContentsMargins(10, 10, 10, 10)
        
        self.preview = AmbulancePreview()
        preview_lay.addWidget(self.preview)
        left_col.addWidget(self.preview_frame, 1)

        root.addLayout(left_col, 4)

        # ── Right Column (60%) ──
        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        self.rows = []
        presets = [
            ("Emergency Red Theme", "Applies the signature high-intensity crimson color scheme to all exterior panels and matches UI notification highlights.", "#e63946"),
            ("Default Hospital White", "Restores the traditional polar white rescue coating, designed for maximum visibility in civilian zones.", "#f8fafc"),
            ("Tactical Cobalt Blue", "Applies a premium deep blue accent layout, enhancing identification during security joint-task operations.", "#2563eb"),
            ("Stealth Night-Ops Black", "Features a matte carbon-black finish designed to reduce thermal and visual visibility on night rescues.", "#1e293b"),
            ("Custom Color Profile", "Unlocks a custom RGB spectrum color catalog. Pick any solid paint color code using the hardware color wheel.", "CUSTOM"),
        ]

        for title, desc, val in presets:
            row = AccordionRow(title, desc, val, self)
            right_col.addWidget(row)
            self.rows.append(row)
            row.clicked.connect(lambda r=row: self._on_row_clicked(r))
            
            if val == "CUSTOM":
                row.picker_btn.clicked.connect(self._pick_custom_color)

        right_col.addStretch()
        root.addLayout(right_col, 6)

        # Select first preset by default
        self._select_row(self.rows[0])

    def _on_row_clicked(self, row):
        if row.color_hex == "CUSTOM":
            self._select_row(row)
            self._pick_custom_color()
        else:
            self._select_row(row)
            self._select_color(row.color_hex)

    def _select_row(self, target_row):
        for row in self.rows:
            row.set_active(row == target_row)

    def _select_color(self, color):
        self._current_color = color
        self.preview.set_color(color)
        self.theme_changed.emit(color)

    def _pick_custom_color(self):
        # Choose custom color dialog
        color = QColorDialog.getColor(QColor(self._current_color), self, "Choose Vehicle Color")
        if color.isValid():
            self._select_color(color.name())

    def get_current_color(self):
        return self._current_color
