"""
KT_ROBOT — Sidebar Navigation
Vertical icon sidebar for page switching.
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton,
                                QSizePolicy, QFrame)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (C_BG_DARKER, C_BORDER, C_RED, C_CYAN, C_GREEN,
                   C_TEXT, C_TEXT_DIM, C_TEXT_MUTED, C_BG_CARD_S, FONT_FAMILY)


class SidebarButton(QPushButton):
    """A sidebar navigation button with icon and label."""

    def __init__(self, icon_text, label, page_key, parent=None):
        super().__init__(parent)
        self.page_key = page_key
        self._active = False
        self.setText(f"{icon_text}\n{label}")
        self.setFixedSize(72, 64)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(QFont(FONT_FAMILY, 9))
        self._update_style()

    def set_active(self, active: bool):
        self._active = active
        self._update_style()

    def _update_style(self):
        if self._active:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {C_RED}22;
                    color: {C_RED};
                    border: none;
                    border-left: 3px solid {C_RED};
                    border-radius: 0;
                    font-size: 9px;
                    font-weight: 700;
                    padding: 6px 4px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {C_TEXT_DIM};
                    border: none;
                    border-left: 3px solid transparent;
                    border-radius: 0;
                    font-size: 9px;
                    font-weight: 600;
                    padding: 6px 4px;
                }}
                QPushButton:hover {{
                    background: {C_CYAN}15;
                    color: {C_CYAN};
                    border-left: 3px solid {C_CYAN}66;
                }}
            """)


class Sidebar(QWidget):
    """
    Vertical navigation sidebar.

    Signals:
        page_changed(str): Emitted when a nav button is clicked.
    """
    page_changed = Signal(str)

    PAGES = [
        ("🏠", "Home",     "home"),
        ("🎮", "Control",  "control"),
        ("📊", "Reports",  "reports"),
        ("🎨", "Settings", "settings"),
        ("📝", "Logs",     "logs"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(76)
        self.setStyleSheet(f"""
            QWidget {{
                background: {C_BG_DARKER};
                border-right: 1px solid {C_BORDER};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(2)

        # ── Logo / brand ──
        brand = QLabel("🚑")
        brand.setAlignment(Qt.AlignCenter)
        brand.setFont(QFont(FONT_FAMILY, 22))
        brand.setStyleSheet("background:transparent; padding:8px 0;")
        layout.addWidget(brand)

        # Separator
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{C_BORDER};")
        layout.addWidget(sep)
        layout.addSpacing(6)

        # ── Nav buttons ──
        self._buttons = []
        for icon, label, key in self.PAGES:
            btn = SidebarButton(icon, label, key)
            btn.clicked.connect(lambda checked, k=key: self._on_click(k))
            layout.addWidget(btn)
            self._buttons.append(btn)

        layout.addStretch()

        # ── Status indicators at bottom ──
        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background:{C_BORDER};")
        layout.addWidget(sep2)

        # Connection indicator
        self.conn_led = QLabel("⬤")
        self.conn_led.setAlignment(Qt.AlignCenter)
        self.conn_led.setStyleSheet(f"color:{C_RED}; font-size:12px; background:transparent;")
        self.conn_led.setToolTip("Disconnected")
        layout.addWidget(self.conn_led)

        # Motor status mini label
        self.motor_led = QLabel("P")
        self.motor_led.setAlignment(Qt.AlignCenter)
        self.motor_led.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
        self.motor_led.setStyleSheet(f"color:{C_TEXT_MUTED}; background:transparent;")
        self.motor_led.setToolTip("Motor: PARKED")
        layout.addWidget(self.motor_led)

        layout.addSpacing(4)

        # Default to home
        self.set_active_page("home")

    def _on_click(self, page_key):
        self.set_active_page(page_key)
        self.page_changed.emit(page_key)

    def set_active_page(self, page_key):
        for btn in self._buttons:
            btn.set_active(btn.page_key == page_key)

    def set_connected(self, connected: bool):
        if connected:
            self.conn_led.setStyleSheet(f"color:{C_GREEN}; font-size:12px; background:transparent;")
            self.conn_led.setToolTip("Connected")
        else:
            self.conn_led.setStyleSheet(f"color:{C_RED}; font-size:12px; background:transparent;")
            self.conn_led.setToolTip("Disconnected")

    def set_motor_status(self, status_char: str, color: str = C_TEXT_MUTED):
        self.motor_led.setText(status_char)
        self.motor_led.setStyleSheet(f"color:{color}; background:transparent;")
