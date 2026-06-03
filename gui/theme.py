"""
KT_ROBOT Ambulance Dashboard — Theme & Styling
Dark glassmorphism enterprise UI with emergency vehicle palette.
"""

from PySide6.QtWidgets import QPushButton, QLabel, QFrame, QVBoxLayout, QGraphicsDropShadowEffect
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

# ── Color Palette (Dark Glassmorphism / Emergency) ──────────────────────────
C_BG_DARK     = "#0f1720"        # Main background
C_BG_DARKER   = "#0a1018"        # Sidebar / deeper areas
C_BG_CARD     = "rgba(20, 32, 48, 0.85)"  # Glass card background
C_BG_CARD_S   = "#142030"        # Solid version for widgets that don't support rgba
C_BG_INPUT    = "#1a2a3a"        # Input fields
C_BORDER      = "#1e3048"        # Subtle border
C_BORDER_GLOW = "#38bdf8"        # Glowing accent border

# Text
C_TEXT        = "#f1f5f9"        # Primary text (white)
C_TEXT_DIM    = "#94a3b8"        # Secondary / dimmed text
C_TEXT_MUTED  = "#64748b"        # Muted text

# Accents
C_RED         = "#e63946"        # Emergency red (primary accent)
C_RED_HOVER   = "#ff4d5a"        # Red hover
C_RED_DARK    = "#b91c2c"        # Red pressed / dark
C_CYAN        = "#38bdf8"        # Cyan / tech blue (secondary accent)
C_CYAN_HOVER  = "#5dcdfb"        # Cyan hover
C_CYAN_DARK   = "#0e7fbf"        # Cyan dark
C_GREEN       = "#10b981"        # Safe / connected
C_GREEN_DIM   = "#065f46"        # Green background tint
C_YELLOW      = "#f59e0b"        # Warning / amber
C_YELLOW_DIM  = "#78350f"        # Yellow background tint
C_ORANGE      = "#f97316"        # Alert orange
C_PURPLE      = "#a855f7"        # Accent purple

# Vehicle preset colors
VEHICLE_COLORS = {
    "White":   "#f8fafc",
    "Red":     "#e63946",
    "Blue":    "#2563eb",
    "Black":   "#1e293b",
}

FONT_FAMILY = "Segoe UI"
FONT_MONO   = "Consolas"

# ── Global Stylesheet ──────────────────────────────────────────────────────

def build_global_style(accent=C_RED):
    """Build the full application stylesheet. accent is the primary accent color."""
    return f"""
    QMainWindow {{
        background: {C_BG_DARK};
    }}
    QWidget {{
        background: transparent;
        color: {C_TEXT};
        font-family: "{FONT_FAMILY}";
    }}
    QStackedWidget {{
        background: {C_BG_DARK};
    }}

    /* ── Group Boxes (Glass Cards) ── */
    QGroupBox {{
        background: {C_BG_CARD_S};
        border: 1px solid {C_BORDER};
        border-radius: 12px;
        margin-top: 18px;
        padding: 16px 10px 10px 10px;
        font-weight: bold;
        font-size: 13px;
        color: {C_CYAN};
    }}
    QGroupBox::title {{
        subcontrol-position: top left;
        padding: 2px 12px;
        color: {C_CYAN};
    }}

    /* ── Buttons ── */
    QPushButton {{
        background: {C_BG_INPUT};
        color: {C_TEXT};
        border: 1px solid {C_BORDER};
        border-radius: 8px;
        padding: 8px 18px;
        font-size: 13px;
        font-weight: 600;
        font-family: "{FONT_FAMILY}";
    }}
    QPushButton:hover {{
        background: #243447;
        border-color: {C_CYAN};
    }}
    QPushButton:pressed {{
        background: {accent};
        color: white;
        border-color: {accent};
    }}
    QPushButton:disabled {{
        background: #0d1520;
        color: {C_TEXT_MUTED};
        border-color: #15202d;
    }}

    /* ── ComboBox ── */
    QComboBox {{
        background: {C_BG_INPUT};
        color: {C_TEXT};
        border: 1px solid {C_BORDER};
        border-radius: 6px;
        padding: 5px 10px;
        min-width: 100px;
        font-size: 13px;
    }}
    QComboBox:hover {{
        border-color: {C_CYAN};
    }}
    QComboBox QAbstractItemView {{
        background: {C_BG_CARD_S};
        color: {C_TEXT};
        border: 1px solid {C_BORDER};
        selection-background-color: {accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    /* ── SpinBox ── */
    QSpinBox {{
        background: {C_BG_INPUT};
        color: {C_TEXT};
        border: 1px solid {C_BORDER};
        border-radius: 6px;
        padding: 4px 8px;
        font-size: 13px;
    }}
    QSpinBox:hover {{
        border-color: {C_CYAN};
    }}

    /* ── CheckBox ── */
    QCheckBox {{
        color: {C_TEXT};
        spacing: 8px;
        font-weight: 500;
        font-size: 13px;
    }}
    QCheckBox::indicator {{
        width: 18px; height: 18px;
        border: 2px solid {C_BORDER};
        border-radius: 4px;
        background: {C_BG_INPUT};
    }}
    QCheckBox::indicator:checked {{
        background: {C_CYAN};
        border-color: {C_CYAN};
    }}

    /* ── TextEdit / Log ── */
    QTextEdit {{
        background: #0c1622;
        color: {C_TEXT};
        border: 1px solid {C_BORDER};
        border-radius: 10px;
        padding: 8px;
        font-family: "{FONT_MONO}";
        font-size: 12px;
        selection-background-color: {accent};
    }}

    /* ── ScrollBar ── */
    QScrollBar:vertical {{
        background: {C_BG_DARKER};
        width: 8px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical {{
        background: {C_BORDER};
        border-radius: 4px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {C_CYAN};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: {C_BG_DARKER};
        height: 8px;
        border-radius: 4px;
    }}
    QScrollBar::handle:horizontal {{
        background: {C_BORDER};
        border-radius: 4px;
        min-width: 30px;
    }}

    /* ── StatusBar ── */
    QStatusBar {{
        background: {C_BG_DARKER};
        color: {C_TEXT_DIM};
        border-top: 1px solid {C_BORDER};
        font-weight: 500;
        padding: 4px 12px;
    }}

    /* ── TableWidget ── */
    QTableWidget {{
        background: #0c1622;
        color: {C_TEXT};
        border: 1px solid {C_BORDER};
        border-radius: 8px;
        gridline-color: {C_BORDER};
        font-size: 12px;
        font-family: "{FONT_MONO}";
    }}
    QTableWidget::item {{
        padding: 4px 8px;
    }}
    QTableWidget::item:selected {{
        background: {accent};
        color: white;
    }}
    QHeaderView::section {{
        background: {C_BG_INPUT};
        color: {C_CYAN};
        border: 1px solid {C_BORDER};
        padding: 6px;
        font-weight: bold;
        font-size: 11px;
    }}

    /* ── Labels ── */
    QLabel {{
        color: {C_TEXT};
        background: transparent;
    }}

    /* ── ToolTip ── */
    QToolTip {{
        background: {C_BG_CARD_S};
        color: {C_TEXT};
        border: 1px solid {C_CYAN};
        border-radius: 6px;
        padding: 6px;
        font-size: 12px;
    }}

    /* ── ScrollArea ── */
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    """


# ── Widget Factory Utilities ───────────────────────────────────────────────

def make_btn(text, color=None, text_color=None, size=None, bold=True, radius=8, padding="8px 18px"):
    """Create a styled QPushButton."""
    b = QPushButton(text)
    parts = []
    if color:
        tc = text_color or ("#ffffff" if _is_dark(color) else "#0f1720")
        parts.append(f"background:{color}; color:{tc}; border-color:{color};")
    if size:
        parts.append(f"font-size:{size}px;")
    if bold:
        parts.append("font-weight:700;")
    parts.append(f"border-radius:{radius}px; padding:{padding};")
    style_str = " ".join(parts)
    if style_str:
        b.setStyleSheet(
            f"QPushButton{{{style_str}}} "
            f"QPushButton:hover{{opacity:0.9; filter:brightness(1.15);}}"
        )
    return b


def make_label(text, color=C_TEXT, size=13, bold=False, mono=False):
    """Create a styled QLabel."""
    lbl = QLabel(text)
    f = QFont(FONT_MONO if mono else FONT_FAMILY, size)
    f.setBold(bold)
    lbl.setFont(f)
    lbl.setStyleSheet(f"color:{color}; background:transparent;")
    return lbl


def make_card(title, value_text="--", unit="", accent=C_CYAN):
    """Create a sensor value card with glass styling."""
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{
            background: {C_BG_CARD_S};
            border: 1px solid {accent}44;
            border-radius: 12px;
            padding: 12px;
        }}
    """)
    layout = QVBoxLayout(frame)
    layout.setSpacing(4)
    layout.setContentsMargins(10, 10, 10, 10)

    t = make_label(title, color=C_TEXT_DIM, size=11, bold=True)
    t.setAlignment(Qt.AlignCenter)

    v = make_label(value_text, color=accent, size=26, bold=True, mono=True)
    v.setAlignment(Qt.AlignCenter)
    v.setObjectName("value")

    layout.addWidget(t)
    layout.addWidget(v)

    if unit:
        u = make_label(unit, color=C_TEXT_MUTED, size=10)
        u.setAlignment(Qt.AlignCenter)
        layout.addWidget(u)

    # Subtle glow effect
    try:
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(accent))
        shadow.setOffset(0, 0)
        frame.setGraphicsEffect(shadow)
    except Exception:
        pass

    return frame, v


def make_glass_group(title, accent=C_CYAN):
    """Create a QGroupBox with glass card styling."""
    from PySide6.QtWidgets import QGroupBox
    g = QGroupBox(title)
    g.setStyleSheet(f"""
        QGroupBox {{
            background: {C_BG_CARD_S};
            border: 1px solid {C_BORDER};
            border-radius: 12px;
            margin-top: 18px;
            padding: 16px 10px 10px 10px;
            font-weight: bold;
            font-size: 13px;
            color: {accent};
        }}
        QGroupBox::title {{
            subcontrol-position: top left;
            padding: 2px 12px;
            color: {accent};
        }}
    """)
    return g


def _is_dark(color_hex):
    """Check if a hex color is dark (for text contrast)."""
    try:
        c = color_hex.lstrip('#')
        if len(c) < 6:
            return True
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
        luminance = 0.299 * r + 0.587 * g + 0.114 * b
        return luminance < 128
    except Exception:
        return True
