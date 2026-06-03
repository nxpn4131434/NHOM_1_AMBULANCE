"""
KT_ROBOT — Home Page
Premium dark cinematic landing inspired by hyper-garage car commercial sites.
Full-bleed 3D model with dramatic red accent lighting, bold typography overlay.
"""

import math
import os
import sys

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                                QPushButton, QSizePolicy, QGraphicsOpacityEffect,
                                QGraphicsDropShadowEffect, QSpacerItem)
from PySide6.QtCore import (Qt, Signal, QTimer, QPropertyAnimation,
                            QEasingCurve, QRect, QPoint, QSize)
from PySide6.QtGui import (QFont, QColor, QPainter, QLinearGradient,
                           QRadialGradient, QPen, QBrush, QPainterPath)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (C_BG_DARK, C_RED, C_RED_HOVER, C_CYAN, C_TEXT, C_TEXT_DIM,
                   C_TEXT_MUTED, C_BORDER, FONT_FAMILY, FONT_MONO)
from widgets.ambulance_animation import AmbulanceAnimationWidget


# ── Dark cinematic color palette ─────────────────────────────────────────
BG_BLACK   = "#0a0a0a"
BG_DARK    = "#0f0f0f"
ACCENT_RED = "#c81e2b"
ACCENT_GLOW = "#ff2d3a"
TEXT_WHITE = "#f0f0f0"
TEXT_DIM   = "#6b6b6b"
TEXT_MUTED = "#3a3a3a"


class CinematicBackground(QWidget):
    """Custom painted dark background with dramatic red accent glow."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._glow_phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)

    def _tick(self):
        self._glow_phase += 0.02
        if self._glow_phase > math.tau:
            self._glow_phase -= math.tau
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # Base solid black
        p.fillRect(0, 0, w, h, QColor(BG_BLACK))

        # Dramatic red radial glow (top-right, pulsing)
        pulse = 0.55 + 0.15 * math.sin(self._glow_phase)
        red_glow = QRadialGradient(w * 0.65, h * 0.25, w * 0.55)
        red_glow.setColorAt(0.0, QColor(200, 30, 43, int(70 * pulse)))
        red_glow.setColorAt(0.3, QColor(200, 30, 43, int(30 * pulse)))
        red_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(red_glow))
        p.setPen(Qt.NoPen)
        p.drawRect(0, 0, w, h)

        # Subtle cyan accent glow (bottom-left)
        cyan_glow = QRadialGradient(w * 0.15, h * 0.85, w * 0.35)
        cyan_pulse = 0.3 + 0.1 * math.sin(self._glow_phase + 2.0)
        cyan_glow.setColorAt(0.0, QColor(56, 189, 248, int(25 * cyan_pulse)))
        cyan_glow.setColorAt(0.5, QColor(56, 189, 248, int(8 * cyan_pulse)))
        cyan_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(cyan_glow))
        p.drawRect(0, 0, w, h)

        # Top gradient vignette
        top_vig = QLinearGradient(0, 0, 0, h * 0.4)
        top_vig.setColorAt(0.0, QColor(0, 0, 0, 180))
        top_vig.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(top_vig))
        p.drawRect(0, 0, w, int(h * 0.4))

        # Bottom gradient vignette
        bot_vig = QLinearGradient(0, h * 0.65, 0, h)
        bot_vig.setColorAt(0.0, QColor(0, 0, 0, 0))
        bot_vig.setColorAt(1.0, QColor(0, 0, 0, 200))
        p.setBrush(QBrush(bot_vig))
        p.drawRect(0, int(h * 0.65), w, int(h * 0.35))

        # Subtle noise-like horizontal lines for texture
        p.setPen(QPen(QColor(255, 255, 255, 3), 1))
        for y in range(0, h, 4):
            p.drawLine(0, y, w, y)

        p.end()


class HomePage(QWidget):
    """
    Cinematic landing page inspired by hyper-garage car commercial sites.
    Dark background with dramatic red lighting, bold typography overlays,
    and a full-bleed 3D vehicle model.
    """
    open_control_panel = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._glow_phase = 0
        self._build_ui()
        self._glow_timer = QTimer(self)
        self._glow_timer.timeout.connect(self._animate_glow)
        self._glow_timer.start(50)

    def _build_ui(self):
        # Root layout — no margins, full bleed
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Background layer ──
        self.bg = CinematicBackground(self)

        # ── Main stacked content over background ──
        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)

        # ═══════════════════════════════════════════
        # TOP BAR — brand + nav
        # ═══════════════════════════════════════════
        top_bar = QWidget()
        top_bar.setFixedHeight(56)
        top_bar.setStyleSheet("background: transparent;")
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(28, 0, 28, 0)

        # Brand
        brand = QLabel("KT\nROBOT")
        brand.setFont(QFont(FONT_FAMILY, 11, QFont.Bold))
        brand.setStyleSheet(f"color: {TEXT_WHITE}; letter-spacing: 2px; line-height: 1.1; background: transparent;")
        tb.addWidget(brand)

        tb.addStretch()

        # Version pill
        ver = QLabel("v2.0")
        ver.setFont(QFont(FONT_MONO, 9))
        ver.setStyleSheet(f"""
            color: {TEXT_DIM};
            background: rgba(255,255,255,0.06);
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 10px;
            padding: 3px 12px;
        """)
        tb.addWidget(ver)

        content.addWidget(top_bar)

        # ═══════════════════════════════════════════
        # HERO SECTION — title overlay + 3D model
        # ═══════════════════════════════════════════
        hero = QWidget()
        hero.setStyleSheet("background: transparent;")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(36, 0, 36, 0)
        hero_layout.setSpacing(0)

        # ── Left column: Typography ──
        left_col = QVBoxLayout()
        left_col.setSpacing(6)
        left_col.setContentsMargins(0, 30, 0, 0)

        # Eyebrow text
        eyebrow = QLabel("Emergency Robot · 2026")
        eyebrow.setFont(QFont(FONT_FAMILY, 10))
        eyebrow.setStyleSheet(f"color: {ACCENT_RED}; letter-spacing: 3px; background: transparent;")
        left_col.addWidget(eyebrow)

        # Main title
        self.title_label = QLabel("Design")
        self.title_label.setFont(QFont(FONT_FAMILY, 52, QFont.Bold))
        self.title_label.setStyleSheet(f"""
            color: {TEXT_WHITE};
            background: transparent;
            letter-spacing: -1px;
        """)
        left_col.addWidget(self.title_label)

        left_col.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # Description text
        desc = QLabel("A new generation\nof rescue robotics.")
        desc.setFont(QFont(FONT_FAMILY, 16, QFont.Bold))
        desc.setStyleSheet(f"color: {TEXT_WHITE}; background: transparent; line-height: 1.4;")
        left_col.addWidget(desc)

        left_col.addSpacing(16)

        # ── CTA Button: "Discover the design →" ──
        self.launch_btn = QPushButton("  Discover the design  →")
        self.launch_btn.setCursor(Qt.PointingHandCursor)
        self.launch_btn.setFont(QFont(FONT_FAMILY, 12, QFont.Bold))
        self.launch_btn.setFixedHeight(44)
        self.launch_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {TEXT_WHITE};
                border: 1.5px solid rgba(255,255,255,0.35);
                border-radius: 22px;
                padding: 0 28px;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background: {ACCENT_RED};
                border-color: {ACCENT_RED};
                color: white;
            }}
            QPushButton:pressed {{
                background: #a0161f;
                border-color: #a0161f;
            }}
        """)
        self.launch_btn.clicked.connect(self._on_launch_clicked)
        left_col.addWidget(self.launch_btn, alignment=Qt.AlignLeft)

        left_col.addSpacerItem(QSpacerItem(0, 30, QSizePolicy.Minimum, QSizePolicy.Fixed))

        # Set left column width
        left_wrapper = QWidget()
        left_wrapper.setStyleSheet("background: transparent;")
        left_wrapper.setLayout(left_col)
        left_wrapper.setFixedWidth(280)

        hero_layout.addWidget(left_wrapper)

        # ── Center: 3D Model (takes most space) ──
        self.ambulance_widget = AmbulanceAnimationWidget()
        self.ambulance_widget.setMinimumHeight(320)
        self.ambulance_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.ambulance_widget.animation_finished.connect(self._on_animation_done)
        # Make 3D viewport transparent to show our cinematic background
        self.ambulance_widget.view.setBackgroundColor(QColor(0, 0, 0, 0))
        hero_layout.addWidget(self.ambulance_widget, stretch=5)

        # ── Right column: social + controls ──
        right_col = QVBoxLayout()
        right_col.setSpacing(12)
        right_col.setContentsMargins(0, 30, 0, 0)

        right_col.addStretch()

        # Vertical social icons
        for icon, tip in [("⬡", "GitHub"), ("◈", "Docs"), ("◎", "About")]:
            btn = QPushButton(icon)
            btn.setFixedSize(32, 32)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(tip)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {TEXT_DIM};
                    border: none;
                    font-size: 14px;
                }}
                QPushButton:hover {{
                    color: {TEXT_WHITE};
                }}
            """)
            right_col.addWidget(btn, alignment=Qt.AlignRight)

        right_col.addStretch()

        # Vertical "SCROLL" text
        scroll_lbl = QLabel("S\nC\nR\nO\nL\nL")
        scroll_lbl.setFont(QFont(FONT_FAMILY, 8))
        scroll_lbl.setStyleSheet(f"color: {TEXT_MUTED}; letter-spacing: 3px; background: transparent;")
        scroll_lbl.setAlignment(Qt.AlignCenter)
        right_col.addWidget(scroll_lbl, alignment=Qt.AlignRight)

        right_col.addSpacing(20)

        right_wrapper = QWidget()
        right_wrapper.setStyleSheet("background: transparent;")
        right_wrapper.setLayout(right_col)
        right_wrapper.setFixedWidth(46)

        hero_layout.addWidget(right_wrapper)

        content.addWidget(hero, stretch=1)

        # ═══════════════════════════════════════════
        # BOTTOM BAR — controls + progress
        # ═══════════════════════════════════════════
        bottom_bar = QWidget()
        bottom_bar.setFixedHeight(56)
        bottom_bar.setStyleSheet("background: transparent;")
        bb = QHBoxLayout(bottom_bar)
        bb.setContentsMargins(36, 0, 36, 12)

        # 3D controls
        ctrl_box = QHBoxLayout()
        ctrl_box.setSpacing(6)

        for text, slot in [
            ("↻ Rotate", "rotate_360"),
            ("⊕ Zoom+", "zoom_in"),
            ("⊖ Zoom-", "zoom_out"),
            ("⬡ Explode", "toggle_exploded"),
        ]:
            btn = QPushButton(text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFont(QFont(FONT_FAMILY, 9))
            btn.setFixedHeight(30)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255,255,255,0.04);
                    color: {TEXT_DIM};
                    border: 1px solid rgba(255,255,255,0.07);
                    border-radius: 15px;
                    padding: 0 14px;
                }}
                QPushButton:hover {{
                    background: rgba(255,255,255,0.1);
                    color: {TEXT_WHITE};
                    border-color: rgba(255,255,255,0.2);
                }}
            """)
            btn.clicked.connect(getattr(self.ambulance_widget, slot))
            ctrl_box.addWidget(btn)

        bb.addLayout(ctrl_box)
        bb.addStretch()

        # Page indicator: "01 ——— ②"
        page_ind = QLabel("01")
        page_ind.setFont(QFont(FONT_FAMILY, 16, QFont.Bold))
        page_ind.setStyleSheet(f"color: {TEXT_WHITE}; background: transparent;")
        bb.addWidget(page_ind)

        # Progress line
        progress_line = QWidget()
        progress_line.setFixedSize(80, 2)
        progress_line.setStyleSheet(f"background: rgba(255,255,255,0.2); border-radius: 1px;")
        bb.addWidget(progress_line, alignment=Qt.AlignVCenter)

        # Circle indicator
        circle = QPushButton("①")
        circle.setFixedSize(30, 30)
        circle.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {TEXT_DIM};
                border: 1px solid rgba(255,255,255,0.15);
                border-radius: 15px;
                font-size: 12px;
            }}
        """)
        bb.addWidget(circle)

        content.addWidget(bottom_bar)

        # ── Bottom accent line ──
        accent_line = QWidget()
        accent_line.setFixedHeight(3)
        accent_line.setStyleSheet(f"""
            background: qlineargradient(x1:0, x2:1,
                stop:0 transparent,
                stop:0.2 {ACCENT_RED},
                stop:0.5 {ACCENT_RED}88,
                stop:0.8 transparent,
                stop:1 transparent);
        """)
        content.addWidget(accent_line)

        root.addLayout(content)

    def resizeEvent(self, event):
        """Keep background sized to widget."""
        super().resizeEvent(event)
        self.bg.setGeometry(0, 0, self.width(), self.height())
        self.bg.lower()

    # ── Animation handlers ─────────────────────────────────────────────

    def _on_launch_clicked(self):
        self.launch_btn.setEnabled(False)
        self.launch_btn.setText("  ⏳  Initializing...  ")
        self.ambulance_widget.play_explode()

    def _on_animation_done(self):
        self.launch_btn.setText("  ✓  Ready  ")
        QTimer.singleShot(400, self._emit_open)

    def _emit_open(self):
        self.launch_btn.setEnabled(True)
        self.launch_btn.setText("  Discover the design  →")
        self.open_control_panel.emit()

    def _animate_glow(self):
        """Subtle pulsing glow on title."""
        self._glow_phase = (self._glow_phase + 1) % 100
        alpha = int(200 + 55 * (0.5 + 0.5 * math.sin(
            self._glow_phase * 0.0628)))
        hex_alpha = f"{alpha:02x}"
        self.title_label.setStyleSheet(f"""
            color: #ffffff{hex_alpha};
            background: transparent;
            letter-spacing: -1px;
        """)

    def reset_animation(self):
        """Reset ambulance to assembled state."""
        self.ambulance_widget.reset()
        self.launch_btn.setEnabled(True)
        self.launch_btn.setText("  Discover the design  →")

    def set_vehicle_color(self, color):
        """Update ambulance preview color."""
        self.ambulance_widget.set_vehicle_color(color)
